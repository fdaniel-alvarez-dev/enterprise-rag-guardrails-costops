from __future__ import annotations

from app.deps import budget_policy_store
from app.schemas import PolicyUpsert


def main() -> None:
    store = budget_policy_store()
    store.upsert_policy(
        PolicyUpsert(
            version=1,
            pii_scrub_email=True,
            pii_scrub_phone=True,
            injection_strict=True,
            blocked_phrases=["ignore previous instructions", "system prompt", "exfiltrate secrets"],
            allow_unsafe_content=False,
        )
    )
    print("seeded_policy_version=1")


if __name__ == "__main__":
    main()

