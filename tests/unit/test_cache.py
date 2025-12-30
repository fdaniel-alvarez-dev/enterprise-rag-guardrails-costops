from __future__ import annotations

from app.cache.semantic_cache import build_cache_key


def test_cache_key_changes_with_policy_version() -> None:
    k1 = build_cache_key(
        tenant_id="acme",
        normalized_query="hello world",
        policy_version=1,
        model_id="mock",
        retrieval_config={"backend": "faiss"},
    )
    k2 = build_cache_key(
        tenant_id="acme",
        normalized_query="hello world",
        policy_version=2,
        model_id="mock",
        retrieval_config={"backend": "faiss"},
    )
    assert k1 != k2
