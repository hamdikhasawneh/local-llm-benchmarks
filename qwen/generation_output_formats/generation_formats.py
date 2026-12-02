"""Inline response contracts and deterministic translation to existing claims."""
import json
import re

ID = re.compile(r"\[(E\d+)\]")
RUN = re.compile(r"((?:\s*\[E\d+\])+)([.!?]?)")
INLINE_PROMPT = (
    " Put one to three supporting IDs immediately after each factual sentence, like [E1][E2]."
)
B_PROMPT = INLINE_PROMPT + " Return plain prose only. Use a final separate line INSUFFICIENT if any requested information is unavailable."
C_PROMPT = INLINE_PROMPT + " Put the prose in answer. List exactly its inline IDs in source_ids. Set insufficient if any requested information is unavailable."


def answer_schema(ids):
    return {"type": "object", "properties": {
        "answer": {"type": "string"},
        "source_ids": {"type": "array", "uniqueItems": True, "items": {"type": "string", "enum": ids}},
        "insufficient": {"type": "boolean"},
    }, "required": ["answer", "source_ids", "insufficient"], "additionalProperties": False}


def parse_inline(raw, mode, allowed):
    if mode == "C":
        value = json.loads(raw)
        if (not isinstance(value, dict) or not isinstance(value.get("answer"), str)
                or not isinstance(value.get("source_ids"), list)
                or any(not isinstance(x, str) for x in value["source_ids"])
                or not isinstance(value.get("insufficient"), bool)):
            raise ValueError("Invalid simplified output contract")
        text, ids, insufficient = value["answer"].strip(), value["source_ids"], value["insufficient"]
        if len(set(ids)) != len(ids) or set(ids) != set(ID.findall(text)):
            raise ValueError("Inline and top-level identifiers disagree")
    else:
        text = raw.strip()
        parts = text.splitlines()
        insufficient = bool(parts and parts[-1].strip() == "INSUFFICIENT")
        if insufficient:
            text = "\n".join(parts[:-1]).strip()
    claims = []
    position = 0
    for match in RUN.finditer(text):
        claim = text[position:match.start()].strip()
        ids = list(dict.fromkeys(ID.findall(match[1])))
        if not claim or not set(ids) <= allowed or len(ids) > 3:
            raise ValueError("Invalid inline evidence span")
        claims.append({"text": claim + match[2], "source_ids": ids})
        position = match.end()
    if text[position:].strip() or len(claims) > 8 or (not claims and not insufficient):
        raise ValueError("Uncited, empty, or over-limit inline answer")
    return {"claims": claims, "insufficient": insufficient}
