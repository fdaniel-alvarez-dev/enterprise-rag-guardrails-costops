from __future__ import annotations

import os
import subprocess
import sys

import pytest
import requests
from jsonschema import validate

from app.schemas import CHAT_RESPONSE_JSONSCHEMA

pytestmark = pytest.mark.e2e


def _base_url() -> str:
    return os.environ.get("E2E_BASE_URL", "http://localhost:8000")


def test_e2e_ingest_chat_and_budget_degrade() -> None:
    # Seed policies/budgets and ingest sample docs into the running local stack.
    env = {**os.environ}
    env["PYTHONPATH"] = os.getcwd()
    py = sys.executable
    subprocess.check_call([py, "scripts/seed_policies.py"], env=env)
    subprocess.check_call([py, "scripts/seed_budgets.py"], env=env)
    subprocess.check_call([py, "scripts/ingest.py"], env=env)

    r = requests.post(
        f"{_base_url()}/chat",
        json={"tenant_id": "acme", "query": "What is our refund policy?"},
        timeout=15,
    )
    assert r.status_code == 200
    body = r.json()
    validate(instance=body, schema=CHAT_RESPONSE_JSONSCHEMA)
    assert isinstance(body.get("citations", []), list)
    assert body["policy_version"] >= 1

    # Force degrade by using a tiny tenant budget.
    r2 = requests.post(
        f"{_base_url()}/chat",
        json={"tenant_id": "tiny", "query": "What is our refund policy?", "request_budget_usd": 0.0001},
        timeout=15,
    )
    assert r2.status_code == 200
    body2 = r2.json()
    validate(instance=body2, schema=CHAT_RESPONSE_JSONSCHEMA)
    assert body2["degrade_mode"] in ("cache-only", "retrieval-only", "deny")
