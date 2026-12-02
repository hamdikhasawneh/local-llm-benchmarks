"""Single-pass grounded context construction and lightweight claim checks."""
from __future__ import annotations

import re
from itertools import zip_longest


def build_context(evidence: dict, route: dict, char_limit: int = 7000) -> tuple[str, dict]:
    ordered = []
    for source_id, source in evidence.items():
        vehicle = source.get("vehicle", "")
        section = source.get("section", "")
        pages = ", ".join(str(page) for page in sorted(set(source.get("pdf_pages", []))))
        ordered.append(
            (source_id, source,
             f"[{source_id}] {source.get('manual_name', '')} | {vehicle} | PDF p. {pages} | {section}\n{source['text']}")
        )
    if route.get("comparison"):
        vehicles = route["manual_ids"]
        groups = {manual_id: [] for manual_id in vehicles}
        for source_id, source, passage in ordered:
            groups.setdefault(source["manual_id"], []).append((source_id, source, passage))
        ordered = []
        for batch in zip_longest(*(groups[manual_id] for manual_id in vehicles)):
            ordered.extend(item for item in batch if item is not None)

    parts = []
    used = {}
    size = 0
    for source_id, source, passage in ordered:
        encoded = len(passage.encode("utf-8")) + (2 if parts else 0)
        if size + encoded > char_limit:
            continue
        parts.append(passage)
        used[source_id] = source
        size += encoded
    return "\n\n".join(parts), used


def claim_numbers(text: str) -> set[str]:
    return set(re.findall(
        r"\b\d+(?:[.,]\d+)?(?:\s*(?:mph|km/h|seconds?|minutes?|hours?|days?|years?|miles?|km|metres?|meters?|feet|ft|lb\.?\s*ft|n[ .]?m))?\b",
        text.lower(),
    ))


def validate_claim(claim: dict, evidence: dict, route: dict) -> dict | None:
    if not isinstance(claim, dict):
        return None
    text = str(claim.get("text") or "").strip()
    source_ids = claim.get("source_ids")
    if not text or not isinstance(source_ids, list) or not source_ids:
        return None
    if len(source_ids) > 3 or any(not isinstance(source_id, str) for source_id in source_ids):
        return None
    allowed = set(route["manual_ids"])
    source_text = []
    valid_ids = []
    for source_id in dict.fromkeys(source_ids):
        source = evidence.get(source_id)
        if not source or source["manual_id"] not in allowed or not source.get("pdf_pages"):
            return None
        valid_ids.append(source_id)
        source_text.append(source["text"])
    combined = "\n".join(source_text)
    if claim_numbers(text) - claim_numbers(combined):
        return None
    negations = r"\b(?:does not|do not|cannot|can not|never|no longer|not)\b"
    if re.search(negations, text, re.I) and not re.search(negations, combined, re.I):
        return None
    return {"text": text, "source_ids": valid_ids}
