from __future__ import annotations

import json
import os
import tempfile

from app.budget.engine import BudgetEngine
from app.budget.storage import SqliteBudgetPolicyStore
from app.cache.inmemory_cache import InMemorySemanticCache
from app.providers.embeddings import MockEmbeddingProvider
from app.providers.llm import MockLLMProvider
from app.rag.service import RAGService
from app.retrieval.faiss_backend import FaissFallbackBackend
from app.retrieval.models import DocumentChunk
from app.schemas import PolicyUpsert


def _precision_at_k(expected: set[str], retrieved: list[str]) -> float:
    if not retrieved:
        return 0.0
    hits = sum(1 for r in retrieved if r in expected)
    return hits / len(retrieved)


def test_golden_set_precision_and_schema() -> None:
    with open("eval/golden_set.json", encoding="utf-8") as f:
        golden = json.load(f)

    with tempfile.TemporaryDirectory() as td:
        sqlite_path = os.path.join(td, "t.sqlite3")
        store = SqliteBudgetPolicyStore(path=sqlite_path)
        store.upsert_policy(PolicyUpsert(version=1))
        budget = BudgetEngine(store, cost_per_1k_input_tokens_usd=0.001, cost_per_1k_output_tokens_usd=0.002)
        cache = InMemorySemanticCache()
        embedder = MockEmbeddingProvider(dim=384)
        retrieval = FaissFallbackBackend(path=os.path.join(td, "faiss"))
        retrieval.ensure_ready()
        retrieval.ensure_index()

        # Index sample docs.
        chunks: list[DocumentChunk] = []
        for path in sorted(os.listdir("data/sample_docs")):
            full = os.path.join("data/sample_docs", path)
            with open(full, encoding="utf-8") as rf:
                text = rf.read()
            doc_id = os.path.splitext(path)[0]
            chunks.append(
                DocumentChunk(doc_id=doc_id, title=path, text=text, embedding=embedder.embed(text))
            )
        retrieval.upsert_chunks(chunks)

        svc = RAGService(
            retrieval=retrieval,
            embedder=embedder,
            llm=MockLLMProvider(),
            store=store,
            budget_engine=budget,
            cache=cache,
            policy_version_default=1,
            model_id="mock/enterprise-rag",
            max_prompt_chars=8000,
            top_k=5,
        )

        for case in golden["cases"]:
            resp = svc.chat(tenant_id=case["tenant_id"], query=case["query"], request_budget_usd=None)
            retrieved_ids = [c.doc_id for c in resp.citations]
            p_at_k = _precision_at_k(set(case["expected_doc_ids"]), retrieved_ids)
            assert p_at_k >= float(case["min_precision_at_k"])
            assert len(resp.citations) >= 1
            assert resp.safety.allowed is True
