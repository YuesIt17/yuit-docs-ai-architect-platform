# 07 — Diagram-as-Code conventions for AI-readable architecture

**Status:** documentation convention proposed for the Coraium System Design package. It does not replace the existing canonical Structurizr workspace or diagrams generated from source.

## Format selection

| Need | Preferred format | Why |
| --- | --- | --- |
| Canonical C4 context, container, component and deployment views | **Structurizr DSL** (existing workspace) | One reusable model; explicit elements and relationships; consistent views |
| Sequence, state machine, ERD, flow and failure scenarios | **Mermaid in Markdown** | Direct GitHub rendering and text-based AI/Cursor editing |
| Complex UML when Mermaid cannot express the semantics | **PlantUML** | Precise UML notation |
| Workshop sketch or alternative layouts | **Excalidraw** (optional) | Human-friendly freehand design; **not** a second architecture source of truth |
| Evidence, SLO, constraints and architectural trade-offs | **Markdown tables/text + executable tests** | Prevent a drawing from being mistaken for an implementation result |

## Single-source-of-truth rule

- **C4 topology:** modify the existing [architecture source](../../architecture/) and regenerate using [diagram build workflow](../infra/diagrams/DIAGRAMS.md), rather than copying a Mermaid rendition and maintaining it independently.
- **Dynamic / process illustrations:** use inline `mermaid` blocks where the Markdown narrative lives; link back to the source files, ADR and tests.
- **No unsubstantiated edges:** mark each view `CURRENT`, `PROPOSED`, or `MIXED`; show optional/untested paths explicitly.
- **Build and review:** update the diagram when implementation changes; run the existing diagram drift check; examine rendering in GitHub Markdown. Textual naming should allow an AI agent to follow the diagram even without rendering.

## View contract — include with each design diagram

1. **Purpose** and architectural question addressed.
2. **Scope** (system boundary, profiles, deployment environment).
3. **Legend**: solid = supported design/request path, dashed = optional/planned/excluded (define for the specific view).
4. **Status** of each relevant external integration (`implemented`, `mock-tested`, `integration-verified`, `planned`).
5. **Trust / consistency boundaries** and state owner.
6. **Invariants, failures** (including retry and duplicate effect semantics).
7. **Verification**: test file/command and raw evidence link, if available.

## Examples

For a sequence diagram with approval and resume, use [critical flows](04-critical-flows.md) and the [phase-6 source diagram](../agent-platform/phase-6-system-design.md). For a split current/target system view, use [architecture](03-architecture.md).

## CI enhancements (proposal, not implemented)

1. Validate Structurizr DSL and generated diagram drift using the existing toolchain.
2. Extract Mermaid blocks from changed Markdown; render or parse with pinned Mermaid CLI in CI, preserving errors as artifacts.
3. Check internal relative links and require a diagram status section for each major design document.
4. Do **not** generate diagrams with an LLM and automatically merge without human review of the architectural semantics.

Official references: [Mermaid](https://mermaid.js.org/intro/getting-started), [GitHub Mermaid rendering](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams), [Structurizr DSL](https://docs.structurizr.com/dsl), [Structurizr export](https://docs.structurizr.com/export), [Structurizr AI/MCP integration](https://docs.structurizr.com/ai/mcp).
