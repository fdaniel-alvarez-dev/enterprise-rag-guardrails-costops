from __future__ import annotations

import glob
import os
from dataclasses import dataclass

from app.deps import embedding_provider, retrieval_backend, settings
from app.retrieval.models import DocumentChunk


@dataclass(frozen=True)
class RawDoc:
    doc_id: str
    title: str
    text: str


def _read_docs() -> list[RawDoc]:
    docs: list[RawDoc] = []
    for path in sorted(glob.glob("data/sample_docs/*.md")):
        with open(path, encoding="utf-8") as f:
            text = f.read().strip()
        title = os.path.basename(path)
        doc_id = os.path.splitext(title)[0]
        docs.append(RawDoc(doc_id=doc_id, title=title, text=text))
    return docs


def _chunk(text: str, *, size: int = 600, overlap: int = 80) -> list[str]:
    chunks: list[str] = []
    i = 0
    text = " ".join(text.split())
    while i < len(text):
        chunk = text[i : i + size]
        chunks.append(chunk)
        i += max(1, size - overlap)
    return chunks


def main() -> None:
    s = settings()
    backend = retrieval_backend()
    backend.ensure_ready()
    backend.ensure_index()

    embedder = embedding_provider()
    docs = _read_docs()
    chunks: list[DocumentChunk] = []
    for d in docs:
        for part in _chunk(d.text):
            chunks.append(
                DocumentChunk(
                    doc_id=d.doc_id,
                    title=d.title,
                    text=part,
                    embedding=embedder.embed(part),
                )
            )
    backend.upsert_chunks(chunks)
    print(f"ingested={len(chunks)} backend={backend.backend_name()} index={getattr(s, 'opensearch_index', '')}")


if __name__ == "__main__":
    main()

