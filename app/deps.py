from __future__ import annotations

import logging
from functools import lru_cache

import redis

from app.budget.engine import BudgetEngine
from app.budget.storage import BudgetPolicyStore, DynamoBudgetPolicyStore, SqliteBudgetPolicyStore
from app.cache.semantic_cache import SemanticCache
from app.config import Settings, get_settings
from app.providers.embeddings import (
    BedrockTitanEmbeddingProvider,
    EmbeddingProvider,
    MockEmbeddingProvider,
)
from app.providers.llm import BedrockClaudeProvider, LLMProvider, MockLLMProvider
from app.rag.service import RAGService
from app.retrieval.base import RetrievalBackend
from app.retrieval.faiss_backend import FaissFallbackBackend
from app.retrieval.opensearch_backend import OpenSearchBackend

log = logging.getLogger("app.deps")


@lru_cache
def settings() -> Settings:
    return get_settings()


@lru_cache
def redis_client() -> redis.Redis[bytes]:
    return redis.Redis.from_url(settings().redis_url, decode_responses=False)


@lru_cache
def semantic_cache() -> SemanticCache:
    return SemanticCache(redis_client(), ttl_seconds=settings().cache_ttl_seconds)


@lru_cache
def budget_policy_store() -> BudgetPolicyStore:
    s = settings()
    if s.usage_storage == "dynamodb" or s.policy_storage == "dynamodb":
        return DynamoBudgetPolicyStore(table_name=s.ddb_table_name, region=s.aws_region)
    return SqliteBudgetPolicyStore(path=s.sqlite_path)


@lru_cache
def budget_engine() -> BudgetEngine:
    s = settings()
    return BudgetEngine(
        budget_policy_store(),
        cost_per_1k_input_tokens_usd=s.cost_per_1k_input_tokens_usd,
        cost_per_1k_output_tokens_usd=s.cost_per_1k_output_tokens_usd,
    )


@lru_cache
def embedding_provider() -> EmbeddingProvider:
    s = settings()
    if s.model_provider == "bedrock" and s.use_bedrock:
        return BedrockTitanEmbeddingProvider(region=s.aws_region, model_id="amazon.titan-embed-text-v1")
    return MockEmbeddingProvider(dim=s.embed_dim)


@lru_cache
def llm_provider() -> LLMProvider:
    s = settings()
    if s.model_provider == "bedrock" and s.use_bedrock:
        return BedrockClaudeProvider(region=s.aws_region, model_id=s.model_id)
    return MockLLMProvider()


def _faiss_backend() -> RetrievalBackend:
    b = FaissFallbackBackend(path="data/faiss_index")
    b.ensure_ready()
    return b


@lru_cache
def retrieval_backend() -> RetrievalBackend:
    s = settings()
    if s.retrieval_backend == "faiss":
        return _faiss_backend()

    # Prefer OpenSearch in local mode but fall back automatically.
    backend = OpenSearchBackend(
        url=s.opensearch_url,
        index_name=s.opensearch_index,
        dim=s.embed_dim,
        aws_signed=s.opensearch_aws_signed,
        aws_region=s.aws_region,
    )
    try:
        backend.ensure_ready()
        return backend
    except Exception:
        log.exception("opensearch_unavailable_falling_back_to_faiss")
        return _faiss_backend()


@lru_cache
def rag_service() -> RAGService:
    s = settings()
    return RAGService(
        retrieval=retrieval_backend(),
        embedder=embedding_provider(),
        llm=llm_provider(),
        store=budget_policy_store(),
        budget_engine=budget_engine(),
        cache=semantic_cache(),
        policy_version_default=s.policy_version,
        model_id=s.model_id,
        max_prompt_chars=s.max_prompt_chars,
        top_k=s.top_k,
    )
