"""Run the five hand-prepared evidence cases through local Ollama exactly once."""
import json
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT.parent / "generation_config_experiment" / "RUN_MANIFEST.json"
MODEL = "qwen2.5:3b"
ENDPOINT = "http://127.0.0.1:11434"
SYSTEM_PROMPT = (
    "Answer the question directly using only the supplied facts. Explain relationships and differences naturally. "
    "Preserve all relevant conditions and qualifications. Do not add facts or conclusions that are not established "
    "by the evidence. If the information is unavailable, say so. Avoid repetition."
)


def main():
    prior = json.loads(MANIFEST.read_text(encoding="utf-8"))
    prepared = json.loads((ROOT / "prepared_evidence.json").read_text(encoding="utf-8-sig"))
    assert list(prepared) == prior["question_order"] and len(prepared) == 5
    sources = {}
    for key, case in prior["cases"].items():
        sources[key] = {
            "question": case["question"],
            "sources": {
                src_id: {field: unit[field] for field in ("unit_id", "manual_name", "manual_id", "pdf_pages")}
                for src_id, unit in case["verified_evidence"].items()
            },
        }
    with (ROOT / "sources.json").open("x", encoding="utf-8") as stream:
        json.dump(sources, stream, indent=2, ensure_ascii=False)

    session = requests.Session()
    session.trust_env = False
    tags = session.get(ENDPOINT + "/api/tags", timeout=5, allow_redirects=False)
    if tags.status_code != 200:
        raise RuntimeError("Unable to check the local model")
    model = next(row for row in tags.json()["models"] if row["name"] == MODEL)
    if model["digest"] != prior["model"]["digest"]:
        raise RuntimeError("The installed model digest differs from the saved diagnostic")

    destination = ROOT / "raw_results.jsonl"
    with destination.open("x", encoding="utf-8") as stream:
        for key, facts in prepared.items():
            question = sources[key]["question"]
            payload = {"model": MODEL, "stream": False, "keep_alive": "2h",
                       "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 512,
                                   "num_thread": 6, "num_batch": 128},
                       "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                                    {"role": "user", "content": f"Supplied facts:\n{facts}\n\nQuestion: {question}"}]}
            row = {"id": key, "model_digest": model["digest"], "quantization": model["details"]["quantization_level"],
                   "question": question, "prepared_evidence": facts, "request": payload}
            started = time.perf_counter()
            try:
                response = session.post(ENDPOINT + "/api/chat", json=payload,
                                        timeout=(5, 180), allow_redirects=False)
                row.update(status_code=response.status_code, raw_http_response=response.text)
                if response.status_code == 200:
                    row["response"] = response.json()
            except (requests.RequestException, ValueError) as exc:
                row["error"] = repr(exc)
            row["seconds"] = time.perf_counter() - started
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            print(key, f"{row['seconds']:.2f}s", row.get("response", {}).get("done_reason", row.get("error")), flush=True)


if __name__ == "__main__":
    main()
