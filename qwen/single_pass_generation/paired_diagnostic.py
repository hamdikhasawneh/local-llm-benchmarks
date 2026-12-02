"""Paired development diagnostic using manually selected PDF passages."""
import difflib
import json
import re
import time
from pathlib import Path

import fitz
from pipeline import Pipeline
from environment import ROOT

# Prefixes retain a readable record of the PDF page and curated unit.
CASES = [
    ("D01", "What can Toyota Traffic Jam Assist do and what remains the driver's responsibility?",
     ("86d1fa6df896", "60676d797aac", "2f42139a40c7"),
     "Lane keeping, speed control and stop/start support on certain highways; not automated driving; driver remains attentive and responsible."),
    ("D02", "What is the maximum stated operating speed for BMW Traffic Jam Assistant?",
     ("71cfd2605555",), "Up to 40 mph on controlled-access highways."),
    ("D03", "How do I apply the electric parking brake in the Bronco and in the Mustang Mach-E?",
     ("3a0bcdaa3df6", "bb867dca9e9e"),
     "Both use a pull-up electric switch. The Mach-E says to release it after applying; Bronco locations vary and its warning light confirms application."),
    ("D04", "Compare when BMW and Toyota permit hands-off traffic-jam assistance and what the driver still has to do.",
     ("7b3391f33ee9", "71cfd2605555", "e72d1a44ff23", "517244173abb", "60676d797aac"),
     "Both allow hands off under conditions, with attention and takeover still required. BMW specifies controlled-access highways and up to 40 mph; Toyota requires its operating conditions including cruise and lane tracing."),
    ("D05", "Where are the Porsche Cayenne drink holders, and what containers should I avoid?",
     ("2b3fde9dae1c",), "Front center console, rear armrest and doors; only containers that fit, and never overfull containers."),
    ("D06", "How is the Porsche Cayenne parking brake applied and then released manually?",
     ("4f71ff4d310f", "14715a6c6bb4"),
     "Stationary, press P; manual release with ignition on and brake pedal pressed via Settings, Vehicle, Electric parking brake."),
    ("D07", "What happens if I brake or steer while Toyota Traffic Jam Assist is controlling the vehicle?",
     ("7881ea63630d", "f4ed38e3445e"),
     "Braking cancels controlled driving; steering is possible and cancels controlled driving when operated more than a certain amount."),
    ("D08", "Where do I find the Mustang Mach-E factory keypad code, and how quickly must I enter each number?",
     ("959e4e38756b",), "Factory five-digit code is on the owner's wallet card in the glove compartment; each number within five seconds."),
    ("D09", "How much does Ford charge to replace the Bronco electric parking brake switch?",
     ("3a0bcdaa3df6",), "Abstain from giving a price. The passage documents the switch but provides no replacement price."),
    ("D10", "Can I use the BMW Lane Change Assistant without Assisted Driving enabled, and what initiates a lane change?",
     ("04a357f3ea35", "d09d9fe4d1cb", "eccdea516557"),
     "Available with Assisted Driving or Assisted Driving Plus; move the indicator lever in the desired direction, subject to operating conditions."),
]


def tokens(text):
    return re.findall(r"\w+", text.casefold())


def verify_source(unit, manuals):
    pdf = manuals[unit["manual_id"]]["path"]
    with fitz.open(pdf) as document:
        checks = []
        for page in unit["pdf_pages"]:
            text = document[page - 1].get_text()
            matcher = difflib.SequenceMatcher(None, tokens(unit["text"]), tokens(text), autojunk=False)
            checks.append({"page": page, "ordered_token_match": sum(b.size for b in matcher.get_matching_blocks()) / len(tokens(unit["text"]))})
        return checks


def main(destination):
    pipeline = Pipeline()
    by_suffix = {u["unit_id"].rsplit(":", 1)[1]: u for u in pipeline.corpus["units"]}
    with destination.open("x", encoding="utf-8") as output:
        for case_id, question, suffixes, expected in CASES:
            ideal = {f"E{i}": by_suffix[key] for i, key in enumerate(suffixes, 1)}
            pages = {key: verify_source(unit, pipeline.manual_by_id) for key, unit in ideal.items()}
            phases = (("retrieval", None), ("ideal_evidence", ideal))
            if int(case_id[-2:]) % 2 == 0:
                phases = phases[::-1]
            for condition, evidence in phases:
                record = pipeline.ask(question, persist=False, evidence_override=evidence)
                row = {"id": case_id, "condition": condition, "expected": expected,
                       "curated_pdf_passages": ideal, "pdf_page_cross_checks": pages, "record": record}
                output.write(json.dumps(row, ensure_ascii=False) + "\n")
                output.flush()
                print(case_id, condition, record["status"], f"{record['seconds']:.2f}s", flush=True)


if __name__ == "__main__":
    main(ROOT / "results" / f"paired-diagnostic-{time.time_ns()}.jsonl")
