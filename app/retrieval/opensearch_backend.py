from __future__ import annotations

import time
import urllib.parse
from typing import Any

import boto3
import opensearchpy
from opensearchpy import OpenSearch, RequestsHttpConnection

from app.retrieval.base import RetrievalBackend
from app.retrieval.models import DocumentChunk, RetrievedChunk

_AWSV4SignerAuth: Any | None = getattr(opensearchpy, "AWSV4SignerAuth", None)


class OpenSearchBackend(RetrievalBackend):
    def __init__(
        self,
        *,
        url: str,
        index_name: str,
        dim: int,
        aws_signed: bool = False,
        aws_region: str | None = None,
    ) -> None:
        self._url = url
        self._index = index_name
        self._dim = dim

        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname or url
        port = parsed.port or (443 if parsed.scheme == "https" else 9200)
        use_ssl = parsed.scheme == "https"

        if aws_signed:
            if _AWSV4SignerAuth is None:
                raise RuntimeError("opensearchpy_missing_AWSV4SignerAuth")
            if aws_region is None:
                raise ValueError("aws_region_required_for_signed_opensearch")
            creds = boto3.Session().get_credentials()
            if creds is None:
                raise RuntimeError("aws_credentials_missing_for_signed_opensearch")
            auth = _AWSV4SignerAuth(creds, aws_region, "aoss")
            self._client = OpenSearch(
                hosts=[{"host": host, "port": port}],
                http_auth=auth,
                use_ssl=use_ssl,
                verify_certs=True,
                connection_class=RequestsHttpConnection,
            )
        else:
            self._client = OpenSearch(hosts=[{"host": host, "port": port}], use_ssl=use_ssl, verify_certs=False)

    def backend_name(self) -> str:
        return "opensearch"

    def ensure_ready(self) -> None:
        deadline = time.time() + 60
        last_exc: Exception | None = None
        while time.time() < deadline:
            try:
                self._client.info()
                return
            except Exception as exc:  # pragma: no cover
                last_exc = exc
                time.sleep(1)
        raise RuntimeError(f"opensearch_not_ready: {last_exc}") from last_exc

    def ensure_index(self) -> None:
        if self._client.indices.exists(self._index):
            return
        body: dict[str, Any] = {
            "settings": {"index": {"knn": True}},
            "mappings": {
                "properties": {
                    "doc_id": {"type": "keyword"},
                    "title": {"type": "text"},
                    "text": {"type": "text"},
                    "embedding": {"type": "knn_vector", "dimension": self._dim},
                }
            },
        }
        self._client.indices.create(index=self._index, body=body)

    def upsert_chunks(self, chunks: list[DocumentChunk]) -> None:
        self.ensure_index()
        for i, chunk in enumerate(chunks):
            doc = {
                "doc_id": chunk.doc_id,
                "title": chunk.title,
                "text": chunk.text,
                "embedding": chunk.embedding,
            }
            self._client.index(index=self._index, id=f"{chunk.doc_id}#{i}", body=doc, refresh=True)

    def search(self, embedding: list[float], top_k: int) -> list[RetrievedChunk]:
        query: dict[str, Any] = {"size": top_k, "query": {"knn": {"embedding": {"vector": embedding, "k": top_k}}}}
        resp = self._client.search(index=self._index, body=query)
        hits = resp.get("hits", {}).get("hits", [])
        out: list[RetrievedChunk] = []
        for h in hits:
            src = h.get("_source", {})
            out.append(
                RetrievedChunk(
                    doc_id=str(src.get("doc_id", "")),
                    title=str(src.get("title", "")),
                    text=str(src.get("text", "")),
                    score=float(h.get("_score", 0.0)),
                )
            )
        return out
