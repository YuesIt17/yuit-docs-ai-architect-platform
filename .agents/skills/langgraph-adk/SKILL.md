---
name: langgraph-adk
description: >-
  Explains how Coraium uses LangGraph for GraphRAG and optional Google ADK for
  the policy reviewer without claiming checkpoint portability. Use when editing
  or reviewing kp/agent or kp/agents/adk.
paths:
  - "app/backend/kp/agent/**/*.py"
  - "app/backend/kp/agents/**/*.py"
---

# LangGraph and ADK

LangGraph graph: `KnowledgeAgent._build` in `app/backend/kp/agent/graph.py`. Nodes include `guard_input`, `route`, `graph_retrieve`, `vector_retrieve`, `synthesize`, `guard_output`.

ADK reviewer: `app/backend/kp/agents/adk/reviewer.py`. Dispatch is `kp/agents/runtime.py`. ADR-014. Switching `runtime` does not migrate checkpoints.

Official references: LangGraph state graph docs for the installed `langgraph` version in `app/backend/uv.lock`, and ADK docs only for symbols this package imports. Do not describe a planner that the code does not call.

Live model tool-calling is not verified unless the current evidence file says a live run happened.

## Stop

Do not add a second orchestration framework. Do not claim the two runtimes share memory.
