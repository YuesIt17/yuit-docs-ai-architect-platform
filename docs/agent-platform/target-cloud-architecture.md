# Target cloud architecture — Cloudflare + AWS

**Status: PROPOSED / NOT DEPLOYED.** This is a candidate target architecture for review, not a released product, a new completed phase, a cloud bill, or security/compliance evidence. The closed/self-hosted default remains supported. The diagram is a logical system and data-flow view with deployment boundaries, not a complete network/subnet plan.

[Animated target view](brand-assets/coraium-target-architecture.gif) · [Static target view](brand-assets/coraium-target-architecture.png) · [Current logical view](brand-assets/coraium-current-architecture-a2a.gif)

## Design decisions and evidence boundary

| Area | Existing foundation | Proposed cloud target / gap |
|---|---|---|
| Edge | React UI, optional Go BFF and Keycloak/OIDC, API/SSE | Cloudflare DNS/CDN for static assets, WAF/rate limits, optional thin edge Worker for routing; authenticated origin over redundant Cloudflare Tunnel connectors. API/user-scoped content must bypass CDN caches. |
| AWS | Terraform foundation and cluster: VPC, EKS, general/Ollama node groups, IAM/IRSA, S3, ECR and KMS. **Not applied to AWS.** | Multi-AZ private workload subnets, verified NetworkPolicy, ingress, egress, storage class and autoscaling. General and isolated model/GPU node pools as needed. S3 is an AWS regional service, not an in-VPC database: use a VPC endpoint and scoped bucket policies. |
| Control plane | FastAPI, registry/manifest, approved entrypoints, roles and flags | Tenant-aware admission, user/workload/delegated identity, quotas, per-tool authorization and policy enforcement. A domain or namespace is not proof of tenant isolation. |
| Agents | LangGraph retail GraphRAG, MOCK-tested ADK reviewers, deterministic in-process product slices | Domain/engineering specialization, independent deployment only as justified; MCP scoped tool/resource access and peer-to-peer A2A scoped task delegation between independently deployed LangGraph and Google ADK agents. Validate live models and negative authorization cases before stronger claims. |
| Model plane | Direct default and optional LiteLLM; desktop proxy/mock aliases observed. Local Ollama, vLLM profile; GPU/live cloud unverified | LiteLLM as the single internal model gateway, separate keys/quotas/approved provider aliases, explicit egress policy. Private Ollama/vLLM as primary closed routes. Cloudflare Workers AI is a **new adapter proposal**; Bedrock is an optional AWS-managed route (existing gateway stubs are not exercised). Other cloud endpoints only with use case and approval. |
| Knowledge | Neo4j, Qdrant, MinIO, PostgreSQL, optional single-node Kafka, version fence, Celery/Redis ingest | Keep graph/vector adapters and evaluate supported HA deployment. RDS PostgreSQL with Multi-AZ option, private MSK Kafka with multi-AZ design, S3 objects/backups, Redis queue as needed. RDS/MSK are **not defined by the current AWS Terraform profile**. Self-hosted stores remain alternative deployments. |
| Durable execution | PostgreSQL/memory ledger, lease/fencing, one simulated approved action | Idempotent workers, separate chat checkpoints/run state, role/scope/digest-bound human approval, restricted tools/workspaces. No automatic production writes. |
| Operations | Helm/Compose, OTel/LGTM, CI evals, Vault/ESO templates | Terraform/Helm delivery, ECR, scoped IRSA, Vault/ESO and KMS, verified autoscaling/recovery, durable audit and data lifecycle. Evidence-based SLOs, eval and cost dashboards. |
| Product surfaces | Synthetic enterprise, engineering and wellness demos; unpublished SDK | Reusable enterprise intelligence, engineering intelligence, and non-clinical personal intelligence over the same contracts; open-source onboarding/SDK when owner approves. No medical/regulated production capability or adoption claim. |

## Three independent planes

1. **Request and inference:** Client → Cloudflare edge → Tunnel-backed private ingress → Go BFF/Keycloak → FastAPI → admission → registered runtime. LangGraph retrieves permission-filtered evidence from the graph/vector projection; ADK can call approved scoped tools. The runtime calls LiteLLM (private endpoint), which chooses an allowed alias. The diagram depicts a returned cited response, not a guarantee of tool calling or a live trace. Edge Worker and Workers AI are *different* products: the edge Worker routes requests; Workers AI is a managed inference endpoint called through LiteLLM. Cloudflare AI Gateway is not required in this design: avoid a second mandatory routing layer.
   **Cross-runtime interoperability:** LangGraph and Google ADK expose approved A2A endpoints and can delegate scoped tasks when justified. Agent Cards describe capabilities, not trust; authenticate/delegate effective user and agent identity. Return task ID, status and permitted evidence/artifacts, not native runtime state or unrestricted document access. The A2A label is a protocol, not a central broker. Phase 8 proved ADK → A2A → a separate LangGraph supplier fixture graph and its returned result, with MOCK tool choice. Additional directions, agents, live model selection and cloud deployment remain proposed/unverified. MCP remains the separate tool/resource protocol; neither protocol is the inference gateway.

2. **Durable runs:** API creates the run and stores state independently of chat checkpoints. Leased workers fence attempts. Sensitive actions require a human approval bound to actor, tenant, scope, action digest and expiry. A read-only work item can finish without approval; a resumed attempt is checked again. Isolated agent patch execution remains a future capability.
3. **Knowledge changes:** Document/label ingress writes raw objects to S3 and normalizes eligible data; the canonical head and outbox row commit atomically in PostgreSQL. A relay publishes event metadata to Kafka/MSK and a consumer applies version-fenced, idempotent projections to graph/vector stores. Relay/consumer delivery is at-least-once, not an atomic DB-to-Kafka transaction or exactly-once. Recheck ACL and version on read; do not make stale/revoked material available while projections lag. The default local write-through path remains available.

## Trust boundaries and cloud routing

- Clients cannot reach LiteLLM, Kafka, PostgreSQL, graph/vector stores or provider credentials directly. The edge does not make business authorization decisions; the application validates caller identity and permissions.
- Keep private workloads private: Cloudflare Tunnel connector inside the AWS network, authenticated upstream requests, no direct public origin bypass, restrictive security groups/NetworkPolicy; verify the ingress and SSE behavior. S3 uses scoped IAM/IRSA, VPC endpoint and encryption; no long-lived pod AWS credentials.
- `closed` mode uses the local model route only. A deployment/operator must explicitly allow a provider, model alias, data class and purpose before any external request. The application must enforce context minimization and classification **before** calling LiteLLM; gateway keys and aliases do not by themselves enforce data ACLs.
- Route credentials from Vault/ESO (or approved workload credentials such as IRSA for AWS); never include provider keys in UI or agent manifests. External cloud route failure must stay within the permitted boundary; never fallback from closed to managed or from one provider/region to another without specific authorization.
- Managed inference is logically outside the application's VPC boundary; this does not assert that every provider is outside the AWS Region (Bedrock is AWS-managed). Validate exact endpoint, pinned LiteLLM version, model support, latency, retention/residency and vendor policy for the selected use case before enabling it.
- Regulated or sensitive data requires additional assessed safeguards. Do not send private supplier records, credentials, or health records to external inference by default. Synthetic wellness is not clinical/regulated operation.

## Final delivery plan (planned)

[Phases 21–24 execution brief](phases-21-24-cursor.md) turns these milestones into a single bounded implementation assignment: common cloud Helm/profile contract and provider adapters, AWS reference and GCP portability, Cloudflare thin Worker/Tunnel and authorized Workers AI alias behind LiteLLM, optional managed AWS data plane, and profile-specific release evidence. GKE is an alternative placement for the private platform, not an extra hop in the AWS diagram. Use the [owner setup guide](cloud-lab-owner-setup.md) to prepare AWS IAM/SSO, budgets, Terraform, scoped Workers AI credentials and the test edge. No cloud account resources have been provisioned by this plan; the diagram and evidence status remain unchanged.

## Suggested validation milestones (not delivered phases)

| Gate | Required observed proof |
|---|---|
| AWS lab | Terraform plan review, owner-approved bounded budget, disposable EKS deployment and actual ingress, IRSA/S3, data services, NetworkPolicy and secret-rotation smoke; documented cleanup. |
| Cloudflare edge | Separate test hostname, redundant tunnel, direct-origin denial, auth/session/CSRF checks, WAF/rate controls, static-only caching, API and SSE tests. |
| LiteLLM + Workers AI | One opt-in synthetic/allowlisted case via pinned gateway; verify no external request under closed mode or policy denial; confirm usage attribution, timeouts, redaction, route capability and no unsafe fallback. Only after that evaluate Bedrock or another route. |
| Production data plane | Choose managed/self-hosted based on measured needs. Test RDS/MSK and projection correctness, duplicate/replay/revoke, broker and AZ failures, encrypted backup/restore and measured RPO/RTO. |
| Agent/platform readiness | Live authorized and denied calls, scoped MCP/A2A, workload/tenant isolation, run fencing, human approvals, eval regression, traces, SLO/load evidence and cost limits. No production/regulated claims without evidence. |

## Sources and regeneration

Internal evidence: [AWS profile](../../app/infra/aws/README.md), [gateway](genai-gateway.md), [capabilities](capabilities.md), [roadmap](roadmap.md), [system map](../learning/system-map.md), [multi-domain direction](multi-domain-architecture.md), [productization evidence](productization-evidence.md), [current overview notes](brand-assets/architecture-animation.md). No runtime status is promoted by this document.

Vendor design references (checked 2026-12-02): [Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/), [Cloudflare Workers AI OpenAI-compatible endpoints](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/), [LiteLLM provider list](https://docs.litellm.ai/docs/providers), [EKS VPC/subnet considerations](https://docs.aws.amazon.com/eks/latest/best-practices/subnets.html), [RDS Multi-AZ](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZ.html), [Amazon MSK Developer Guide](https://docs.aws.amazon.com/msk/latest/developerguide/what-is-msk.html). These support design feasibility, not verification of the Coraium integration.

Renderer: [render_target_architecture.py](brand-assets/render_target_architecture.py). With Pillow 13.0.0 and DejaVu Sans fonts installed (set `CORAIUM_FONT_DIR` if needed), from repository root run:

```bash
python docs/agent-platform/brand-assets/render_target_architecture.py
```

The GIF is 1600 × 1440, 150 frames, 21 seconds per loop. It animates the edge request, admission, retrieval/private inference, opt-in Workers AI route, A2A task from ADK to LangGraph and evidence return, approval, Kafka knowledge update/authorized retrieval and response. Each is illustrative and not necessarily part of one request. Static PNG preserves the explicit target status. Canonical C4 generated diagrams are unchanged.
