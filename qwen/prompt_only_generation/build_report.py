"""Combine human score notes, frozen cases and unmodified model evidence into a report."""
import csv
import hashlib
import json
import math
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8-sig"))


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def summarize(rows):
    answers = [r["result"] for r in rows]
    calls = [call for a in answers for call in a["inference_calls"]]
    times = sorted(a["seconds"] for a in answers)
    return {
        "quality": dict(Counter(r["review"]["grade"] for r in rows)),
        "question_echoes": sum(r["review"]["echo"] for r in rows),
        "unsupported_answers": sum(r["review"]["unsupported"] for r in rows),
        "integrated_answers": sum(r["review"]["integrated"] for r in rows),
        "calls": sum(len(r["exchanges"]) for r in rows),
        "truncated": sum(call.get("done_reason") == "length" for call in calls),
        "empty_claims": sum(a.get("raw_generation", {}).get("claims") == [] for a in answers),
        "rejected_claims": sum(len(a.get("rejected_claims", [])) for a in answers),
        "requests_with_rejections": sum(bool(a.get("rejected_claims")) for a in answers),
        "median_s": statistics.median(times),
        "p90_s": times[math.ceil(.9*len(times))-1],
        "max_s": max(times),
        "prompt_tokens": sum(c.get("prompt_eval_count") or 0 for c in calls),
        "generated_tokens": sum(c.get("eval_count") or 0 for c in calls),
    }


def citation_audit(case, row):
    evidence = case["retrieval"]["evidence"]
    supplied = set(row["result"].get("generation_context", {}).get("source_ids", []))
    return all(
        (source := evidence.get(c["source_id"])) is not None and c["source_id"] in supplied
        and source["manual_id"] == c["manual_id"] and set(source["pdf_pages"]) == set(c["pdf_pages"])
        for c in row["result"].get("citations", [])
    )


def main():
    frozen = read("FROZEN_BENCHMARK.json")
    baseline = read("PROTECTED_BEFORE.json")
    for name, digest in frozen["hashes"].items():
        assert sha(ROOT / name) == digest, f"Frozen input changed: {name}"
    changed = [name for name, digest in baseline["files"].items()
               if not Path(name).is_file() or sha(Path(name)) != digest]
    integrity = {"checked": len(baseline["files"]), "changed": changed,
                 "missing_at_start": baseline["missing_at_start"]}
    (ROOT / "INTEGRITY_AFTER.json").write_text(json.dumps(integrity, indent=2), encoding="utf-8")
    raw = [json.loads(line) for line in (ROOT / "results/prompt-ab.jsonl").read_text(encoding="utf-8").splitlines()]
    with (ROOT / "review.psv").open(encoding="utf-8-sig") as stream:
        reviews = {(r["id"], r["arm"]): r for r in csv.DictReader(stream, delimiter="|")}
    assert len(raw) == len(reviews) == 40
    cases = {c["id"]: c for c in frozen["cases"]}
    for row in raw:
        review = reviews[row["id"], row["arm"]]
        for k in ("echo", "unsupported", "integrated"):
            review[k] = review[k] == "1"
        row["review"] = review
        row["citation_mapping_valid"] = citation_audit(cases[row["id"]], row)
    arms = {arm: summarize([r for r in raw if r["arm"] == arm]) for arm in ("A","B")}
    pairs = {cid: {r["arm"]: r["result"]["seconds"] for r in raw if r["id"] == cid} for cid in cases}
    deltas = [r["B"] - r["A"] for r in pairs.values()]
    positive = sum(x > 0 for x in deltas)
    negative = sum(x < 0 for x in deltas)
    n = positive + negative
    latency_pairs = {"median_B_minus_A_s": statistics.median(deltas), "B_slower_pairs": positive,
                     "A_slower_pairs": negative,
                     "two_sided_sign_test_p": min(1, 2 * sum(math.comb(n,i) for i in range(min(positive,negative)+1)) / 2**n)}
    (ROOT / "results/benchmark-results.json").write_text(
        json.dumps({"metrics": arms, "paired_latency": latency_pairs, "integrity": integrity, "cases": frozen["cases"], "answers": raw}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    report = [(ROOT / "report_intro.md").read_text(encoding="utf-8-sig").strip(), "", "## Metrics", "",
              "| Metric | A | B |", "| --- | ---: | ---: |"]
    for grade in ("complete","partial","incorrect","correct_abstention","false_refusal"):
        report.append(f"| {grade.replace('_',' ').title()} | {arms['A']['quality'].get(grade,0)} | {arms['B']['quality'].get(grade,0)} |")
    for k in ("question_echoes","unsupported_answers","integrated_answers","calls","truncated","empty_claims","rejected_claims","requests_with_rejections","median_s","p90_s","max_s","prompt_tokens","generated_tokens"):
        a, b = arms["A"][k], arms["B"][k]
        if isinstance(a,float):
            a,b=f"{a:.2f}",f"{b:.2f}"
        report.append(f"| {k.replace('_',' ').capitalize()} | {a} | {b} |")
    for arm in ("A","B"):
        score = sum(bool(r["result"].get("citations")) and r["citation_mapping_valid"] for r in raw if r["arm"]==arm)
        report.append(f"| {arm} responses with valid citation mappings | {score if arm=='A' else '—'} | {score if arm=='B' else '—'} |")
    report.extend(["", f"Prompt B was slower in {positive} of {n} non-tied pairs. Median paired change: {latency_pairs['median_B_minus_A_s']:+.2f} s. Two-sided sign test p = {latency_pairs['two_sided_sign_test_p']:.3f}. Treat this as exploratory because the small convenience sample uses a shared local service and only one run per arm.", "", "## Exact system prompts", ""])
    for arm in ("A","B"):
        report.extend([f"### {arm}", "", "```text", frozen["prompts"][arm], "```", ""])
    report.extend(["## Question-by-question review", ""])
    for cid, case in cases.items():
        report.extend([f"### {cid} · {case['category']}", "", case["question"], "", f"**Expected** — {case['expected']}", ""])
        for src in case["expected_sources"]:
            unit = src["unit"]
            pages = ", ".join(map(str,unit["pdf_pages"]))
            report.append(f"- {unit['manual_name']}, PDF p. {pages} (`{unit['unit_id']}`)")
        for arm in ("A","B"):
            row = next(r for r in raw if r["id"]==cid and r["arm"]==arm)
            answer = row["result"]
            report.extend(["", f"**Prompt {arm}** — {row['review']['grade'].replace('_',' ')}. {row['review']['note']}", "",
                           "Raw model output", "", "```text", answer.get("raw_model_output",""), "```", "",
                           "Displayed answer", "", "```text", answer["answer"], "```", "",
                           f"Latency {answer['seconds']:.2f} s. Rejected claims {len(answer.get('rejected_claims',[]))}."])
        report.append("")
    report.extend(["## Integrity and artifacts","",
                   f"Compared {integrity['checked']:,} protected files with the pre-copy snapshot. Differences: {len(changed)}. Missing at start: {len(integrity['missing_at_start'])}. The frozen executable and benchmark inputs also match their recorded hashes.",
                   "", "- [Frozen questions, expected answers, source passages, evidence, model configuration and rubric](FROZEN_BENCHMARK.json)",
                   "- [Exact API request and response, validation, citations and timing for each run](results/prompt-ab.jsonl)",
                   "- [Machine-readable benchmark and review](results/benchmark-results.json)",
                   "- [Gradio smoke capture](results/gradio-smoke.json)",
                   "- [Protected file check](INTEGRITY_AFTER.json)", ""])
    (ROOT / "PROMPT_EXPERIMENT_REPORT.md").write_text("\n".join(report), encoding="utf-8")
    print(json.dumps(arms))
    print(json.dumps(integrity))


if __name__ == "__main__":
    main()
