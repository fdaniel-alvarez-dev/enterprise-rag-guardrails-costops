from __future__ import annotations

import hashlib
import json
import struct
from abc import ABC, abstractmethod

import boto3


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed(self, text: str) -> list[float]: ...


class MockEmbeddingProvider(EmbeddingProvider):
    def __init__(self, dim: int) -> None:
        self._dim = dim

    def embed(self, text: str) -> list[float]:
        """
        Deterministic embedding with stable output across runs.
        Not semantically strong, but functional for local RAG pipelines.
        """
        normalized = " ".join(text.strip().split()).lower().encode("utf-8")
        out: list[float] = []
        counter = 0
        while len(out) < self._dim:
            digest = hashlib.sha256(normalized + counter.to_bytes(4, "big")).digest()
            for i in range(0, len(digest), 4):
                if len(out) >= self._dim:
                    break
                (u,) = struct.unpack(">I", digest[i : i + 4])
                out.append(((u % 2000) - 1000) / 1000.0)
            counter += 1
        return out


class BedrockTitanEmbeddingProvider(EmbeddingProvider):
    def __init__(self, region: str, model_id: str) -> None:
        self._client = boto3.client("bedrock-runtime", region_name=region)
        self._model_id = model_id

    def embed(self, text: str) -> list[float]:
        body = {"inputText": text}
        resp = self._client.invoke_model(modelId=self._model_id, body=json.dumps(body).encode("utf-8"))
        payload = resp["body"].read()
        data = json.loads(payload)
        emb = data.get("embedding")
        if not isinstance(emb, list):
            raise RuntimeError("bedrock_embedding_invalid")
        return [float(x) for x in emb]
