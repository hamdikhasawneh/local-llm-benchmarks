"""Print compact rows for content review without modifying benchmark artifacts."""
import json
import re
from pathlib import Path

root = Path(__file__).parent
cases = {c["id"]: c for c in json.loads((root / "FROZEN_BENCHMARK.json").read_text(encoding="utf-8"))["cases"]}
for line in (root / "results/prompt-ab.jsonl").read_text(encoding="utf-8").splitlines():
    entry = json.loads(line)
    result = entry["result"]
    print(entry["id"], entry["arm"], result["status"], " ".join(result["answer"].split()))
    if result.get("error") or result.get("rejected_claims"):
        print("    raw:", result.get("raw_model_output"), "error:", result.get("error"), "rejected:", result.get("rejected_claims"))
