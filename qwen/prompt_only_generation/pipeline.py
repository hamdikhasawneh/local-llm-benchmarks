"""Grounded Qwen answer generation with per-claim source validation."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import threading
import time
import uuid
from pathlib import Path
from typing import Any

import requests

from environment import ROOT, configure

configure()

import torch

from ingest import VERSION as INGEST_VERSION
from ingest import registry
from retrieval import SharedIndex
from routing import resolve, conversational_reply
from single_pass_answer import build_context, validate_claim


torch.set_num_threads(4)

VERSION = "single-pass-generative-rag-1"
MODEL_NAME = "qwen2.5:3b"
MODEL_ENDPOINT = "http://127.0.0.1:11434"
EXPECTED_MANUAL_IDS = {
    "bmw_adas_2024",
    "ford_bronco_2024",
    "ford_mustang_mache_2024",
    "porsche_cayenne_quickstart",
    "toyota_land_cruiser_2027_assistance",
}
MAX_QUESTION_LENGTH = 1200
MAX_CLAIMS = 8
MAX_SOURCES_PER_CLAIM = 3
MAX_PROMPT_BYTES = 24000
ANSWER_PROMPT = (
    "You are an intelligent automotive assistant with access to vehicle manuals. "
    "Your goal is to understand what the user wants to know and provide a direct, "
    "meaningful and natural answer based exclusively on the supplied evidence. "

    "Identify the user's intention before answering. "
    "Do not simply reproduce, list or summarize retrieved passages. "
    "Instead, interpret the relevant information, connect related facts, "
    "and explain what they mean in the context of the question. "

    "Adapt your response to the question: "
    "For factual questions, provide the exact answer directly. "
    "For procedural questions, provide clear and ordered instructions. "
    "For explanations, describe the functionality and its practical meaning. "
    "For comparisons, identify meaningful similarities and differences "
    "across the requested vehicles and explain them together rather than "
    "listing each vehicle's information independently. "
    "For broad questions, synthesize the main relevant features into "
    "a coherent overview without unnecessary technical details. "

    "You may draw logical conclusions from the supplied evidence, "
    "but must not introduce external facts or unsupported assumptions. "
    "Do not interpret missing information as evidence that a feature "
    "is unavailable. Do not introduce unsupported guarantees, universal "
    "rules, exclusivity claims or safety rankings. "

    "Preserve relevant numbers, units, component names, operating conditions, "
    "equipment qualifications, safety warnings and negations. "
    "Exclude details that do not contribute to answering the question. "

    "If the evidence is incomplete, answer the supported parts and "
    "clearly explain what cannot be established. "

    "Use concise, conversational language. Begin with the direct answer, "
    "then provide supporting explanations where necessary. "
    "Avoid unnecessary repetition and lengthy extracts from the manuals. "

    "Associate every factual claim with one to three supporting evidence IDs. "
    "Do not invent evidence IDs."
)


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def latest_corpus() -> dict[str, Any]:
    files = sorted((ROOT / "results").glob("ingestion-*.json"))
    if not files:
        raise FileNotFoundError("The isolated ingestion corpus is missing.")
    corpus = json.loads(files[-1].read_text(encoding="utf-8"))
    if corpus.get("version") != INGEST_VERSION:
        raise RuntimeError("The isolated ingestion version changed; rebuild this copy's corpus.")
    current_hashes = [
        (row["manual_id"], row["sha256"]) for row in registry()
    ]
    corpus_hashes = [
        (row["manual_id"], row["sha256"]) for row in corpus["manuals"]
    ]
    if current_hashes != corpus_hashes:
        raise RuntimeError("A source PDF changed; refresh the isolated corpus before answering.")
    if {row["manual_id"] for row in corpus["manuals"]} != EXPECTED_MANUAL_IDS:
        raise RuntimeError("The isolated corpus must contain all five expected manuals.")
    return corpus


class Pipeline:
    def __init__(self) -> None:
        self.http = requests.Session()
        self.http.trust_env = False
        response = self.http.get(MODEL_ENDPOINT + "/api/tags", timeout=(3, 10))
        response.raise_for_status()
        self.model_record = next(
            (
                model for model in response.json().get("models", [])
                if model.get("name") == MODEL_NAME
            ),
            None,
        )
        if self.model_record is None:
            raise RuntimeError(
                f"Existing local model {MODEL_NAME} is unavailable; no download was attempted."
            )
        self.corpus = latest_corpus()
        self.manuals = self.corpus["manuals"]
        self.manual_by_id = {manual["manual_id"]: manual for manual in self.manuals}
        self.index = SharedIndex(self.corpus)
        self.lock = threading.RLock()
        self.prompt_sha256 = _sha256(ANSWER_PROMPT)
        self.options = {
            "temperature": 0,
            "num_ctx": 4096,
            "num_thread": 6,
            "num_batch": 128,
        }

    def _generate(
        self,
        question: str,
        route: dict[str, Any],
        evidence: dict[str, dict[str, Any]],
        record: dict[str, Any],
    ) -> list[dict[str, Any]]:
        passages, used_evidence = build_context(evidence, route)
        if not used_evidence:
            record["insufficient_from_model"] = True
            return []
        record["generation_context"] = {
            "source_ids": list(used_evidence),
            "characters": len(passages),
            "bytes": len(passages.encode("utf-8")),
        }
        evidence_ids = list(used_evidence)
        schema = {
            "type": "object",
            "properties": {
                "claims": {
                    "type": "array",
                    "maxItems": 8,
                    "items": {
                        "type": "object",
                        "properties": {
                            "text": {"type": "string"},
                            "source_ids": {
                                "type": "array",
                                "minItems": 1,
                                "maxItems": 3,
                                "items": {"type": "string", "enum": evidence_ids},
                            },
                        },
                        "required": ["text", "source_ids"],
                        "additionalProperties": False,
                    },
                },
                "insufficient": {"type": "boolean"},
            },
            "required": ["claims", "insufficient"],
            "additionalProperties": False,
        }
        user_content = f"Question: {question}\n\nRetrieved evidence:\n{passages}"
        if len(user_content.encode("utf-8")) > MAX_PROMPT_BYTES:
            raise ValueError("Retrieved passages exceed the bounded generation prompt.")
        payload = {
            "model": MODEL_NAME,
            "stream": False,
            "keep_alive": "2h",
            "messages": [
                {"role": "system", "content": ANSWER_PROMPT},
                {"role": "user", "content": user_content},
            ],
            "options": dict(self.options, num_predict=300),
            "format": schema,
        }
        started = time.perf_counter()
        response = self.http.post(
            MODEL_ENDPOINT + "/api/chat",
            json=payload,
            timeout=(5, 120),
        )
        response.raise_for_status()
        body = response.json()
        elapsed = time.perf_counter() - started
        record.setdefault("inference_calls", []).append({
            "stage": "single_pass_generation",
            "seconds": elapsed,
            "model": body.get("model"),
            "prompt_eval_count": body.get("prompt_eval_count"),
            "eval_count": body.get("eval_count"),
            "done_reason": body.get("done_reason"),
            "prompt_sha256": _sha256(user_content),
            "response_sha256": _sha256(body.get("message", {}).get("content", "")),
        })
        record["raw_model_output"] = body.get("message", {}).get("content", "")
        if body.get("error") or not body.get("done") or body.get("done_reason") == "length":
            raise ValueError("The local generator returned an incomplete response.")
        result = json.loads(body["message"]["content"])
        if not isinstance(result, dict) or not isinstance(result.get("claims"), list) or not isinstance(result.get("insufficient"), bool):
            raise ValueError("Invalid single-pass structured output")
        record["raw_generation"] = result
        claims = []
        rejected = []
        for claim in result["claims"]:
            validated = validate_claim(claim, used_evidence, route)
            if validated:
                claims.append(validated)
            else:
                rejected.append(claim)
        record["rejected_claims"] = rejected
        record["insufficient_from_model"] = result["insufficient"]
        record["validated_claims"] = claims
        return claims

    def _format_answer(
        self,
        route: dict[str, Any],
        evidence: dict[str, dict[str, Any]],
        claims: list[dict[str, Any]],
        insufficient_evidence: bool,
        rejected: list[dict[str, str]],
    ) -> tuple[str, list[dict[str, Any]], str]:
        if not claims:
            note = (
                "I couldn't establish an answer from the supplied manual passages."
                if not rejected
                else "I couldn't safely verify a claim from the retrieved manual passages."
            )
            return note, [], "insufficient_evidence"

        lines = []
        citations = []
        covered_manuals = set()
        for claim in claims:
            sources_by_manual = {}
            for source_id in claim["source_ids"]:
                unit = evidence[source_id]
                manual_id = unit["manual_id"]
                pages = sorted(set(unit["pdf_pages"]))
                covered_manuals.add(manual_id)
                sources_by_manual.setdefault(manual_id, set()).update(pages)
                citations.append({
                    "manual_id": manual_id,
                    "manual_name": unit["manual_name"],
                    "source_id": source_id,
                    "unit_id": unit["unit_id"],
                    "pdf_pages": pages,
                    "claim": claim["text"],
                })
            labels = []
            for manual_id, pages in sources_by_manual.items():
                label = "p." if len(pages) == 1 else "pp."
                page_numbers = ", ".join(str(page) for page in sorted(pages))
                labels.append(f"{self.manual_by_id[manual_id]['name']}, PDF {label} {page_numbers}")
            lines.append(f"{claim['text']} [{'; '.join(labels)}]")
        missing = set(route["manual_ids"]) - covered_manuals if route["comparison"] else set()
        incomplete = bool(insufficient_evidence or rejected or missing)
        for manual_id in sorted(missing):
            lines.append(f"{self.manual_by_id[manual_id]['vehicle']}: insufficient evidence.")
        if incomplete:
            lines.append("The retrieved passages do not establish every requested detail.")
        return "\n\n".join(lines), citations, "partial_answer" if incomplete else "source_checked_answer"

    def ask(
        self,
        question: str,
        history: list[dict[str, Any]] | None = None,
        cancelled: Any = None,
        persist: bool = True,
        evidence_override: dict | None = None,
    ) -> dict[str, Any]:
        with self.lock:
            return self._ask(question, history or [], cancelled or (lambda: False), persist, evidence_override)

    def _ask(
        self,
        question: str,
        history: list[dict[str, Any]],
        cancelled: Any,
        persist: bool,
        evidence_override: dict | None,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        question = " ".join(str(question or "").split())
        record: dict[str, Any] = {
            "question": question,
            "pipeline_version": VERSION,
            "corpus_sha256": self.corpus["corpus_sha256"],
            "model_name": MODEL_NAME,
            "model_digest": self.model_record["digest"],
            "prompt_sha256": self.prompt_sha256,
            "inference_calls": [],
            "fallback_used": False,
            "condition": "retrieval" if evidence_override is None else "ideal_evidence",
        }

        def finish(answer: str, status: str, **extras: Any) -> dict[str, Any]:
            record.update(
                answer=answer,
                status=status,
                seconds=time.perf_counter() - started,
                **extras,
            )
            if persist:
                record["record_path"] = self.save_record(record)
            return record

        if not question:
            return finish("Please ask about the supplied vehicle manuals.", "empty")
        if len(question) > MAX_QUESTION_LENGTH:
            return finish("Please shorten your question to 1,200 characters.", "invalid")
        if cancelled():
            return finish("Request cancelled.", "cancelled")
        social = conversational_reply(question)
        if social:
            return finish(social,"conversation",citations=[])
        route = resolve(question, history, self.manuals)
        record["route"] = route
        if not route["manual_ids"]:
            names = ", ".join(manual["vehicle"] for manual in self.manuals)
            return finish(f"Please specify one of the indexed manuals: {names}.", "clarification")

        try:
            retrieval = self.index.retrieve(route) if evidence_override is None else {"evidence": evidence_override}
            record["retrieval"] = retrieval
            record["searched_manuals"] = list(route["manual_ids"])
            evidence = retrieval.get("evidence", {})
            if not evidence:
                return finish(
                    "The indexed manual passages do not establish an answer to that question.",
                    "insufficient_evidence",
                )
            claims = self._generate(route["query"], route, evidence, record)
            rejected = record.get("rejected_claims", [])
            if cancelled():
                return finish("Request cancelled.", "cancelled")
            answer, citations, status = self._format_answer(
                route, evidence, claims, record.get("insufficient_from_model", False), rejected,
            )
            record["citations"] = citations
            return finish(answer, status)
        except (
            requests.RequestException,
            ValueError,
            KeyError,
            TypeError,
            RuntimeError,
        ) as exc:
            record["error"] = str(exc)
            return finish(
                "I couldn't establish an answer from the supplied manual passages.",
                "insufficient_evidence",
                citations=[],
            )

    @staticmethod
    def save_record(record: dict[str, Any]) -> str:
        results = ROOT / "results"
        results.mkdir(parents=True, exist_ok=True)
        filename = (
            "question-"
            + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            + "-"
            + uuid.uuid4().hex[:6]
            + ".json"
        )
        path = results / filename
        with path.open("x", encoding="utf-8") as stream:
            json.dump(record, stream, ensure_ascii=False, indent=2)
        return str(path)
