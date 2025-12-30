from __future__ import annotations

from abc import ABC, abstractmethod

from app.retrieval.models import DocumentChunk, RetrievedChunk


class RetrievalBackend(ABC):
    @abstractmethod
    def backend_name(self) -> str: ...

    @abstractmethod
    def ensure_ready(self) -> None: ...

    @abstractmethod
    def ensure_index(self) -> None: ...

    @abstractmethod
    def upsert_chunks(self, chunks: list[DocumentChunk]) -> None: ...

    @abstractmethod
    def search(self, embedding: list[float], top_k: int) -> list[RetrievedChunk]: ...

