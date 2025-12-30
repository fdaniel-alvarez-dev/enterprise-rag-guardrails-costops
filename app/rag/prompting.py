from __future__ import annotations

from app.retrieval.models import RetrievedChunk


def build_prompt(*, query: str, chunks: list[RetrievedChunk], max_chars: int) -> str:
    parts: list[str] = []
    parts.append("You are an enterprise assistant. Answer using ONLY the provided context.")
    parts.append("If context is insufficient, say you don't know and ask for clarification.")
    parts.append("")
    parts.append("CONTEXT:")
    for i, c in enumerate(chunks, start=1):
        snippet = c.text.strip().replace("\n", " ")
        parts.append(f"[{i}] {c.title} (doc_id={c.doc_id}) :: {snippet}")
    parts.append("")
    parts.append(f"QUESTION: {query.strip()}")
    parts.append("")
    parts.append("Return a concise answer.")
    prompt = "\n".join(parts)
    return prompt[:max_chars]

