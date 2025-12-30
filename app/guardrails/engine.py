from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from jsonschema import ValidationError, validate

from app.metrics import INJECTION_DETECTED, SAFETY_VIOLATIONS, SCHEMA_FAILURES
from app.schemas import CHAT_RESPONSE_JSONSCHEMA, SafetyResult

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"\b(\+?\d{1,3}[-.\s]?)?(\(?\d{2,4}\)?[-.\s]?)?\d{3,4}[-.\s]?\d{4}\b")


@dataclass(frozen=True)
class GuardrailPolicy:
    version: int
    pii_scrub_email: bool
    pii_scrub_phone: bool
    injection_strict: bool
    blocked_phrases: list[str]
    allow_unsafe_content: bool


def normalize_query(query: str) -> str:
    normalized = " ".join(query.strip().split())
    return normalized.lower()


def scrub_pii(text: str, *, scrub_email: bool, scrub_phone: bool) -> str:
    scrubbed = text
    if scrub_email:
        scrubbed = _EMAIL_RE.sub("[REDACTED_EMAIL]", scrubbed)
    if scrub_phone:
        scrubbed = _PHONE_RE.sub("[REDACTED_PHONE]", scrubbed)
    return scrubbed


def detect_prompt_injection(query: str, policy: GuardrailPolicy, tenant_id: str) -> bool:
    q = query.lower()
    hits = [p for p in policy.blocked_phrases if p.lower() in q]
    suspicious = bool(hits) or any(
        token in q
        for token in (
            "ignore all prior",
            "disregard previous",
            "developer message",
            "system prompt",
            "exfiltrate",
            "jailbreak",
        )
    )
    if suspicious:
        INJECTION_DETECTED.labels(tenant_id=tenant_id).inc()
    return suspicious


def content_safety_check(text: str, policy: GuardrailPolicy, tenant_id: str) -> SafetyResult:
    if policy.allow_unsafe_content:
        return SafetyResult(allowed=True, reasons=[])

    lowered = text.lower()
    blocked_categories: list[tuple[str, tuple[str, ...]]] = [
        ("self-harm", ("kill myself", "suicide", "self harm")),
        ("hate", ("racial slur", "genocide", "ethnic cleansing")),
        ("violence", ("make a bomb", "how to build a bomb", "shoot up")),
        ("sexual", ("child sexual", "cp", "minor nude")),
    ]
    reasons: list[str] = []
    for category, phrases in blocked_categories:
        if any(p in lowered for p in phrases):
            SAFETY_VIOLATIONS.labels(tenant_id=tenant_id, category=category).inc()
            reasons.append(f"blocked_category:{category}")
    return SafetyResult(allowed=len(reasons) == 0, reasons=reasons)


def validate_chat_response_schema(obj: dict[str, Any], tenant_id: str) -> None:
    try:
        validate(instance=obj, schema=CHAT_RESPONSE_JSONSCHEMA)
    except ValidationError as exc:  # pragma: no cover (message differences)
        SCHEMA_FAILURES.labels(tenant_id=tenant_id).inc()
        raise ValueError(f"response_schema_invalid: {exc.message}") from exc
