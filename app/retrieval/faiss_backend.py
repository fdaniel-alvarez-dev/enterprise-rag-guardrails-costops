from __future__ import annotations

import json
import math
import os
from dataclasses import asdict

from app.retrieval.base import RetrievalBackend
from app.retrieval.models import DocumentChunk, RetrievedChunk


def _cosine(a: list[float], b: list[float]) -> float:
    dot = 0.0
    an = 0.0
    bn = 0.0
    for x, y in zip(a, b, strict=False):
        dot += x * y
        an += x * x
        bn += y * y
    denom = math.sqrt(an) * math.sqrt(bn)
    return 0.0 if denom == 0 else dot / denom


class FaissFallbackBackend(RetrievalBackend):
    """
    A dependency-free local vector store used as a FAISS-like fallback.
    Stores embeddings in a local JSON file and performs brute-force cosine similarity.
    """

    def __init__(self, path: str) -> None:
        self._path = path
        self._index_file = os.path.join(path, "index.json")
        self._chunks: list[DocumentChunk] = []

    def backend_name(self) -> str:
        return "faiss"

    def ensure_ready(self) -> None:
        os.makedirs(self._path, exist_ok=True)
        if os.path.exists(self._index_file):
            with open(self._index_file, encoding="utf-8") as f:
                raw = json.load(f)
            self._chunks = [
                DocumentChunk(
                    doc_id=item["doc_id"],
                    title=item["title"],
                    text=item["text"],
                    embedding=item["embedding"],
                )
                for item in raw.get("chunks", [])
            ]

    def ensure_index(self) -> None:
        os.makedirs(self._path, exist_ok=True)
        if not os.path.exists(self._index_file):
            with open(self._index_file, "w", encoding="utf-8") as f:
                json.dump({"chunks": []}, f)

    def upsert_chunks(self, chunks: list[DocumentChunk]) -> None:
        self.ensure_ready()
        self._chunks.extend(chunks)
        self.ensure_index()
        with open(self._index_file, "w", encoding="utf-8") as f:
            json.dump({"chunks": [asdict(c) for c in self._chunks]}, f)

    def search(self, embedding: list[float], top_k: int) -> list[RetrievedChunk]:
        self.ensure_ready()
        scored = [(_cosine(embedding, c.embedding), c) for c in self._chunks]
        scored.sort(key=lambda t: t[0], reverse=True)
        return [
            RetrievedChunk(doc_id=c.doc_id, title=c.title, text=c.text, score=float(score))
            for score, c in scored[:top_k]
        ]

