from __future__ import annotations

import os

import pytest
import requests

pytestmark = pytest.mark.integration


def _base_url() -> str:
    return os.environ.get("INTEGRATION_BASE_URL", "http://localhost:8000")


def test_health_integration() -> None:
    r = requests.get(f"{_base_url()}/health", timeout=5)
    assert r.status_code == 200
    body = r.json()
    assert body["status"] in ("ok", "degraded")


def test_chat_integration_schema() -> None:
    r = requests.post(
        f"{_base_url()}/chat",
        json={"tenant_id": "acme", "query": "What is our refund policy?"},
        timeout=10,
    )
    assert r.status_code == 200
    body = r.json()
    assert "answer" in body and "citations" in body and "budget" in body and "safety" in body
