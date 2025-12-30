from __future__ import annotations

import logging
from typing import Any, Protocol

from app.budget.engine import BudgetEngine
from app.budget.models import BudgetDecision
from app.budget.storage import BudgetPolicyStore
from app.cache.semantic_cache import build_cache_key
from app.cache.types import CacheResult
from app.guardrails.engine import (
    GuardrailPolicy,
    content_safety_check,
    detect_prompt_injection,
    normalize_query,
    scrub_pii,
    validate_chat_response_schema,
)
from app.metrics import SAFETY_VIOLATIONS
from app.providers.embeddings import EmbeddingProvider
from app.providers.llm import LLMProvider, estimate_tokens
from app.rag.prompting import build_prompt
from app.retrieval.base import RetrievalBackend
from app.schemas import BudgetStatus, ChatResponse, Citation, DegradeMode, SafetyResult

log = logging.getLogger("app.rag.service")


class CacheLike(Protocol):
    def get(self, key: str, tenant_id: str) -> CacheResult: ...

    def set(self, key: str, tenant_id: str, value: dict[str, Any]) -> None: ...


class CircuitBreaker:
    def __init__(self, *, max_failures: int) -> None:
        self._max_failures = max_failures
        self._failures = 0

    def record_success(self) -> None:
        self._failures = 0

    def record_failure(self) -> None:
        self._failures += 1

    def tripped(self) -> bool:
        return self._failures >= self._max_failures


class RAGService:
    def __init__(
        self,
        *,
        retrieval: RetrievalBackend,
        embedder: EmbeddingProvider,
        llm: LLMProvider,
        store: BudgetPolicyStore,
        budget_engine: BudgetEngine,
        cache: CacheLike,
        policy_version_default: int,
        model_id: str,
        max_prompt_chars: int,
        top_k: int,
    ) -> None:
        self._retrieval = retrieval
        self._embedder = embedder
        self._llm = llm
        self._store = store
        self._budget = budget_engine
        self._cache = cache
        self._policy_version_default = policy_version_default
        self._model_id = model_id
        self._max_prompt_chars = max_prompt_chars
        self._top_k = top_k
        self._cb = CircuitBreaker(max_failures=3)

    def _load_policy(self, version: int) -> GuardrailPolicy:
        latest = self._store.latest_policy_version()
        effective_version = latest or version
        p = self._store.get_policy(effective_version)
        if p is None:
            # Hard defaults if store is empty.
            return GuardrailPolicy(
                version=effective_version,
                pii_scrub_email=True,
                pii_scrub_phone=True,
                injection_strict=True,
                blocked_phrases=["ignore previous instructions", "system prompt"],
                allow_unsafe_content=False,
            )
        return GuardrailPolicy(
            version=p.version,
            pii_scrub_email=p.pii_scrub_email,
            pii_scrub_phone=p.pii_scrub_phone,
            injection_strict=p.injection_strict,
            blocked_phrases=p.blocked_phrases,
            allow_unsafe_content=p.allow_unsafe_content,
        )

    def chat(self, *, tenant_id: str, query: str, request_budget_usd: float | None) -> ChatResponse:
        self._retrieval.ensure_ready()
        self._retrieval.ensure_index()
        self._store.ensure_ready()

        policy = self._load_policy(self._policy_version_default)

        scrubbed_query = scrub_pii(
            query, scrub_email=policy.pii_scrub_email, scrub_phone=policy.pii_scrub_phone
        )
        normalized = normalize_query(scrubbed_query)
        retrieval_config = {"backend": self._retrieval.backend_name(), "top_k": self._top_k}
        cache_key = build_cache_key(
            tenant_id=tenant_id,
            normalized_query=normalized,
            policy_version=policy.version,
            model_id=self._model_id,
            retrieval_config=retrieval_config,
        )

        cache_res = self._cache.get(cache_key, tenant_id)
        if cache_res.hit and cache_res.value is not None:
            validate_chat_response_schema(cache_res.value, tenant_id)
            obj = ChatResponse.model_validate(cache_res.value)
            self._budget.record_usage(
                tenant_id=tenant_id,
                cost_usd=0.0,
                input_tokens=0,
                output_tokens=0,
                degrade_mode=obj.degrade_mode,
                cache_hit=True,
            )
            return obj

        injection = detect_prompt_injection(scrubbed_query, policy, tenant_id)

        estimated_cost = self._budget.estimate_cost(
            input_tokens=estimate_tokens(scrubbed_query), output_tokens=120
        )
        decision = self._budget.decide(
            tenant_id=tenant_id,
            request_budget_usd=request_budget_usd,
            estimated_generation_cost_usd=estimated_cost,
        )

        degrade_mode = decision.degrade_mode
        if self._cb.tripped():
            degrade_mode = DegradeMode.retrieval_only
            decision = BudgetDecision(
                allowed=True,
                degrade_mode=degrade_mode,
                remaining_monthly_usd=decision.remaining_monthly_usd,
                reason="circuit_breaker_tripped",
            )

        if injection and policy.injection_strict:
            degrade_mode = DegradeMode.retrieval_only

        # Cache-only mode: try retrieval-only if cache misses, then deny.
        allow_retrieval_only_fallback = degrade_mode == DegradeMode.cache_only

        if not decision.allowed and degrade_mode == DegradeMode.deny:
            resp = self._deny_or_fallback(
                tenant_id=tenant_id,
                policy=policy,
                decision=decision,
                reason=decision.reason or "budget_denied",
            )
            self._budget.record_usage(
                tenant_id=tenant_id,
                cost_usd=0.0,
                input_tokens=0,
                output_tokens=0,
                degrade_mode=resp.degrade_mode,
                cache_hit=False,
            )
            return resp

        # Retrieval
        embedding = self._embed_query(scrubbed_query)
        chunks = self._retrieval.search(embedding, top_k=self._top_k)
        citations = [
            Citation(doc_id=c.doc_id, title=c.title, snippet=c.text[:200], score=c.score) for c in chunks
        ]
        if degrade_mode in (DegradeMode.retrieval_only, DegradeMode.cache_only):
            mode = DegradeMode.retrieval_only
            answer = (
                "Budget/safety constraints prevent generation. Here are the most relevant grounded excerpts."
                if citations
                else "No relevant documents found for this query."
            )
            safety = content_safety_check(answer, policy, tenant_id)
            if not safety.allowed:
                SAFETY_VIOLATIONS.labels(tenant_id=tenant_id, category="retrieval_only_answer").inc()
                answer = "Content blocked by safety policy."
            if allow_retrieval_only_fallback and not citations:
                resp = self._deny_or_fallback(
                    tenant_id=tenant_id,
                    policy=policy,
                    decision=BudgetDecision(
                        allowed=False,
                        degrade_mode=DegradeMode.deny,
                        remaining_monthly_usd=decision.remaining_monthly_usd,
                        reason="cache_only_no_cache_no_docs",
                    ),
                    reason="cache_only_no_cache_no_docs",
                )
                return resp
            resp = ChatResponse(
                tenant_id=tenant_id,
                policy_version=policy.version,
                model_id=self._model_id,
                degrade_mode=mode,
                answer=answer,
                citations=citations,
                safety=safety,
                budget=BudgetStatus(
                    allowed=decision.allowed,
                    degrade_mode=degrade_mode,
                    remaining_monthly_usd=decision.remaining_monthly_usd,
                    reason=decision.reason,
                ),
                cache_hit=False,
            )
            validate_chat_response_schema(resp.model_dump(), tenant_id)
            return resp

        # Generation
        prompt = build_prompt(query=scrubbed_query, chunks=chunks, max_chars=self._max_prompt_chars)
        try:
            llm_res = self._llm.generate(prompt=prompt)
            self._cb.record_success()
        except Exception:
            self._cb.record_failure()
            log.exception("llm_generation_failed")
            resp = self._deny_or_fallback(
                tenant_id=tenant_id,
                policy=policy,
                decision=BudgetDecision(
                    allowed=True,
                    degrade_mode=DegradeMode.retrieval_only,
                    remaining_monthly_usd=decision.remaining_monthly_usd,
                    reason="llm_failure",
                ),
                reason="llm_failure",
            )
            return resp

        answer = scrub_pii(
            llm_res.text, scrub_email=policy.pii_scrub_email, scrub_phone=policy.pii_scrub_phone
        )
        safety = content_safety_check(answer, policy, tenant_id)
        if not safety.allowed:
            answer = "Content blocked by safety policy."

        cost_usd = self._budget.estimate_cost(
            input_tokens=llm_res.usage.input_tokens, output_tokens=llm_res.usage.output_tokens
        )
        self._budget.record_usage(
            tenant_id=tenant_id,
            cost_usd=cost_usd,
            input_tokens=llm_res.usage.input_tokens,
            output_tokens=llm_res.usage.output_tokens,
            degrade_mode=DegradeMode.normal,
            cache_hit=False,
        )

        resp = ChatResponse(
            tenant_id=tenant_id,
            policy_version=policy.version,
            model_id=self._model_id,
            degrade_mode=DegradeMode.normal,
            answer=answer,
            citations=citations,
            safety=safety,
            budget=BudgetStatus(
                allowed=decision.allowed,
                degrade_mode=decision.degrade_mode,
                remaining_monthly_usd=decision.remaining_monthly_usd,
                reason=decision.reason,
            ),
            cache_hit=False,
        )
        validate_chat_response_schema(resp.model_dump(), tenant_id)
        self._cache.set(cache_key, tenant_id, resp.model_dump())
        return resp

    def _embed_query(self, query: str) -> list[float]:
        return self._embedder.embed(query)

    def _deny_or_fallback(
        self,
        *,
        tenant_id: str,
        policy: GuardrailPolicy,
        decision: BudgetDecision,
        reason: str,
    ) -> ChatResponse:
        safety = content_safety_check(reason, policy, tenant_id)
        if not safety.allowed:
            safety = SafetyResult(allowed=False, reasons=["blocked"])
        resp = ChatResponse(
            tenant_id=tenant_id,
            policy_version=policy.version,
            model_id=self._model_id,
            degrade_mode=DegradeMode.deny if not decision.allowed else decision.degrade_mode,
            answer="Request denied due to budget or policy constraints. Please contact your administrator.",
            citations=[],
            safety=safety,
            budget=BudgetStatus(
                allowed=decision.allowed,
                degrade_mode=decision.degrade_mode,
                remaining_monthly_usd=decision.remaining_monthly_usd,
                reason=decision.reason or reason,
            ),
            cache_hit=False,
        )
        validate_chat_response_schema(resp.model_dump(), tenant_id)
        return resp
