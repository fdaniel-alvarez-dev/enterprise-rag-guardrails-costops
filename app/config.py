from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = Field(default="local", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    host: str = Field(default="0.0.0.0", alias="HOST")
    port: int = Field(default=8000, alias="PORT")

    tenant_default: str = Field(default="acme", alias="TENANT_DEFAULT")
    admin_api_key: str = Field(default="local-admin", alias="ADMIN_API_KEY")

    policy_version: int = Field(default=1, alias="POLICY_VERSION")
    policy_storage: str = Field(default="sqlite", alias="POLICY_STORAGE")  # sqlite|dynamodb

    usage_storage: str = Field(default="sqlite", alias="USAGE_STORAGE")  # sqlite|dynamodb
    sqlite_path: str = Field(default="data/local.sqlite3", alias="SQLITE_PATH")

    retrieval_backend: str = Field(default="opensearch", alias="RETRIEVAL_BACKEND")  # opensearch|faiss
    opensearch_url: str = Field(default="http://opensearch:9200", alias="OPENSEARCH_URL")
    opensearch_index: str = Field(default="docs", alias="OPENSEARCH_INDEX")
    opensearch_aws_signed: bool = Field(default=False, alias="OPENSEARCH_AWS_SIGNED")
    embed_dim: int = Field(default=384, alias="EMBED_DIM")
    top_k: int = Field(default=5, alias="TOP_K")

    redis_url: str = Field(default="redis://redis:6379/0", alias="REDIS_URL")
    cache_ttl_seconds: int = Field(default=3600, alias="CACHE_TTL_SECONDS")

    model_provider: str = Field(default="mock", alias="MODEL_PROVIDER")  # mock|bedrock
    model_id: str = Field(default="mock/enterprise-rag", alias="MODEL_ID")
    use_bedrock: bool = Field(default=False, alias="USE_BEDROCK")
    aws_region: str = Field(default="us-east-1", alias="AWS_REGION")

    pii_scrub_email: bool = Field(default=True, alias="PII_SCRUB_EMAIL")
    pii_scrub_phone: bool = Field(default=True, alias="PII_SCRUB_PHONE")
    injection_strict: bool = Field(default=True, alias="INJECTION_STRICT")
    max_prompt_chars: int = Field(default=12000, alias="MAX_PROMPT_CHARS")

    cost_per_1k_input_tokens_usd: float = Field(default=0.001, alias="COST_PER_1K_INPUT_TOKENS_USD")
    cost_per_1k_output_tokens_usd: float = Field(default=0.002, alias="COST_PER_1K_OUTPUT_TOKENS_USD")

    # AWS mode
    ddb_table_name: str = Field(default="rag_guardrails_costops", alias="DDB_TABLE_NAME")


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
