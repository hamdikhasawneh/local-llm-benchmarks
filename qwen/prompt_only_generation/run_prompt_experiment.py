"""Freeze a source-based benchmark, then run a sequential one-variable prompt comparison."""
import copy
import csv
import difflib
import hashlib
import json
import re
import socket
import time
from collections import Counter
from pathlib import Path

import pymupdf
from environment import ROOT, configure

configure()
import pipeline as runtime
from routing import message_text, resolve

PROMPTS = json.loads((ROOT / "prompts.json").read_text(encoding="utf-8"))
RUBRIC = {
    "factual": "Complete, partial, incorrect, correct abstention or false refusal. Check each fact, vehicle, component, condition, unit, required step and warning.",
    "generative": "Check directness, explanation, integration, relevance and concision. Question echoes and tautologies provide no answer.",
    "grounding": "Assess the page and source ID, then test whether cited text actually supports each factual claim.",
    "performance": "Report calls, median, nearest-rank P90, max, tokens, truncations, empty parsed outputs and rejections. Score content independently of status.",
    "primary": "C01 requires a direct, integrated comparison with supported similarities and differences, technical qualifications, clear scope and valid citations.",
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, payload):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)


def freeze(pipeline):
    with (ROOT / "cases.psv").open(encoding="utf-8-sig") as stream:
        cases = list(csv.DictReader(stream, delimiter="|"))
    assert Counter(c["category"] for c in cases) == {
        "factual": 4, "procedural": 3, "explanation": 4, "comparison": 4,
        "synthesis": 2, "follow_up": 1, "unsupported": 2,
    }
    units = {u["unit_id"].rsplit(":", 1)[1]: u for u in pipeline.corpus["units"]}
    for case in cases:
        case["history"] = (
            [{"role": "user", "content": "What happens if I brake while Toyota Traffic Jam Assist is controlling the vehicle?"}]
            if case["id"] == "T01" else []
        )
        case["route"] = resolve(case["question"], case["history"], pipeline.manuals)
        case["retrieval"] = pipeline.index.retrieve(case["route"])
        case["expected_sources"] = []
        for key in case["source unit suffixes"].split(","):
            unit = units[key]
            path = pipeline.manual_by_id[unit["manual_id"]]["path"]
            with pymupdf.open(path) as doc:
                tokens = re.findall(r"\w+", unit["text"].casefold())
                pages = []
                for page in unit["pdf_pages"]:
                    original = doc[page-1].get_text()
                    actual = re.findall(r"\w+", original.casefold())
                    score = difflib.SequenceMatcher(None, tokens, actual, autojunk=False).ratio()
                    pages.append({"pdf_page": page, "ordered_token_similarity": score})
            case["expected_sources"].append({"unit": unit, "pdf_page_checks": pages})
    manifest = {
        "baseline": "single_pass_generative_rag", "model": pipeline.model_record,
        "options": dict(pipeline.options, num_predict=300),
        "corpus_sha256": pipeline.corpus["corpus_sha256"],
        "pdfs": {x["file"]: x["sha256"] for x in pipeline.manuals},
        "hashes": {f.name: sha(f) for f in ROOT.iterdir() if f.suffix in {".py", ".psv", ".bak"} or f.name == "prompts.json"},
        "rubric": RUBRIC, "prompts": PROMPTS, "cases": cases,
    }
    save(ROOT / "FROZEN_BENCHMARK.json", manifest)
    return cases


def run_pairs(pipeline, cases):
    actual_post = pipeline.http.post
    actual_retrieve = pipeline.index.retrieve
    frames = []

    def capture(url, **kwargs):
        frame = {"url": url, "request": copy.deepcopy(kwargs), "original_http_payload": None}
        frames.append(frame)
        response = actual_post(url, **kwargs)
        frame["status_code"] = response.status_code
        frame["original_http_payload"] = response.text
        return response

    pipeline.http.post = capture
    try:
        with (ROOT / "results" / "prompt-ab.jsonl").open("x", encoding="utf-8") as output:
            for index, case in enumerate(cases):
                orders = ("A", "B") if index % 2 == 0 else ("B", "A")
                def frozen_retrieval(route):
                    if route != case["route"]:
                        raise RuntimeError("Question route changed after freeze")
                    return copy.deepcopy(case["retrieval"])
                pipeline.index.retrieve = frozen_retrieval
                payload_control = None
                for arm in orders:
                    frames.clear()
                    runtime.ANSWER_PROMPT = PROMPTS[arm]
                    pipeline.prompt_sha256 = runtime._sha256(PROMPTS[arm])
                    result = pipeline.ask(case["question"], history=case["history"], persist=False)
                    normalized = copy.deepcopy(frames)
                    for frame in normalized:
                        del frame["original_http_payload"]
                        frame.pop("status_code", None)
                        del frame["request"]["json"]["messages"][0]["content"]
                    if payload_control is not None and normalized != payload_control:
                        raise RuntimeError("A and B differ outside the system prompt")
                    payload_control = normalized
                    row = {"id": case["id"], "arm": arm, "first": arm == orders[0],
                           "exchanges": frames, "result": result}
                    output.write(json.dumps(row, ensure_ascii=False) + "\n")
                    output.flush()
                    print(case["id"], arm, result["status"], round(result["seconds"], 2), flush=True)
    finally:
        pipeline.index.retrieve = actual_retrieve
        pipeline.http.post = actual_post
        runtime.ANSWER_PROMPT = PROMPTS["B"]
        pipeline.prompt_sha256 = runtime._sha256(PROMPTS["B"])


def smoke(pipeline, question):
    from app import build_ui
    from gradio_client import Client
    ui = build_ui(pipeline)
    ui.queue(max_size=8, default_concurrency_limit=1)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    ui.launch(server_name="127.0.0.1", server_port=port, prevent_thread_lock=True,
              share=False, inbrowser=False, enable_monitoring=False)
    try:
        client = Client(f"http://127.0.0.1:{port}", verbose=False)
        submit = next(d for d in ui.config["dependencies"] if d["api_name"] == "respond")
        reset = next(d for d in ui.config["dependencies"] if d["api_name"] == "reset")
        rows = []
        for arm in ("A", "B"):
            runtime.ANSWER_PROMPT = PROMPTS[arm]
            pipeline.prompt_sha256 = runtime._sha256(PROMPTS[arm])
            history = client.submit(question, [], fn_index=submit["id"]).result(timeout=150)[1]
            assert history[-1]["role"] == "assistant" and "Processing time:" in message_text(history[-1]["content"])
            assert not client.predict(fn_index=reset["id"])[1]
            rows.append({"arm": arm, "history": history, "reset_cleared_history": True})
        save(ROOT / "results" / "gradio-smoke.json", rows)
    finally:
        runtime.ANSWER_PROMPT = PROMPTS["B"]
        pipeline.prompt_sha256 = runtime._sha256(PROMPTS["B"])
        ui.close()


if __name__ == "__main__":
    started = time.perf_counter()
    application = runtime.Pipeline()
    print(f"Initialized local retrieval in {time.perf_counter()-started:.2f} s", flush=True)
    cases = freeze(application)
    print("Frozen source key, rubric and retrieval for 20 cases", flush=True)
    run_pairs(application, cases)
    smoke(application, next(c["question"] for c in cases if c["id"] == "C01"))
