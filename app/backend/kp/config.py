"""Runtime settings (env / .env) for the Knowledge Platform API."""

from functools import lru_cache
from urllib.parse import urlsplit

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Asymmetric only: an HMAC entry would let the public JWKS key act as a shared secret.
_ALLOWED_OIDC_ALGORITHMS = frozenset({"RS256", "RS384", "RS512", "PS256", "ES256", "ES384", "EdDSA"})


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    # Demo Bearer role tokens (not production IdP). Set false to deny protected ops without real auth.
    demo_auth_enabled: bool = True
    # OIDC: setting the issuer turns on JWT validation and requires DEMO_AUTH_ENABLED=false.
    oidc_issuer: str = ""
    oidc_audience: str = "kp-api"
    oidc_algorithms: str = "RS256"
    # Where to fetch keys from when the issuer's public URL is not reachable inside the cluster.
    oidc_jwks_url: str = ""
    jwt_secret: str = "dev-retailpartnerx-change-me"
    index_version: str = "v1"
    policy_version: str = "v1"
    prompt_version: str = "v1"

    # Ollama/vLLM URL/model: Helm `llm.baseUrl` / `llm.model` → env, or .env (see .env.example).
    llm_provider: str = "MOCK"  # MOCK | OLLAMA | VLLM (ignored when llm_gateway=litellm)
    openai_base_url: str = ""
    openai_api_key: str = "not-needed"
    llm_model: str = "mock-graph-rag"
    # direct (default, ADR-001) | litellm (ADR-012 gateway proxy)
    llm_gateway: str = "direct"
    litellm_base_url: str = "http://127.0.0.1:4000/v1"
    litellm_model_alias: str = "chat-default"
    litellm_api_key: str = "sk-kp-local-gateway"
    # Cost / metering attribution (FinOps tags on audit + Prometheus).
    llm_team_id: str = "platform"
    # Comma-separated host:port allowlist for runtime LLM URL changes (empty = settings URL only).
    llm_allowed_base_urls: str = (
        "http://127.0.0.1:11434/v1,"
        "http://localhost:11434/v1,"
        "http://host.docker.internal:11434/v1,"
        "http://127.0.0.1:8000/v1,"
        "http://localhost:8000/v1,"
        "http://vllm:8000/v1,"
        "http://host.docker.internal:8000/v1,"
        "http://127.0.0.1:4000/v1,"
        "http://localhost:4000/v1,"
        "http://litellm:4000/v1,"
        "http://host.docker.internal:4000/v1"
    )
    # When false (submission profile), PUT /v1/llm/config cannot set an arbitrary base_url.
    llm_allow_runtime_url_override: bool = False

    # Feature flags (Phase 3). Empty FLAGD_URL → in-memory provider from flags file.
    flagd_url: str = ""
    feature_flags_file: str = ""
    feature_flags_enabled: bool = True

    # Off by default until cache hits re-authorize sources (SEC-01).
    enable_semantic_cache: bool = False
    # Calibrate per embedding model with evals/calibrate_cache.py.
    semantic_cache_threshold: float = 0.92
    enable_vlm: bool = False
    enable_vision_ocr: bool = True
    # MOCK (pipeline contract, no reading) | RAPIDOCR (local, needs the `ocr` extra).
    ocr_provider: str = "MOCK"

    # memory = in-process store + cache; live = Neo4j/Qdrant/Redis/MinIO on request path
    store_backend: str = "memory"
    # When true with STORE_BACKEND=live, refuse silent memory fallback on retrieve.
    store_strict_live: bool = True
    # GraphRAG resolve step (graph-on). Set false for vector-only A/B.
    enable_graph_resolve: bool = True
    # Optional bounded retrieve→evaluate→refine loop (max iterations).
    retrieval_refine_max: int = 1

    # memory | postgres. Empty: postgres when STORE_BACKEND=live, otherwise memory.
    session_backend: str = ""
    session_pool_size: int = 5
    # Under Vault dynamic credentials: a mounted file read on each new connection, and a
    # connection lifetime shorter than the lease.
    postgres_dsn_file: str = ""
    session_pool_max_lifetime: float = 1800.0

    # inline (in-process, dev and CI) | celery (live stack, needs a worker).
    job_backend: str = "inline"

    # Helm injects these. Postgres holds dialog checkpoints.
    postgres_dsn: str = "postgresql+asyncpg://kp:kp@localhost:5432/knowledge"
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "retailpartnerx"
    qdrant_url: str = "http://localhost:6333"
    redis_url: str = "redis://localhost:6379/0"
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_bucket: str = "knowledge-platform"
    minio_secure: bool = False

    otel_exporter_otlp_endpoint: str = "http://localhost:4318"
    otel_service_name: str = "kp-api"
    prometheus_enabled: bool = True

    embedding_provider: str = "MOCK"
    embedding_model: str = "intfloat/multilingual-e5-small"
    embedding_dim: int = 384
    embedding_local_path: str = ""  # air-gap: local weights dir; empty = HF id / hub cache

    datasets_dir: str = "../datasets"

    # Agent registry: empty = <backend>/agents. Declarative manifests (Phase 1).
    agent_manifests_dir: str = ""
    default_agent_id: str = "graphrag-chat"

    # Durable agent runs (ADR-015). memory avoids a Postgres requirement for unit tests.
    agent_runs_backend: str = "memory"
    agent_run_lease_seconds: float = 30.0
    agent_run_max_attempts: int = 3
    agent_run_approval_ttl_seconds: float = 900.0
    agent_run_deadline_seconds: float = 3600.0
    agent_run_sse_heartbeat_seconds: float = 15.0
    agent_run_poll_seconds: float = 0.5
    agent_run_gateway_probe: bool = False

    # Phase 8 remote routes. Both default off so local execution is unchanged.
    mcp_knowledge_enabled: bool = False
    mcp_knowledge_url: str = ""
    a2a_delegation_enabled: bool = False
    a2a_retail_url: str = ""
    # Demo HMAC key for interop tokens. Empty unless a remote route is enabled.
    interop_signing_key: str = ""
    interop_token_ttl_seconds: int = 60
    mcp_tool_timeout_seconds: float = 5.0
    a2a_task_timeout_seconds: float = 8.0
    interop_allowed_hosts: str = "127.0.0.1,localhost,mcp-knowledge,langgraph-retail,adk-reviewer"
    # Test and measurement hook. Zero in normal runs. Does not change authorization.
    interop_inject_latency_ms: int = 0

    # Phase 9. Off: ingest and vision keep write-through. On: head + outbox, then the consumer.
    streaming_knowledge: bool = False
    streaming_backend: str = "memory"
    kafka_bootstrap_servers: str = ""
    streaming_batch_size: int = 32
    streaming_max_batches: int = 8
    streaming_time_budget_seconds: float = 2.0
    streaming_max_concurrency: int = 1
    supplier_review_max_concurrency: int = 2
    supplier_review_token_budget: int = 256
    enterprise_report_token_budget: int = 200

    @property
    def oidc_algorithm_list(self) -> list[str]:
        return [a.strip() for a in self.oidc_algorithms.split(",") if a.strip()]

    @field_validator("streaming_backend")
    @classmethod
    def _streaming_backend(cls, value: str) -> str:
        if value not in {"memory", "postgres"}:
            raise ValueError("STREAMING_BACKEND must be memory or postgres")
        return value

    @field_validator("agent_runs_backend")
    @classmethod
    def _runs_backend(cls, value: str) -> str:
        if value not in {"memory", "postgres"}:
            raise ValueError("AGENT_RUNS_BACKEND must be memory or postgres")
        return value

    @model_validator(mode="after")
    def _auth_modes_cannot_mix(self) -> "Settings":
        if not self.oidc_issuer:
            return self
        if self.demo_auth_enabled:
            raise ValueError("OIDC_ISSUER requires DEMO_AUTH_ENABLED=false: the two auth modes cannot be mixed")
        if not self.oidc_audience:
            raise ValueError("OIDC_ISSUER requires OIDC_AUDIENCE")
        algorithms = self.oidc_algorithm_list
        if not algorithms or not set(algorithms) <= _ALLOWED_OIDC_ALGORITHMS:
            raise ValueError(f"OIDC_ALGORITHMS must be a subset of {sorted(_ALLOWED_OIDC_ALGORITHMS)}")
        return self

    @model_validator(mode="after")
    def _interop_remote_is_closed(self) -> "Settings":
        if self.interop_inject_latency_ms < 0 or self.interop_inject_latency_ms > 30_000:
            raise ValueError("INTEROP_INJECT_LATENCY_MS must be between 0 and 30000")
        if self.interop_token_ttl_seconds < 5 or self.interop_token_ttl_seconds > 300:
            raise ValueError("INTEROP_TOKEN_TTL_SECONDS must be between 5 and 300")
        if self.mcp_knowledge_enabled:
            _require_interop_target(self, self.mcp_knowledge_url, "MCP_KNOWLEDGE_URL")
        if self.a2a_delegation_enabled:
            _require_interop_target(self, self.a2a_retail_url, "A2A_RETAIL_URL")
        if self.streaming_batch_size < 1 or self.streaming_max_batches < 1 or self.streaming_max_concurrency < 1:
            raise ValueError("streaming bounds must be at least 1")
        if self.supplier_review_max_concurrency < 1 or self.supplier_review_token_budget < 1:
            raise ValueError("supplier review caps must be at least 1")
        if self.streaming_time_budget_seconds < 0:
            raise ValueError("streaming time budget must be >= 0")
        return self


def _require_interop_target(settings: Settings, url: str, name: str) -> None:
    """Remote interop fails closed unless the key and host are explicitly configured."""
    if len(settings.interop_signing_key) < 16:
        raise ValueError("INTEROP_SIGNING_KEY must be at least 16 characters when a remote interop route is enabled")
    lowered = settings.interop_signing_key.casefold()
    if "canary-token-do-not-log" in lowered or lowered.startswith("sk-"):
        raise ValueError("INTEROP_SIGNING_KEY uses a reserved marker")
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise ValueError(f"{name} must be an http(s) URL")
    if parts.username or parts.password:
        raise ValueError(f"{name} must not carry credentials")
    allowed = {item.strip() for item in settings.interop_allowed_hosts.split(",") if item.strip()}
    if parts.hostname not in allowed:
        raise ValueError(f"{name} host is not in INTEROP_ALLOWED_HOSTS")


@lru_cache
def get_settings() -> Settings:
    return Settings()
