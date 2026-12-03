# Animated architecture overview

Curated README illustration (source baseline: `807234e34b9f16b17aedc0fa6d13c5b20c70ee13`, 2026-12-02). It summarizes logical paths and the first reference products, not a C4 deployment inventory, benchmark, live trace, or production-readiness claim. The animation uses illustrative packets; all paths remain visible in the static image.

- [GIF](coraium-current-architecture-a2a.gif) — 1440 × 1270, 131 frames, 19.65-second loop.
- [Static PNG](coraium-current-architecture-a2a.png) — complete, non-animated alternative.
- [Renderer](render_readme_architecture.py) — optional documentation utility, not a runtime dependency.

## Reading the flows

1. Cyan: client / optional Go BFF and Keycloak / FastAPI / admission / approved runtime (the demo bearer path may bypass BFF). GraphRAG retrieval and synthesis are guarded; the return animation represents citations/results, not a promise of streaming every step.
2. Green and violet: ACL-aware retrieval using configured graph/vector stores (or memory); LangGraph and ADK use the shared LLMClient. The solid model path is the default direct route; the dashed path passes through the existing optional LiteLLM proxy (`LLM_GATEWAY=litellm`). Desktop proxy and mock aliases were verified; live Ollama-primary behind the proxy and cloud routes remain unverified. See [GenAI gateway](../genai-gateway.md). Label assets use the object store. ADK reviewers are bounded, MOCK-tested; the product slices are synthetic/in-process.
3. Amber A2A: the Google ADK supplier reviewer delegates one read-only task through the A2A protocol to the separate LangGraph fixture evidence service and receives the result. The protocol is a peer link, not a central broker; two arrows denote a task and its returned result, not a proof of reverse task initiation. It is not a connection to the retail Neo4j GraphRAG chat graph. MCP is separately opt-in for the engineering reviewer's read-only knowledge tool. Both protocols were tested with a MOCK model; live model tool-calling remains unverified.
4. Violet durable runs: separate run ledger and leased worker; the approval branch is conditional. The implemented simulated acknowledgement/engineering review does not imply autonomous patch execution.
5. Amber knowledge events: optional head/outbox, relay and bus, version-fenced projection; streaming defaults off. The Kafka profile is single-node, at-least-once, not HA or exactly-once. Green default path means write-through. Source OCR is MOCK by default; RapidOCR is optional.
6. Cross-cutting telemetry and evaluations are shown as facilities, not a claim that every optional integration has been run.

Reference evidence: [system map](../../learning/system-map.md), [chat journey](../../learning/journeys/chat-graphrag.md), [ingestion journey](../../learning/journeys/ingestion-and-outbox.md), [run journey](../../learning/journeys/agent-admission-and-runs.md), [interop journey](../../learning/journeys/mcp-a2a.md), [phase 8](../phase-8-evidence.md), [phases 9–12](../phases-9-12-evidence.md), [productization](../productization-evidence.md), [phases 17–20](../phases-17-20-evidence.md). Engineering harness roles/skills are guidance, not added services. The [canonical diagrams](../../../architecture/diagrams/) remain their own generated artifacts. Do not edit them to match this illustration.

## Regeneration

Use an isolated Python environment and installed DejaVu Sans regular/bold fonts (on Windows set `CORAIUM_FONT_DIR` to the directory containing `DejaVuSans.ttf` and `DejaVuSans-Bold.ttf`). From repository root:

```bash
python -m pip install Pillow==13.0.0
python docs/agent-platform/brand-assets/render_readme_architecture.py
```

Update this curated source and its evidence references when the logical topology changes; review the static image and all GIF frames. This does not change the canonical diagrams-as-code pipeline.
