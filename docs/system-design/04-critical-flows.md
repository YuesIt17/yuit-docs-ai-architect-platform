# 04 — Critical paths, contracts, consistency and failure handling

**Status:** existing documented behavior with explicit limitations; consult source code and tests before treating these sequences as executable specifications.

## Flow A — Retail knowledge request

```mermaid
sequenceDiagram
    actor U as Retail user
    participant A as API / admission
    participant R as LangGraph GraphRAG
    participant K as ACL-scoped KB stores
    participant M as LLMClient
    U->>A: Chat request + identity / role
    A->>A: Check agent admission and flags
    A->>R: Authorized invocation
    R->>K: Graph/vector retrieve with ACL
    K-->>R: Allowed evidence and citations
    R->>M: Context-bound completion
    M-->>R: Model result or error
    R-->>A: Answer, citations or degraded signal
    A-->>U: Scoped response
```

**Invariants to prove:** no forbidden source ID/text appears in retrieved context, citations, cached answer or logs; model fallback does not fabricate grounded citations; timeout/error is not silently treated as successful retrieval. This figure abstracts the actual fixed LangGraph graph; it does not assert a generic autonomous planner.

## Flow B — One simulated durable acknowledgement

Canonical implementation drawing: [Phase 6 sequence](../agent-platform/phase-6-system-design.md#2-successful-approval); data and state: [same source](../agent-platform/phase-6-system-design.md#3-state-machine).

```mermaid
sequenceDiagram
    actor I as Initiator
    actor H as Independent compliance approver
    participant API as Run API
    participant DB as PostgreSQL ledger
    participant W as Lease worker
    participant F as Flags / policy
    I->>API: Create + Idempotency-Key
    API->>DB: Insert queued run + event
    API-->>I: 202 run id and version
    W->>DB: Claim lease (fenced token)
    W->>DB: Commit proposed digest + waiting_approval
    H->>API: Approve version + digest
    API->>F: Recheck actor and kill switch
    API->>DB: CAS waiting_approval → resuming
    W->>DB: Claim resuming lease
    W->>F: Recheck role / allowlist / digest / expiry
    W->>DB: Insert unique DB effect + succeeded atomically
```

**Hard guarantees, within documented boundary:**
- Idempotency key scoped to initiator; same key plus different digest conflicts.
- Separate approver and initiator; optimistic concurrency via state version, lease fencing.
- Unique database effect and successful terminal transition share **one PostgreSQL transaction**.
- Approval expiry rejects the action; fail-closed Flagd applies at sensitive boundaries.

**Non-guarantees:** no exactly-once effect for remote SaaS/API, no general HITL product, no ADK/Graph turn resumption, no proven completed API restart Compose drill. The worker does **not** invoke an LLM for the acknowledgement.

## Consistency selection by operation

| Operation | Proposed/observed requirement | Reason |
| --- | --- | --- |
| Approval and effect transition | Strong transactional DB consistency | Cannot approve stale digest or duplicate local effect |
| Search vector and graph indexes | Refresh consistency to be characterized | Can tolerate index lag only if ACL revocation denies before result release |
| Flag and tool revocation | Fail-closed, policy recheck at effect | Safety dominates availability at write boundary |
| Metrics/log pipeline | Eventual / best effort, subject to audit design | Telemetry loss should not silently erase mandatory compliance evidence |
| A2A delegated task (future) | Idempotency, deadlines, durable state design required | Distributed timeout != cancellation of effect |

## Failure review

| Failure | Expected safe behavior / test |
| --- | --- |
| PostgreSQL unavailable before run creation | No ledger effect; API responds unavailable (documented 503) |
| Worker dies after lease | Another worker can claim after expiry; previous token cannot commit |
| Kill switch changes while awaiting approval | Recheck before effect; deny, do not insert |
| LLM/gateway errors | Degraded response; no valid KB citations from mock fallback |
| Tool scope escalation | Authorize server-side before execution; deny and audit |
| Outbox-less remote effect (future) | **Open design problem**; do not call it exactly-once |

Evidence: [phase-6 design](../agent-platform/phase-6-system-design.md), [phase-6 verification](../agent-platform/phase-6-evidence.md), [gateway](../agent-platform/genai-gateway.md).
