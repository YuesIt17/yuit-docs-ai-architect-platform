"""Application DI container — wires infrastructure, repositories, and the agent."""

from __future__ import annotations

from functools import lru_cache

from kp.agent.graph import KnowledgeAgent
from kp.agents.registry import AgentRegistry
from kp.application.jobs import CeleryJobQueue, InlineJobQueue
from kp.config import Settings, get_settings
from kp.infrastructure.cache import build_semantic_cache
from kp.infrastructure.embeddings import EmbeddingService
from kp.infrastructure.feature_flags import FeatureFlagService
from kp.infrastructure.llm import LLMClient
from kp.infrastructure.neo4j_graph import Neo4jGraphRepository
from kp.infrastructure.object_store import ObjectStore
from kp.infrastructure.qdrant_vectors import QdrantVectorRepository
from kp.infrastructure.vision import VisionService
from kp.repositories.hybrid_store import HybridKnowledgeStore
from kp.repositories.memory_store import MemoryKnowledgeStore
from kp.runs.factory import build_run_service
from kp.streaming.pipeline import build_knowledge_stream


class AppContainer:
    """Singleton-ish wiring for FastAPI dependencies and pipelines."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.embeddings = EmbeddingService(settings)
        memory = MemoryKnowledgeStore(self.embeddings)
        neo4j = None
        qdrant = None
        use_live = settings.store_backend == "live"
        if use_live:
            neo4j = Neo4jGraphRepository(settings)
            qdrant = QdrantVectorRepository(settings)
        self.store = HybridKnowledgeStore(
            memory,
            neo4j=neo4j,
            qdrant=qdrant,
            use_live=use_live,
            strict_live=settings.store_strict_live,
            enable_graph_resolve=settings.enable_graph_resolve,
        )
        self.object_store = ObjectStore(settings)
        self.llm = LLMClient(settings)
        self.vision = VisionService(settings)
        self.cache = build_semantic_cache(settings, self.embeddings)
        self.agent = KnowledgeAgent(self.store, self.llm)
        self.registry = AgentRegistry.from_settings(settings)
        self.flags = FeatureFlagService(settings)
        self.run_service = build_run_service(settings, self.registry, self.flags)
        self.streaming = build_knowledge_stream(settings) if settings.streaming_knowledge else None
        self.jobs = self._build_job_queue(settings)
        self._seeded = False

    def _build_job_queue(self, settings: Settings):
        if settings.job_backend == "celery":
            import redis

            self.job_redis = redis.Redis.from_url(settings.redis_url, decode_responses=True)
            return CeleryJobQueue(self.job_redis)
        return InlineJobQueue(self.store, publisher=self.streaming)


@lru_cache
def get_container() -> AppContainer:
    return AppContainer(get_settings())
