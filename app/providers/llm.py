from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass

import boto3


@dataclass(frozen=True)
class LLMUsage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class LLMResult:
    text: str
    usage: LLMUsage


class LLMProvider(ABC):
    @abstractmethod
    def generate(self, *, prompt: str) -> LLMResult: ...


def estimate_tokens(text: str) -> int:
    # Simple, stable estimator: ~4 chars per token.
    return max(1, len(text) // 4)


class MockLLMProvider(LLMProvider):
    def generate(self, *, prompt: str) -> LLMResult:
        input_tokens = estimate_tokens(prompt)
        # Produce a short deterministic response.
        answer = (
            "Based on the provided documents, here is a grounded answer. "
            "If you need more detail, ask a follow-up with specific constraints."
        )
        return LLMResult(text=answer, usage=LLMUsage(input_tokens=input_tokens, output_tokens=estimate_tokens(answer)))


class BedrockClaudeProvider(LLMProvider):
    """
    Optional: calls Bedrock Claude via bedrock-runtime.
    This is intentionally narrow; mock mode is the default for local and CI.
    """

    def __init__(self, region: str, model_id: str) -> None:
        self._client = boto3.client("bedrock-runtime", region_name=region)
        self._model_id = model_id

    def generate(self, *, prompt: str) -> LLMResult:
        body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 400,
            "temperature": 0.2,
            "messages": [{"role": "user", "content": prompt}],
        }
        resp = self._client.invoke_model(modelId=self._model_id, body=json.dumps(body).encode("utf-8"))
        data = json.loads(resp["body"].read())
        content = data.get("content", [])
        text = ""
        if isinstance(content, list) and content and isinstance(content[0], dict):
            text = str(content[0].get("text", ""))
        usage = data.get("usage", {})
        return LLMResult(
            text=text,
            usage=LLMUsage(
                input_tokens=int(usage.get("input_tokens", estimate_tokens(prompt))),
                output_tokens=int(usage.get("output_tokens", estimate_tokens(text))),
            ),
        )

