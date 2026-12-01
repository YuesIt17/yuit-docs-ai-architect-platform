"""Optional knowledge streaming. Default ingestion does not import a broker client."""

from kp.streaming.pipeline import KnowledgeStream, build_knowledge_stream

__all__ = ["KnowledgeStream", "build_knowledge_stream"]
