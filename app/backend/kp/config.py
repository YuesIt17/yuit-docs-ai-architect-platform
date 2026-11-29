"""Runtime settings (env / .env) for the Knowledge Platform API."""

from functools import lru_cache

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

    @property
    def oidc_algorithm_list(self) -> list[str]:
        return [a.strip() for a in self.oidc_algorithms.split(",") if a.strip()]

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


@lru_cache
def get_settings() -> Settings:
    return Settings()
