"""Run the five-case, three-arm experiment once with shared PDF evidence."""
import copy
import difflib
import hashlib
import json
import platform
import re
import time

import pymupdf

from pipeline import Pipeline, ROOT
from routing import resolve
from single_pass_answer import build_context

ARMS = {"A": {}, "B": {"mode": "B"}, "C": {"mode": "C"}}
QUESTIONS = ("C01", "F01", "P03", "E02", "U01")


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def write(path, value):
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, indent=2, ensure_ascii=False)


def tokens(text):
    return re.findall(r"\w+", text.casefold())


def main():
    frozen = json.loads((ROOT / "FROZEN_INPUTS.json").read_text(encoding="utf-8"))
    pipe = Pipeline()
    if pipe.corpus["corpus_sha256"] != frozen["corpus_sha256"] or pipe.model_record["digest"] != frozen["model"]["digest"]:
        raise RuntimeError("Frozen model or corpus changed")
    if {x["file"]: x["sha256"] for x in pipe.manuals} != frozen["pdfs"]:
        raise RuntimeError("Frozen PDF hashes changed")
    cases = {case["id"]: case for case in frozen["cases"] if case["id"] in QUESTIONS}
    for case in cases.values():
        assert resolve(case["question"], case["history"], pipe.manuals) == case["route"]
        evidence = {}
        checks = {}
        for i, source in enumerate(case["expected_sources"], 1):
            unit = source["unit"]
            key = f"E{i}"
            evidence[key] = unit
            wanted = tokens(unit["text"])
            with pymupdf.open(pipe.manual_by_id[unit["manual_id"]]["path"]) as doc:
                check = []
                for page in unit["pdf_pages"]:
                    original = doc[page - 1].get_text()
                    matcher = difflib.SequenceMatcher(None, wanted, tokens(original), autojunk=False)
                    matched = sum(block.size for block in matcher.get_matching_blocks())
                    check.append({"page": page, "ordered_token_coverage": matched/len(wanted)})
                assert max(c["ordered_token_coverage"] for c in check) >= 0.75, unit["unit_id"]
                checks[key] = check
        _, serialized = build_context(evidence, case["route"])
        assert set(serialized) == set(evidence), "Curated evidence does not fit in context"
        case["serialized_evidence_ids"] = list(serialized)
        case["verified_evidence"] = evidence
        case["page_cross_checks"] = checks
    write(ROOT / "RUN_MANIFEST.json", {
        "question_order": QUESTIONS, "cases": cases, "arms": ARMS,
        "runtime": platform.platform(), "model": pipe.model_record,
        "pdfs": frozen["pdfs"], "settings": dict(pipe.options, num_predict=300),
        "implementation_hashes": {file.name: sha(file) for file in ROOT.glob("*.py")},
        "frozen_inputs_sha256": sha(ROOT / "FROZEN_INPUTS.json"), "maximum_inference_calls": 15, "prior_attempts": [{"id": "C01", "arm": "A", "calls": 1, "result": "discarded by incorrect ordering assertion"}],
    })
    send = pipe.http.post
    exchange = {}
    calls = 1

    def capture(url, **kwargs):
        nonlocal calls
        if calls >= 15:
            raise RuntimeError("Inference budget exhausted")
        calls += 1
        exchange.update(url=url, request=copy.deepcopy(kwargs))
        start = time.perf_counter()
        try:
            response = send(url, **kwargs)
            exchange["status"] = response.status_code
            exchange["raw_http_response"] = response.text
            try:
                exchange["body"] = response.json()
            except ValueError:
                pass
            return response
        except Exception as exc:
            exchange["failure"] = repr(exc)
            raise
        finally:
            exchange["seconds"] = time.perf_counter() - start

    pipe.http.post = capture
    with (ROOT / "results" / "generation-config-15.jsonl").open("x", encoding="utf-8") as log:
        for index, case_id in enumerate(QUESTIONS):
            case = cases[case_id]
            evidence = case["verified_evidence"]
            pipe.index.retrieve = lambda route: {"evidence": copy.deepcopy(evidence)}
            offset = index % 3
            order = list(ARMS)[offset:] + list(ARMS)[:offset]
            input_control = None
            for arm in order:
                if (case_id, arm) == ("C01", "A"):
                    continue
                pipe.generation_config = ARMS[arm]
                exchange.clear()
                result = pipe.ask(case["question"], history=case["history"], persist=False)
                item = {"id": case_id, "arm": arm, "execution_order": order, "exchange": exchange, "result": result}
                log.write(json.dumps(item, ensure_ascii=False) + "\n")
                log.flush()
                request = exchange["request"]["json"]
                assert result["generation_context"]["source_ids"] == case["serialized_evidence_ids"]
                control = (request["model"], request["options"], request["messages"][1], request["keep_alive"])
                if input_control is not None and control != input_control:
                    raise RuntimeError("A paired request changed settings, question, or evidence")
                input_control = control
                print(case_id, arm, result["status"], round(result["seconds"], 2), result.get("error", ""), flush=True)
    assert calls == 15


if __name__ == "__main__":
    main()
