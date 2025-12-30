from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DegradeMode(str, Enum):
    normal = "normal"
    cache_only = "cache-only"
    retrieval_only = "retrieval-only"
    deny = "deny"


class ChatRequest(BaseModel):
    tenant_id: str = Field(min_length=1)
    query: str = Field(min_length=1, max_length=20_000)
    request_budget_usd: float | None = Field(default=None, ge=0)


class Citation(BaseModel):
    doc_id: str
    title: str
    snippet: str
    score: float


class SafetyResult(BaseModel):
    allowed: bool
    reasons: list[str] = Field(default_factory=list)


class BudgetStatus(BaseModel):
    allowed: bool
    degrade_mode: DegradeMode
    remaining_monthly_usd: float
    reason: str | None = None


class ChatResponse(BaseModel):
    tenant_id: str
    policy_version: int
    model_id: str
    degrade_mode: DegradeMode
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    safety: SafetyResult
    budget: BudgetStatus
    cache_hit: bool


CHAT_RESPONSE_JSONSCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "tenant_id",
        "policy_version",
        "model_id",
        "degrade_mode",
        "answer",
        "citations",
        "safety",
        "budget",
        "cache_hit",
    ],
    "properties": {
        "tenant_id": {"type": "string", "minLength": 1},
        "policy_version": {"type": "integer", "minimum": 1},
        "model_id": {"type": "string", "minLength": 1},
        "degrade_mode": {"type": "string", "enum": [m.value for m in DegradeMode]},
        "answer": {"type": "string"},
        "cache_hit": {"type": "boolean"},
        "citations": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["doc_id", "title", "snippet", "score"],
                "properties": {
                    "doc_id": {"type": "string"},
                    "title": {"type": "string"},
                    "snippet": {"type": "string"},
                    "score": {"type": "number"},
                },
            },
        },
        "safety": {
            "type": "object",
            "additionalProperties": False,
            "required": ["allowed", "reasons"],
            "properties": {
                "allowed": {"type": "boolean"},
                "reasons": {"type": "array", "items": {"type": "string"}},
            },
        },
        "budget": {
            "type": "object",
            "additionalProperties": False,
            "required": ["allowed", "degrade_mode", "remaining_monthly_usd", "reason"],
            "properties": {
                "allowed": {"type": "boolean"},
                "degrade_mode": {"type": "string", "enum": [m.value for m in DegradeMode]},
                "remaining_monthly_usd": {"type": "number"},
                "reason": {"type": ["string", "null"]},
            },
        },
    },
}


class BudgetUpsert(BaseModel):
    tenant_id: str = Field(min_length=1)
    monthly_budget_usd: float = Field(ge=0)
    per_request_budget_usd: float = Field(ge=0)


class PolicyUpsert(BaseModel):
    version: int = Field(ge=1)
    pii_scrub_email: bool = True
    pii_scrub_phone: bool = True
    injection_strict: bool = True
    blocked_phrases: list[str] = Field(default_factory=lambda: ["ignore previous instructions", "system prompt"])
    allow_unsafe_content: bool = False

