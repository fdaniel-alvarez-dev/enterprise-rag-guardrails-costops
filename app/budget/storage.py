from __future__ import annotations

import datetime as dt
import sqlite3
from abc import ABC, abstractmethod

import boto3
from boto3.dynamodb.conditions import Key

from app.budget.models import TenantBudget, UsageRecord
from app.schemas import PolicyUpsert


def utc_month_key(now: dt.datetime | None = None) -> str:
    t = now or dt.datetime.now(dt.UTC)
    return f"{t.year:04d}-{t.month:02d}"


class BudgetPolicyStore(ABC):
    @abstractmethod
    def ensure_ready(self) -> None: ...

    @abstractmethod
    def upsert_budget(self, budget: TenantBudget) -> None: ...

    @abstractmethod
    def get_budget(self, tenant_id: str) -> TenantBudget | None: ...

    @abstractmethod
    def add_usage(self, usage: UsageRecord) -> None: ...

    @abstractmethod
    def month_spend(self, tenant_id: str, month: str) -> float: ...

    @abstractmethod
    def upsert_policy(self, policy: PolicyUpsert) -> None: ...

    @abstractmethod
    def get_policy(self, version: int) -> PolicyUpsert | None: ...

    @abstractmethod
    def latest_policy_version(self) -> int | None: ...


class SqliteBudgetPolicyStore(BudgetPolicyStore):
    def __init__(self, path: str) -> None:
        self._path = path

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path)
        conn.row_factory = sqlite3.Row
        return conn

    def ensure_ready(self) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS budgets (
                  tenant_id TEXT PRIMARY KEY,
                  monthly_budget_usd REAL NOT NULL,
                  per_request_budget_usd REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS usage (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  tenant_id TEXT NOT NULL,
                  month TEXT NOT NULL,
                  cost_usd REAL NOT NULL,
                  input_tokens INTEGER NOT NULL,
                  output_tokens INTEGER NOT NULL,
                  degrade_mode TEXT NOT NULL,
                  cache_hit INTEGER NOT NULL,
                  created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS policies (
                  version INTEGER PRIMARY KEY,
                  pii_scrub_email INTEGER NOT NULL,
                  pii_scrub_phone INTEGER NOT NULL,
                  injection_strict INTEGER NOT NULL,
                  blocked_phrases TEXT NOT NULL,
                  allow_unsafe_content INTEGER NOT NULL
                )
                """
            )

    def upsert_budget(self, budget: TenantBudget) -> None:
        self.ensure_ready()
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO budgets (tenant_id, monthly_budget_usd, per_request_budget_usd)
                VALUES (?, ?, ?)
                ON CONFLICT(tenant_id) DO UPDATE SET
                  monthly_budget_usd=excluded.monthly_budget_usd,
                  per_request_budget_usd=excluded.per_request_budget_usd
                """,
                (budget.tenant_id, budget.monthly_budget_usd, budget.per_request_budget_usd),
            )

    def get_budget(self, tenant_id: str) -> TenantBudget | None:
        self.ensure_ready()
        with self._conn() as conn:
            row = conn.execute(
                "SELECT tenant_id, monthly_budget_usd, per_request_budget_usd FROM budgets WHERE tenant_id=?",
                (tenant_id,),
            ).fetchone()
        if row is None:
            return None
        return TenantBudget(
            tenant_id=str(row["tenant_id"]),
            monthly_budget_usd=float(row["monthly_budget_usd"]),
            per_request_budget_usd=float(row["per_request_budget_usd"]),
        )

    def add_usage(self, usage: UsageRecord) -> None:
        self.ensure_ready()
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO usage (tenant_id, month, cost_usd, input_tokens, output_tokens, degrade_mode, cache_hit, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    usage.tenant_id,
                    usage.month,
                    float(usage.cost_usd),
                    int(usage.input_tokens),
                    int(usage.output_tokens),
                    usage.degrade_mode.value,
                    1 if usage.cache_hit else 0,
                    dt.datetime.now(dt.UTC).isoformat(),
                ),
            )

    def month_spend(self, tenant_id: str, month: str) -> float:
        self.ensure_ready()
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COALESCE(SUM(cost_usd),0) AS s FROM usage WHERE tenant_id=? AND month=?",
                (tenant_id, month),
            ).fetchone()
        return float(row["s"] if row is not None else 0.0)

    def upsert_policy(self, policy: PolicyUpsert) -> None:
        self.ensure_ready()
        blocked = "\n".join(policy.blocked_phrases)
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO policies (version, pii_scrub_email, pii_scrub_phone, injection_strict, blocked_phrases, allow_unsafe_content)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(version) DO UPDATE SET
                  pii_scrub_email=excluded.pii_scrub_email,
                  pii_scrub_phone=excluded.pii_scrub_phone,
                  injection_strict=excluded.injection_strict,
                  blocked_phrases=excluded.blocked_phrases,
                  allow_unsafe_content=excluded.allow_unsafe_content
                """,
                (
                    policy.version,
                    1 if policy.pii_scrub_email else 0,
                    1 if policy.pii_scrub_phone else 0,
                    1 if policy.injection_strict else 0,
                    blocked,
                    1 if policy.allow_unsafe_content else 0,
                ),
            )

    def get_policy(self, version: int) -> PolicyUpsert | None:
        self.ensure_ready()
        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT version, pii_scrub_email, pii_scrub_phone, injection_strict, blocked_phrases, allow_unsafe_content
                FROM policies WHERE version=?
                """,
                (version,),
            ).fetchone()
        if row is None:
            return None
        return PolicyUpsert(
            version=int(row["version"]),
            pii_scrub_email=bool(row["pii_scrub_email"]),
            pii_scrub_phone=bool(row["pii_scrub_phone"]),
            injection_strict=bool(row["injection_strict"]),
            blocked_phrases=str(row["blocked_phrases"]).splitlines() if row["blocked_phrases"] else [],
            allow_unsafe_content=bool(row["allow_unsafe_content"]),
        )

    def latest_policy_version(self) -> int | None:
        self.ensure_ready()
        with self._conn() as conn:
            row = conn.execute("SELECT MAX(version) AS v FROM policies").fetchone()
        if row is None or row["v"] is None:
            return None
        return int(row["v"])


class DynamoBudgetPolicyStore(BudgetPolicyStore):
    def __init__(self, *, table_name: str, region: str) -> None:
        self._table_name = table_name
        self._ddb = boto3.resource("dynamodb", region_name=region)
        self._table = self._ddb.Table(table_name)

    def ensure_ready(self) -> None:
        self._table.load()

    def upsert_budget(self, budget: TenantBudget) -> None:
        self.ensure_ready()
        self._table.put_item(
            Item={
                "pk": f"TENANT#{budget.tenant_id}",
                "sk": "BUDGET",
                "monthly_budget_usd": float(budget.monthly_budget_usd),
                "per_request_budget_usd": float(budget.per_request_budget_usd),
            }
        )

    def get_budget(self, tenant_id: str) -> TenantBudget | None:
        self.ensure_ready()
        resp = self._table.get_item(Key={"pk": f"TENANT#{tenant_id}", "sk": "BUDGET"})
        item = resp.get("Item")
        if not item:
            return None
        return TenantBudget(
            tenant_id=tenant_id,
            monthly_budget_usd=float(item["monthly_budget_usd"]),
            per_request_budget_usd=float(item["per_request_budget_usd"]),
        )

    def add_usage(self, usage: UsageRecord) -> None:
        self.ensure_ready()
        now = dt.datetime.now(dt.UTC).isoformat()
        self._table.put_item(
            Item={
                "pk": f"TENANT#{usage.tenant_id}",
                "sk": f"USAGE#{usage.month}#{now}",
                "month": usage.month,
                "cost_usd": float(usage.cost_usd),
                "input_tokens": int(usage.input_tokens),
                "output_tokens": int(usage.output_tokens),
                "degrade_mode": usage.degrade_mode.value,
                "cache_hit": bool(usage.cache_hit),
            }
        )

    def month_spend(self, tenant_id: str, month: str) -> float:
        self.ensure_ready()
        total = 0.0
        last_key: dict[str, object] | None = None
        while True:
            kwargs: dict[str, object] = {
                "KeyConditionExpression": Key("pk").eq(f"TENANT#{tenant_id}") & Key("sk").begins_with(f"USAGE#{month}#"),
                "ProjectionExpression": "cost_usd",
            }
            if last_key is not None:
                kwargs["ExclusiveStartKey"] = last_key
            resp = self._table.query(**kwargs)
            for item in resp.get("Items", []):
                total += float(item.get("cost_usd", 0.0))
            last_key = resp.get("LastEvaluatedKey")
            if not last_key:
                break
        return float(total)

    def upsert_policy(self, policy: PolicyUpsert) -> None:
        self.ensure_ready()
        self._table.put_item(
            Item={
                "pk": "POLICY",
                "sk": f"V#{policy.version}",
                "pii_scrub_email": bool(policy.pii_scrub_email),
                "pii_scrub_phone": bool(policy.pii_scrub_phone),
                "injection_strict": bool(policy.injection_strict),
                "blocked_phrases": list(policy.blocked_phrases),
                "allow_unsafe_content": bool(policy.allow_unsafe_content),
            }
        )

    def get_policy(self, version: int) -> PolicyUpsert | None:
        self.ensure_ready()
        resp = self._table.get_item(Key={"pk": "POLICY", "sk": f"V#{version}"})
        item = resp.get("Item")
        if not item:
            return None
        return PolicyUpsert(
            version=int(version),
            pii_scrub_email=bool(item.get("pii_scrub_email", True)),
            pii_scrub_phone=bool(item.get("pii_scrub_phone", True)),
            injection_strict=bool(item.get("injection_strict", True)),
            blocked_phrases=list(item.get("blocked_phrases", [])),
            allow_unsafe_content=bool(item.get("allow_unsafe_content", False)),
        )

    def latest_policy_version(self) -> int | None:
        self.ensure_ready()
        resp = self._table.query(
            KeyConditionExpression=Key("pk").eq("POLICY") & Key("sk").begins_with("V#"),
            ProjectionExpression="sk",
        )
        versions: list[int] = []
        for item in resp.get("Items", []):
            sk = str(item.get("sk", ""))
            if sk.startswith("V#"):
                try:
                    versions.append(int(sk.split("#", 1)[1]))
                except Exception:
                    continue
        return max(versions) if versions else None
