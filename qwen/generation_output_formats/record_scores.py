"""Write the literal displayed answers, manual scores, and protected-file check."""
import csv
import hashlib
import json
import statistics
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).parent


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    frozen = load("RUN_MANIFEST.json")
    before = load("PROTECTED_BEFORE.json")
    modified = [name for name, value in before.items() if not Path(name).is_file() or sha(Path(name)) != value]
    for name, value in frozen["implementation_hashes"].items():
        assert sha(ROOT / name) == value, name
    assert sha(ROOT / "FROZEN_INPUTS.json") == frozen["frozen_inputs_sha256"]
    integrity = {"checked": len(before), "changed": modified}
    raw = (ROOT / "results/generation-config-15.jsonl").read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in raw]
    assert len(rows) == 14 and len({(r["id"], r["arm"]) for r in rows}) == 14
    with (ROOT / "review.psv").open(encoding="utf-8-sig") as scorefile:
        scores = {(r["id"], r["arm"]): r for r in csv.DictReader(scorefile, delimiter="|")}
    assert len(scores) == 14
    md = ["# Exact answers from the generation experiment", "",
          "A used the original claim schema. B used plain text with inline IDs. C used the simpler JSON schema with inline IDs. The raw log also contains the exact prompts and requests.", "",
          "The limit was 15 inference calls. The first A comparison response was lost to a harness assertion. Fourteen responses were retained and scored.", ""]
    summary = {}
    for arm in ("A", "B", "C"):
        selected = [r for r in rows if r["arm"] == arm]
        reviews = [scores[(r["id"], arm)] for r in selected]
        summary[arm] = {"evaluated": len(selected), "quality": dict(Counter(s["grade"] for s in reviews)),
                        "unsupported_displayed": sum(s["unsupported"] == "yes" for s in reviews),
                        "median_seconds": statistics.median(r["result"]["seconds"] for r in selected)}
    for id in frozen["question_order"]:
        case = frozen["cases"][id]
        md.extend([f"## {id}", "", case["question"], "", f"Expected answer — {case['expected']}", ""])
        for arm in ("A", "B", "C"):
            md.extend([f"### {arm}", ""])
            if (id,arm) not in scores:
                md.extend(["Inference completed. Exact response unavailable because the harness discarded it.", ""])
                continue
            row = next(r for r in rows if (r["id"],r["arm"]) == (id,arm))
            result = row["result"]
            score = scores[id,arm]
            md.extend(["```text", result["answer"], "```", "",
                       f"{result['seconds']:.2f} s. {score['grade']}. {score['notes']}", ""])
    (ROOT / "EXACT_ANSWERS.md").write_text("\n".join(md), encoding="utf-8")
    (ROOT / "results/scorecard.json").write_text(
        json.dumps({"metrics": summary, "integrity": integrity, "reviews": list(scores.values()), "lost_response": frozen["prior_attempts"]}, indent=2),
        encoding="utf-8")
    print(json.dumps({"metrics": summary, "integrity": integrity}))


if __name__ == "__main__":
    main()
