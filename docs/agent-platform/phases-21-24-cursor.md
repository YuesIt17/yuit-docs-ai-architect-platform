# Cursor implementation brief — Phases 21–24: Cloud portability and Coraium v1.0

**Status: PLANNED.** This is an implementation assignment, not evidence that the features exist or have been deployed. Baseline: `28fef1b435d09325bd350256ca2dd1b14d1d6c0d` (2026-12-03, PR #25 merged). Re-read the current branch before editing. The owner approves architecture and any real deployment, spending, publication or merge.

## Mission

Finish the platform's infrastructure journey toward [Target cloud architecture — Cloudflare + AWS](target-cloud-architecture.md), while preserving a genuinely usable local/self-hosted mode and adding a second cloud profile for GCP. A single set of application images and one Helm chart must run on both EKS and GKE. Provider-specific provisioning and SDK integration belong below stable platform contracts, not inside agents. AWS is the first reference cloud; GCP is a portability target, not a simultaneous deployment or a claim of multi-cloud HA.

Complete the phases below in dependency order, in one coordinated assignment with reviewable commits and checkpoints. Stop adding features when the exit criteria are satisfied. Do not equate configuration with runtime verification. An unauthenticated environment is sufficient for implementation and CI, not for claiming a cloud deployment.

The human owner prepares accounts, identity, billing and a controlled lab with the [AWS and Cloudflare owner setup guide](cloud-lab-owner-setup.md). Do not assume those steps have occurred.

## Before editing

- Read [AGENTS.md](../../AGENTS.md), [roadmap](roadmap.md), [capabilities](capabilities.md), [delivery workflow](delivery-workflow.md), [engineering harness](engineering/harness/README.md), [target cloud design](target-cloud-architecture.md), [gateway documentation](genai-gateway.md), [AWS profile](../../app/infra/aws/README.md), [interop journey](../learning/journeys/mcp-a2a.md), [Kubernetes hardening](../infra/k8s/k8s-hardening.md), [secrets](../infra/secrets.md), and [diagram generation](../infra/diagrams/DIAGRAMS.md).
- Use existing harness roles/skills: task-triage, architecture-review, openspec-delivery, kubernetes-helm, security-review, kafka-outbox, postgresql-data, observability, ai-evaluation, test-and-regression. Use the existing review/approval gates. Do not create a new agent fleet.
- Record baseline tests, tool versions, current feature flags, existing ports, identities, adapters, state ownership and links to source. Do not copy production data or employer IP. Synthetic retail fixtures only for remote calls.
- Create OpenSpec changes `phase-21-cloud-portability`, `phase-22-cloudflare-edge-inference`, `phase-23-managed-data-plane`, `phase-24-release-verification`, with proposal/design/tasks and behavioral specs as needed. Capture major decisions in available next ADR numbers. Keep this brief as the execution guide; do not duplicate canonical requirements.
- Work on a feature branch, Conventional Commits; no changes directly to main. Do not apply Terraform, deploy a Worker, create DNS, push public images, or merge without explicit owner approval. Do not request cloud credentials in chat or commit them. No production traffic or regulated data.

## Architecture contracts

| Layer | Local / closed | AWS reference | GCP portability |
| --- | --- | --- | --- |
| Kubernetes | Compose / kind / desktop | EKS | GKE Standard |
| Container artifacts | Local image build | ECR | Artifact Registry |
| Workload identity | K8s service accounts, demo secrets | Existing IRSA | Workload Identity Federation for GKE / ADC |
| Object storage | FS (explicit demo), MinIO | Native S3 | Native Cloud Storage |
| Block storage | Local dev PVCs | Encrypted EBS gp3 CSI | Encrypted Persistent Disk CSI |
| PostgreSQL | In cluster | RDS PostgreSQL (optional managed overlay) | Cloud SQL PostgreSQL (later managed overlay) |
| Event bus | Memory / local Kafka | Kafka / private MSK overlay | Kafka; managed Kafka only after auth compatibility proof |
| Queue | Redis / Celery | Redis / Celery | Redis / Celery |
| Graph/vector | Neo4j/Qdrant | Same, persistent, tested | Same, persistent, tested |
| Secrets | Demo or Vault + ESO | Vault + ESO, KMS unseal | Vault + ESO, Cloud KMS unseal if exercised |
| Model plane | Direct default; optional LiteLLM | Internal LiteLLM + private model, opt-in Workers AI/Bedrock | Same gateway, opt-in Workers AI/Vertex AI only if separately verified |
| Edge | Local ingress | Cloudflare DNS/WAF + tunnel + thin Worker | Same edge connector configuration, not a second application |
| Observability | OTel/LGTM | Same instruments/dashboards | Same instruments/dashboards |

```mermaid
flowchart TB
  Client[Web / SDK] --> Edge[Cloudflare DNS - WAF - optional Edge Worker]
  Edge --> Tunnel[Cloudflare Tunnel connectors]
  Tunnel --> BFF[Go BFF / OIDC]
  BFF --> API[FastAPI - admission - policy]
  API --> LG[LangGraph]
  API --> ADK[Google ADK]
  LG <-->|scoped A2A tasks and results| ADK
  LG --> GW[Internal LiteLLM]
  ADK --> GW
  GW --> Local[Private Ollama / vLLM]
  GW -. authorized external alias .-> CF[Cloudflare Workers AI]
  GW -. separately approved .-> Managed[Bedrock / Vertex AI]
  API --> PG[PostgreSQL - run ledger - outbox]
  PG --> Kafka[Kafka - versioned events]
  Kafka --> KV[Neo4j / Qdrant projections]
  LG --> KV
  API --> Objects[ObjectStore contract]
  Objects --> S3[S3 on AWS]
  Objects --> GCS[Cloud Storage on GCP]
  Objects --> MinIO[MinIO locally]
```

This is a target, not a shipped topology. The actual Phase 8 protocol proof is ADK supplier reviewer to a separate LangGraph fixture evidence service and the returned result. It is not the independent retail GraphRAG agent or unrestricted bidirectional delegation. Preserve runtime semantics and identity checks. A2A is agent interoperability; MCP is tool/resource access; neither is an inference gateway. The cloud deployment must not silently change the model, embedding space, source ACLs or run guarantees.

## Phase 21 (P0) — Portable deployment foundation

**Goal:** reproducible same-image deployment on local Kubernetes and cloud-selected EKS/GKE profiles. AWS is first. Offline acceptance is mandatory; live gates are separately controlled.

### 21.1 Inventory and profile contract

- Inspect `app/infra/aws/{foundation,cluster,modules}`: existing VPC, EKS, general/Ollama node groups, IRSA roles, EBS CSI, buckets, ECR and KMS. Do not replace working modules just to standardize names. Check provider/module pins, quotas, supported Kubernetes versions and region availability at planning time. The existing Terraform has **not** been applied.
- Add a small versioned provider-neutral deployment contract: cluster connection, namespace, registry/image digests, storageClass, workload identity annotations, object bucket, provider-specific configuration, secrets references, service endpoints, ingress host/class and observability endpoints. Expose non-secret Terraform outputs and a deterministic mapping into Helm values. Document precedence and reject unknown profiles/contradictory inputs.
- Keep provider-specific Terraform roots and lockfiles. Prefer `app/infra/aws/` and `app/infra/gcp/` with equivalent foundation/cluster lifetimes; common docs, scripts, schemas and Helm chart under existing `app/infra/`. Do not create an artificial universal Terraform module that hides VPC/IAM semantics. State must be isolated by provider/environment, encrypted, access-controlled and locked; never commit state, real plan files, credentials, or account outputs.
- Add reusable scripts/Make targets for validate, render, plan, deploy-to-selected-context, smoke, and documented cleanup. Plan-only by default; refuse ambiguous kubectl context/account/project, accidental production namespaces or missing environment selection. Real apply/destroy require manual approval with reviewed exact plan, owned disposable environment, region and budget. Never automatically destroy retained state/data buckets. Document teardown ordering and leak checks.

### 21.2 Shared Helm chart and cloud overlays

- Extend `app/infra/helm/knowledge-platform`; compose and desktop values remain unchanged by default. Add validated common cloud values and minimal AWS/GCP overlays (`values-cloud.yaml`, `values-aws.yaml`, `values-gcp.yaml`, or equivalent documented names).
- Images pinned by immutable digest, private registry access, resource requests/limits, probes, service accounts per API/ingest/run worker/gateway, restricted pod security, private ClusterIP services. Add storage-class selectors, external endpoints/secret references and explicit in-cluster/external service choices. Avoid desktop host gateway, demo authentication/passwords, NodePort operations consoles, and embedded demo Keycloak in cloud values. Use external OIDC via BFF; provision a non-demo Keycloak with persistent DB only if needed.
- Chart currently has `automountServiceAccountToken: false`, static local secret env, MinIO and desktop defaults. Preserve restrictive default; allow only the scoped projected tokens and annotations needed by IRSA/WIF. Test token injection, correct namespace/subject and denied cross-service permissions. No long-lived AWS/GCP keys. Separate cloud Vault/ESO and provider secret refs from local demo values.
- Expose cloud profiles for LiteLLM, Kafka/relay/consumer, durable run worker, Flagd, and optional MCP/A2A services only where required. No cloud services bind public IP directly; only BFF/UI via approved ingress. Ensure network policies allow intended DNS/identity/DB/Tunnel/gateway paths, deny unintended access, and are actually enforced by chosen CNI. Keep administrative endpoints private.
- GCP IaC: VPC/subnets/private GKE nodes, authorized admin access, Artifact Registry, GCS buckets with uniform access and public prevention, backend state, workload identity scoped to bucket, PD CSI/storage, explicit NAT/egress and region, optional Cloud KMS. Pin tested provider/module versions; use IAM bindings for exact service accounts, not broad project owner privileges. Start with in-cluster data services for parity; no cloud-managed GCP database/Kafka call required here.

### 21.3 Object-store portability and correct failure semantics

Current `app/backend/kp/infrastructure/object_store.py` creates a MinIO client for live mode using static credentials, catches initialization errors and falls back to local FS. It also creates a bucket on initialization and returns `s3://` URIs for both local and MinIO. That implicit downgrade is unsafe in a distributed deployment.

- Keep caller-facing contract (`put_bytes`, `put_json`, `get_bytes`, `presign`, content hash, safe storage name) stable unless a versioned migration is necessary. Introduce explicit provider selection (e.g. `OBJECT_STORE_PROVIDER=filesystem|minio|s3|gcs`) separate from graph/vector/store mode. Native AWS SDK default credential chain with IRSA; native GCS SDK ADC/WIF. Prefer optional pinned extras and lazy imports; update `uv.lock` and Docker build only as needed. Compose remains usable.
- Return a provider-qualified validated locator (legacy `s3://` handled deliberately; `gs://` or opaque internal reference for GCS). Enforce exact scheme, bucket and allowed prefix; reject path traversal, foreign bucket, encoded escapes, invalid keys, and untrusted URI injection. Preserve raw/recognized artifact hash/provenance and references through DB/export. Document migration and rollback; never pretend cross-provider migration is automatic.
- Cloud bucket is provisioned by Terraform; application must not create it or silently switch to FS. Missing bucket, credentials, timeout, 403/404 or failed upload report typed failures; local FS only by explicit dev profile. Avoid filesystem initialization for native cloud providers. Short-lived signed downloads only after current ACL; test signing with cloud workload identity (GCS may require IAM signBlob via scoped impersonation). If signing is not supported or would overgrant, use an authorized streaming download endpoint instead; never expose bucket publicly. Preserve content type and limits.
- Shared contract tests for all adapters with in-memory/emulator/SDK fakes, tagged live integration tests, exact hash roundtrip, invalid URI and access denied, absent dependency, restart/shared-blob visibility, no fallback on provider failure. Verify denied bucket/prefix with real identities only in approved cloud labs.

**Exit:** local chart smoke plus Helm lint/template all variants, schema/negative checks, Terraform fmt/validate and reproducible plans if authenticated, no real secrets or provision-by-default; cloud-specific tests labeled separately. AWS disposable EKS lab (approved): deploy using same digest, private service networking, BFF OIDC, S3 artifact roundtrip and IRSA deny tests, healthy trace, cleanup. GCP profile: code and validation required; independent GKE identical smoke required to call it runtime-verified. No AWS/GCP runtime claim from rendered YAML alone.

## Phase 22 (P0) — Cloudflare edge and managed AI inference

**Goal:** prove one narrowly authorized managed inference path without weakening the platform's closed-default guarantees. Keep the two Cloudflare products distinct.

### 22.1 Model policy and LiteLLM

- Review `kp/config.py`, `kp/infrastructure/llm.py`, admission/manifest/runtime and existing `tests/test_llm_gateway.py`. Today the proxy admits only `chat-default` and `chat-mock`; multiprovider cloud stubs are commented and existing Compose uses a floating LiteLLM image tag. Merely adding an alias to YAML would not make routing authorized or tested.
- Pin a reviewed LiteLLM version/digest and compatible dependencies. Add internal Helm Service/Deployment and secret refs (consider persisted gateway metadata DB if virtual keys/quotas require it). Keep no public admin or inference endpoint, separate admin/run credentials, approved alias access, rate/token/time limits and explicit retry policy. Keep local-only config distinct from cloud opt-in config, with no external model aliases or provider credentials in closed pods. No new second mandatory AI gateway.
- Introduce one explicit Workers AI alias (e.g. `chat-cloudflare-public`) with a pinned compatible model, provider metadata, supported capabilities (chat/stream/tools where actually supported), permitted data classes/purposes/principals, endpoint/region constraints and token cap. Use the pinned LiteLLM native Cloudflare adapter if compatible; otherwise use its documented OpenAI-compatible custom endpoint with account-specific Workers AI base URL `https://api.cloudflare.com/client/v4/accounts/<account_id>/ai/v1`. Validate exact parameter mapping and selected model against docs and tests instead of copying an untested YAML snippet. Do not send live requests until owner approval.
- Central authorization must run before **any** model call for LangGraph, ADK, product agents and their tool/A2A delegated contexts. Use configured restricted deployment policy and immutable request-scoped alias, not a user-provided URL, prompt, flag or agent card as permission. Classification of outbound context must include retrieved documents, system/tool messages, media and artifact content. Unknown/mixed class denies by default, prompt injection never escalates. Use explicitly public/synthetic fixture content only for initial managed alias, minimize context, and do not send health, private supplier, proprietary docs or credentials. Do not assume prompt redaction alone guarantees privacy.
- Separate model egress from Cloudflare ingress: only gateway/provider workload can reach allowed managed provider endpoints in enabled profile; API/agent pods can reach only internal gateway/local inference. Standard K8s NetworkPolicy cannot match domains; use a constrained egress proxy or suitable CNI/firewall with DNS/TLS-aware policy and verify effective behavior. No wildcards/unsafe redirects/private-IP SSRF, timeout or provider failure must not silently select any other data class/provider/region. Closed may fail closed or return explicitly degraded uncited response; preserve existing MOCK behavior with unmistakable markers. Disable logs of raw prompts, credentials, tools and sensitive traces; record outcome/usage/latency/route policy without content. Budget alerts are not hard spending caps: enforce request/token quotas and bounded retries.
- Add offline mock HTTP/provider tests for allowed and denied routes, concurrent alias isolation, gateway key denial, unsupported capability, sanitized payload, rate/timeout and external failure. Test entire gateway path with fake endpoint and network-negative cases; assert zero external requests for closed/denied/unknown classification and no unsafe fallback. Test actual cloud alias only with synthetic text, explicit low quota, scoped token from secrets, approved usage accounting, provider data handling/residency review. Record model ID/version, region/processing constraints if known, response class, duration, observed token usage (or unsupported), trace ID and failure. Do not treat successful direct curl as platform integration.
- Do not silently use hosted embeddings: leave current embedding model/index unchanged. Provider embedding change requires re-index/version isolation, retrieval quality and ACL evidence. Bedrock and Vertex routes may be independently configured and verified after Workers AI; keep disabled and marked not verified if credentials/approval absent. Do not upgrade to live tool calling unless tool capability and denial cases actually pass.

### 22.2 Edge Worker and Tunnel

- Create a small TypeScript project under `app/infra/cloudflare/` (or repository-consistent path) with pinned Wrangler/lockfile, configuration example and local tests. Use Cloudflare Worker as thin edge routing, request ID, bounds/header policy and cache control. Deterministic destination allowlist, no arbitrary origin/URL forwarding, no user-controlled upstream host, no inference keys in Worker/client. No direct LLM proxy from browser. Keep BFF/OIDC as authoritative user auth/CSRF/session guard; strip spoofable internal headers before upstream, preserve legitimate cookies and streaming. Worker can be bypassed in local/GCP tests; no Cloudflare SDK inside core agents.
- Use Cloudflare Tunnel connectors in Kubernetes to private ingress or a dedicated internal service hostname. Set up separate ingress hostname/route avoiding Worker recursion; protect any origin hostname against public direct bypass with service authentication/Access where compatible (do not accidentally block login callbacks). Verify origin identity and network policy; two cloudflared replicas with placement/health/PDB and tested reconnection; no inbound origin port. Define explicit DNS, WAF/rate limit rules and SSL/TLS mode, no public API/store/model consoles. Store tunnel credentials in approved secret references; no plaintext in Terraform outputs or state artifacts. Keep edge disabled by default.
- Cache only immutable public assets (content hashed). Bypass personalized/authenticated, API, upload, run and SSE paths; ensure streaming and disconnect behavior without buffering or replaying sensitive responses. Bound uploads/request size; timeout and reconnect semantics match existing API. Keep application rate limit and permissions; edge policies are defense in depth, not tenant authorization. Explicitly document managed edge exposure is not strict air-gap.
- Offline: Miniflare/Wrangler tests for routing, method/path host validation, spoofed headers, cookies, redirect/auth callback, API no-store, stream passthrough, origin errors and no arbitrary URL. Local integration test through worker mock to existing BFF/API. Live after approval on test hostname: browser login, direct-origin denial, no-cache authenticated/SSE, WAF/rate sample, tunnel replica shutdown/reconnect, scoped logs and cleanup. Cloudflare plan limits/features must be verified before claims.
- First managed AI scenario: existing public/synthetic reference answer or read-only policy summary through normal admitted platform API → agent → shared LLMClient → LiteLLM → Workers AI → response. The edge Worker is **not** a new LangGraph/ADK orchestrator. Any separate Cloudflare Agents SDK / Durable Objects agent is deferred until a justified edge use case; do not duplicate run ledger, permissions or routing. Workers AI binding is an alternative for explicitly designed edge-only tasks, not a backdoor around LiteLLM.

**Exit:** offline gateway and Worker suites green; closed tests prove no egress, no unauthorized route/fallback; approved external synthetic call through platform, and approved edge test prove the two integrations independently. Mark each `CONFIGURED` / `MOCK_TESTED` / `RUNTIME_VERIFIED` with evidence.

## Phase 23 (P1) — Managed data plane and reliability

**Goal:** realize the AWS target data plane while keeping a lower-cost, self-hosted lab and GCP-compatible contracts.

- Add optional separate AWS Terraform data layer (RDS PostgreSQL, private MSK, S3 endpoints/policies, backup lifecycle), disabled by default and isolated from cheap cluster lab. Review capacity, subnets, encryption, key ownership, security groups, DB TLS, maintenance/version policy, deletion protection, backups, audit and costs. RDS/MSK are not in current AWS profile. Avoid deploying expensive multi-AZ resources just to validate YAML. Provide a disposable small test overlay and a proposed HA configuration with stated limitations; cost estimate and teardown with retained backups. Do not claim HA from Terraform plan.
- Helm points to external PostgreSQL/Redis/Kafka via secret-managed endpoints. Separate app, migration, run/stream and gateway DB roles; least privilege; migration job and ordered readiness, connection bounds, TLS certificate validation, Vault/ESO dynamic credential compatibility and rotation. No embedded databases and default passwords for managed profile. Local in-cluster versions remain viable.
- Existing `kp/streaming/bus.py` uses aiokafka with plain bootstrap and a fixed consumer group; extend client auth configuration for TLS and selected managed broker security protocol. Validate actual client support (e.g. SASL/SCRAM with secret rotation or MSK IAM/OAUTH token provider with workload identity if chosen) for producer and consumer, not just endpoint substitution. Separate environments/topic prefixes and groups, ACLs for relay and consumer, partition key/version order, bounded retry and dead-letter/replay strategy. Never auto-fallback Kafka to memory in managed profile.
- Preserve PostgreSQL canonical head + transactional outbox; event metadata only, monotonic version fence, replay/dedup/ACL rechecks. Test relay crash before/after publish, duplicate/out-of-order publish, consumer crash before offset, rebalance/partition ordering, broker outage/reconnect, revocation while projections lag, redelivery and poison events. At-least-once, not exactly-once. Fix any discovered correctness gap rather than hiding behind managed infrastructure.
- Preserve leased durable run and approval semantics; multiple replicas only after concurrency, fencing, stale approvals/replay and resource isolation tests. No autonomous real patches or external mutation. Keep A2A/MCP opt-in, separate service identities and deadlines, signed/authenticated scoped tasks/tool calls, no broad remote data access.
- Neo4j/Qdrant remain explicit stateful workloads on encrypted volumes initially; choose supported HA/storage/backup architecture only when justified, document edition constraints. Test backup/restore of PG, object/artifacts, graph/vector projection rebuild and Vault state. Define recovery runbook with actual measured RPO/RTO and restore consistency; verify lost blobs do not become false citations. Test secret rotation and node/pod restart; no destructive test of real data.
- GCP managed alternatives are not needed to prove Helm and core portability. Document Cloud SQL/managed Kafka/Cloud KMS options and security differences; implement only verified equivalent interfaces and run separately if chosen. No third cloud or cross-cloud data replication in v1.
- OTel/LGTM dashboards: request/agent/admission/model alias outcomes, active/queued runs, stuck leases, consumer lag/outbox age, projection staleness/ACL denials, DB/pool, provider usage/cost and error rates, edge/ingress availability. Derive initial SLI/SLO from measured synthetic load, not aspirational numbers. No tenant identifiers or secrets as metric labels. Alerts have owner/runbook; prove recovery and notification during authorized synthetic drill.

**Exit:** default and managed manifests validated, real TLS/auth path and failure cases tested if approved, observed restore and data correctness. AWS managed target remains CONFIGURED or BLOCKED if not actually created. GCP is independent, not claimed managed-service parity.

## Phase 24 (P0) — Release candidate and operational evidence

**Goal:** a finite release definition; stop adding frameworks and product features.

1. Add CI for IaC and Helm render/lint/security policy/lint, provider matrix, Worker tests, immutable image builds/SBOM and scan, existing Python/Go/TS gates and architecture tests. Plans without credentials only where valid; protected environment and short-lived federated CI credentials for actual cloud changes, explicit manual approvals and review of exact plan. No auto-apply on PR/push. Avoid leaking secrets from plan artifacts, logs or state.
2. Run reproducible closed local smoke with no external provider traffic; live local model path through LiteLLM if hardware available. Keep direct/local default and all existing phase 1–20 regressions. Use synthetic data only. Document blocked local Docker/model tasks if applicable.
3. For each approved cloud environment run same smoke: login/roles → upload synthetic label → ingest → authorized and denied retrieval/citations → model alias → scoped ADK-to-LangGraph A2A result (do not conflate with retail graph) → durable run/approval → outbox/projection update → trace/eval. Validate secure, working public edge only for AWS reference; raw cloud object integrity and denied unauthorized identity; no application code patch per cloud. Run GKE with same digest/profile contract if approved; if not, report portability configured, not verified.
4. Prove bounded Cloudflare Worker/Workers AI journey and unauthorized classes/closed egress denial. Validate actual failure behavior, provider timeout/no fallback, tunnel reconnect, restore and revocation tests. Verify target A2A routes if deployed/live model tested; no claim of general peer delegation without separate implementation/evidence. Verify Bedrock only if desired and approved, otherwise annotate it as optional.
5. Produce sanitized evidence ledger `docs/agent-platform/phases-21-24-evidence.md` with date, commit, version, environment, commands, observed outputs, trace/eval/test IDs, cost estimate vs actual, gaps, and status per capability/profile. Use explicit DESIGN_ONLY, CONFIGURED, MOCK_TESTED, RUNTIME_VERIFIED, LOAD_TESTED, BLOCKED; never promote on intention. Record cloud teardown and remaining retained resources. Do not expose public account IDs, private hostnames, tokens, private data or vendor billing screenshots.
6. Finalize runbooks: deploy/recreate/rollback, DB/object migration and backup/restore, key rotate/revoke, model kill switch/egress deny, Worker/Tunnel recovery, provider deactivation and shutdown/cost control. Document operational ownership, incident checklist, safe dependency upgrade, observability and a tiny onboarding/quickstart.
7. Update roadmap, capability evidence matrix, target diagram claims, generated C4 pipeline (do not hand edit), current animation only if topology/evidence changes, README and defense deck per AGENTS. Run diagrams build on chart/graph changes. Actual version release/tag/publish is owner-approved only.

### Verification matrix and stop rule

| Gate | Mandatory evidence | Live dependency |
| --- | --- | --- |
| Local regression | Python/Go/TS checks; deterministic eval/ACL; Helm local profile; local smoke | Local runners/containers |
| Portable infrastructure | fmt/validate, lockfiles, Helm render & policy matrix, adapter contracts; plan with approved identity if possible | None for static checks |
| AWS reference | EKS same digest, role-bound object storage, OIDC, network enforcement, synthetic journey, observed cleanup | AWS credentials and explicit spend approval |
| GCP portability | GKE same digest, WIF/GCS roundtrip and denied cross identity, same smoke | Optional separate approved GCP lab |
| Cloudflare edge | Unit/integration, authenticated test hostname, no origin bypass, no-cache/SSE, replica recovery | Cloudflare account/domain, approvals |
| Workers AI | Allowed synthetic route, blocked sensitive/closed, zero unintended calls, route trace/limits | Scoped account token and approval |
| Managed AWS data | TLS/auth, replay/revocation, run fencing, actual restore and measured results | Approved RDS/MSK lab, not a cheap baseline |
| Release | Reproducible evidence, docs, runbooks, no secret scan findings, reviewed limitations | Founder sign-off |

**Release tiers:** `v1.0-rc` can mean a locally verified release candidate plus validated provider configuration; do not label it AWS/GCP deployed or production-ready. The **Cloudflare + AWS reference target** is reached only after the AWS lab, live edge, live authorized Workers AI, managed data-plane and release smoke gates pass. Private inference, Bedrock, GKE and HA are independently scoped status rows; do not label optional branches live without their own evidence. If access/budget prevents a live gate, complete all independent code/CI/docs, report BLOCKED with exact prerequisites, and leave the cloud milestone open. Do not hide status in aggregate green badges. No certification, medical/regulated-data production, infinite scaling, multi-cloud failover or external customer adoption claim.

### Commands to preserve and extend

Run repository-native commands from appropriate directories; record exact actual versions and results. Suggested checks (adapt to real scripts):

- `cd app/backend && uv lock --check && uv sync --frozen --extra dev --extra ocr --extra queue --extra streaming`; `uv run --frozen ruff check .`; `OTEL_SDK_DISABLED=true uv run --frozen pytest -q`; `uv run --frozen python -m evals.run_eval --report eval-report.json`.
- Go BFF: `go vet ./...`, `go test -race ./...`, `golangci-lint run`; frontend existing package scripts; preserve API contracts.
- Terraform `fmt -check -recursive`, `init -backend=false`, `validate` per root; distinguish offline validation from authenticated plan. Helm lint/template local, common cloud, AWS and GCP plus expected invalid configs; architecture pytest and generated diagrams per AGENTS.
- Worker `npm ci`, lint/typecheck/test; `wrangler` local/dry-run with placeholders only; no deployment from CI. Provider contract tests and network tests with fake endpoint; live calls disabled by default.
- Record any unavailable tooling honestly and rerun after remediation. No test skipping merely to obtain a green status.

## Vendor references (review exact pinned versions at implementation time)

- [EKS IRSA](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html); [EKS private clusters](https://docs.aws.amazon.com/eks/latest/userguide/private-clusters.html)
- [GKE Workload Identity Federation](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/workload-identity); [Cloud Storage authentication](https://docs.cloud.google.com/storage/docs/authentication); [Managed Service for Apache Kafka](https://docs.cloud.google.com/managed-service-for-apache-kafka/docs/overview)
- [Cloudflare Tunnel on Kubernetes](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/deployment-guides/kubernetes/); [Workers AI OpenAI-compatible API](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/)
- [LiteLLM providers](https://docs.litellm.ai/docs/providers/); [RDS Multi-AZ](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZ.html); [MSK](https://docs.aws.amazon.com/msk/latest/developerguide/what-is-msk.html)

## Expected Cursor handoff

At the end, provide a per-phase status table, changes/ADRs/OpenSpec links, verified test commands and results, clear cloud blockers (no secrets), deployment/rollback instructions, remaining risk, and proposed next authorized lab. The owner decides when to merge, run a paid lab or release. No fabricated proofs.
