# Owner setup guide — AWS + Cloudflare lab

**Status: preparation only / not deployed.** This guide accompanies [the Phases 21–24 Cursor assignment](phases-21-24-cursor.md). It distinguishes what the owner can prepare now from what must wait for verified implementation. The commands below are examples for the owner's own approved lab. No credentials, account changes, live provider calls, spend or deployment have been performed by writing this guide.

## 0. Start small and keep the lab disposable

The target is Cloudflare + AWS, with GCP portability. First run a local reference and a low-cost disposable AWS lab; add paid services one at a time. Use only original synthetic retail/policy examples. Do not send customer, employer, credential or health data to cloud inference. Confirm the provider's account eligibility, billing, region/model access and terms for your situation; do not bypass restrictions.

| Prepare now | Wait for Cursor implementation and explicit approval |
| --- | --- |
| AWS account, MFA, IAM Identity Center, temporary CLI identity, budget alerts, region/quota review | Terraform apply, EKS runtime, image push, RDS/MSK, GPU nodes, public traffic |
| Cloudflare account, MFA, test domain/subdomain choice, review Workers AI model/limits and token creation | Real inference call, live Worker deployment, DNS/Tunnel changes, paid plan or public routing |
| Local CLI tools, repository pull after merge, inspect Terraform plans | Actual AWS/GCP deployment and evidence, release/publication |

Suggested first lab: AWS `eu-north-1` (Stockholm, existing Terraform default), environment `lab`, two general nodes as existing config, **Ollama node count zero** for initial MOCK tests, in-cluster PostgreSQL/Kafka/Redis/Neo4j/Qdrant with small encrypted storage, no RDS/MSK/GPU yet. Check resource capacity and service availability; change region only consistently across foundation/cluster/state. Choose an owner-approved cost ceiling/time window and verify estimated costs before any apply. The actual count/size must fit the rendered services and measured workload. There is no guarantee this lab fits a free tier.

## 1. Prepare AWS account and access

1. Open [AWS Console](https://console.aws.amazon.com/) in your own account. Prefer a separate sandbox account/project (not an employer or production account). Enable MFA on the root user, keep recovery details secure, and never use root for daily work. Configure payment/billing notification and account recovery.
2. In [IAM Identity Center](https://console.aws.amazon.com/singlesignon/), enable or use an existing suitable instance; if using AWS Organizations, assign a dedicated sandbox account and a lab permission set. Create a named human identity with MFA and assign only the permissions needed to plan/create the reviewed resources. Separate read-only/plan and approval/apply roles where practical. Root access keys and broad permanent IAM user keys are not needed. If an organization requires a different short-lived identity path, follow its policy; do not loosen it.
3. In Billing and Cost Management, configure AWS Budgets for the lab. For an example owner-approved monthly budget of USD 30, alert at 50%, 80% and 100% and enable forecast notification; choose your actual limits yourself. A budget alert is **not a hard cap** and charges can arrive late. Start with a separate bounded experiment, expiration/cleanup reminder, cost allocation tags and low quotas. Ensure billing access to the human owner and use Cost Explorer/Billing to verify actual charges. Use [AWS Pricing Calculator](https://calculator.aws/) for the chosen region, not estimates copied from an old README.
4. Review Service Quotas and supported EKS Kubernetes versions in the chosen region before planning. The current example pins a Kubernetes version; if it is unavailable or in extended support, update only after verifying compatible EKS add-ons, kubectl and chart. EKS, NAT, EC2, volumes, public IPv4, log ingestion, data transfer, KMS, RDS and MSK can incur costs. Avoid leaving the cluster on overnight by accident.
5. Install AWS CLI v2, Terraform (repo requires at least 1.10), kubectl (supported client/server skew), Helm, Docker and Git. Use Windows PowerShell or WSL; pick one shell/environment and keep credentials local. Use the repository toolchain/locks rather than installing random global dependencies.

PowerShell (examples from repository root):

```powershell
aws --version
terraform version
kubectl version --client
helm version
docker version
git --version

aws configure sso --profile coraium-lab
aws sso login --profile coraium-lab
$env:AWS_PROFILE = "coraium-lab"
$env:AWS_REGION = "eu-north-1"
aws sts get-caller-identity
aws configure list --profile coraium-lab
```

The SSO wizard asks for the portal start URL/issuer, Identity Center region (which may differ from workload region), assigned account/role, default workload region and profile name. Compare returned account/role with the sandbox assignment **locally** before any plan/apply. Do not copy identity output, SSO cache, keys, or login codes into GitHub, Cursor prompts or chat.

Read: [AWS CLI SSO](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html), [cost budget setup](https://docs.aws.amazon.com/cost-management/latest/userguide/create-cost-budget.html), [EKS IRSA](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html).

## 2. AWS service checklist — do not manually duplicate Terraform resources

| Service | Why Coraium needs it | When / who creates it |
| --- | --- | --- |
| IAM Identity Center / IAM / STS | Human SSO; short-lived workload access | Owner configures access first; Terraform creates narrowly trusted IRSA roles |
| AWS Budgets / Billing / Cost Explorer | Estimate, alerts, actual spend | Owner before provisioning |
| S3 | Terraform state/locking, raw/OCR artifacts, logs, backups | Existing Terraform foundation; native cloud object adapter in Phase 21 |
| ECR | Private immutable images | Existing foundation; extend repo list for BFF/other needed images in Phase 21 |
| KMS | Vault unseal, key ownership; appropriate encrypted storage | Foundation has Vault key; additional keys only as needed |
| VPC, subnets, route tables, NAT, security groups | Isolated private workload network, controlled egress | Existing cluster Terraform |
| EKS + EC2 managed node groups + EBS CSI | K8s runtime and encrypted block volumes | Existing cluster Terraform; complete cloud Helm overlay and storageClass first |
| CloudWatch | EKS audit/control-plane logs | Existing cluster config; OTel/Grafana remain main app observability |
| S3 gateway VPC endpoint / scoped policies | Private object storage access | Phase 21/23; verify actual route/policy, not just endpoint creation |
| Secrets via Vault + External Secrets Operator | App/DB/provider secret delivery and rotation | Install/configure only after identity and Helm overlay are implemented |
| RDS PostgreSQL | Durable run ledger, checkpoints, outbox, gateway metadata as designed | Optional separate Phase 23 data layer; not in current AWS profile |
| MSK | Managed Kafka event bus | Optional separate Phase 23; TLS/auth integration before apply |
| Bedrock | Optional independent managed model route | No need for first Workers AI proof; model access/credentials/region verified separately |
| ALB | Optional internal ingress/load balancing when justified | Not required for first Tunnel-to-private-service route; no public origin by default |

Keep Neo4j, Qdrant, Redis/Celery, Keycloak/external IdP, LiteLLM and OTel/LGTM as platform components rather than replacing them with provider-specific services. No need for ECS, Lambda, OpenSearch, SageMaker, a second gateway or a GPU instance in the initial lab. Do not subscribe to RDS/MSK or Bedrock simply because the target diagram shows them.

## 3. Terraform — plan first; apply only after approval

Read the existing [AWS Deployment Profile](../../app/infra/aws/README.md) and review all Terraform configuration at your checked-out commit. The current repository contains foundation/cluster roots but no verified AWS deploy. Commands below match the baseline file names; if Cursor changes them use its new reviewed runbook. Do not run `apply` merely to complete this preparation.

### 3.1 Foundation plan

Use a private working copy. Store plan files only in ignored local `tmp/`, with restricted access; plans and state may contain sensitive details. Start from the repo root.

```powershell
$RepoRoot = (git rev-parse --show-toplevel).Trim()
Set-Location $RepoRoot
$PlanDir = Join-Path $RepoRoot "tmp/cloud-lab"
New-Item -ItemType Directory -Force $PlanDir | Out-Null
$Foundation = "app/infra/aws/foundation"
$Cluster = "app/infra/aws/cluster"

# This assumes fresh local foundation state. Do NOT repeat bootstrap on an existing remote state.
terraform -chdir=$Foundation fmt -check -recursive
terraform -chdir=$Foundation init
terraform -chdir=$Foundation validate
terraform -chdir=$Foundation plan "-out=$PlanDir/foundation.tfplan" -var="region=eu-north-1"
terraform -chdir=$Foundation show "$PlanDir/foundation.tfplan"
```

Check expected S3 buckets, ECR repositories, KMS key, tags, account, environment and deletion protection. Existing ECR defaults include only kp-api and kp-frontend; Phase 21 must account for the BFF and any custom images before a full deployment. No unexpected public bucket, credential, destructive change, or expensive service. If foundation is already bootstrapped, initialize with its actual approved backend instead of recreating it.

### 3.2 Owner-approved foundation apply (later)

Run only after review/approval of the exact plan and estimated spend; do not use `-auto-approve`. Applying existing foundation creates billable resources. If credentials or policy are missing, stop and document the blocker.

```powershell
terraform -chdir=$Foundation apply "$PlanDir/foundation.tfplan"
terraform -chdir=$Foundation output
```

For a new foundation, copy `app/infra/aws/backend.hcl.example` to `backend.hcl` and set `bucket` to the actual `terraform_state_bucket` output and `region` to the selected region. Copy `foundation/backend.tf.example` to `foundation/backend.tf` only after successful first apply. Verify ignored files; migrate local state to S3 using the existing S3 lockfile configuration:

```powershell
terraform -chdir=$Foundation init -migrate-state -backend-config=../backend.hcl
terraform -chdir=$Foundation state list
```

Verify remote state, bucket access controls, encryption, versioning and lock. Do not hand-edit state or commit `backend.hcl`, `backend.tf`, `*.tfvars`, state or plans. Protect any local state backup after migration.

### 3.3 EKS lab plan (after foundation and Phase 21 overlay readiness)

Copy `app/infra/aws/cluster/terraform.tfvars.example` to ignored `terraform.tfvars`. Choose the actual known admin public IP/CIDR (do not use the example TEST-NET address or 0.0.0.0/0). Existing config uses a specific public API IP plus private workload subnets; private admin access is the stricter target. Set `ollama_node_count = 0` for the first MOCK lab; choose actual node capacity and supported Kubernetes version after checking current EKS versions/quotas. Keep project/environment/region consistent with foundation. Never assume a real IP from chat location.

```powershell
terraform -chdir=$Cluster fmt -check -recursive
terraform -chdir=$Cluster init -backend-config=../backend.hcl
terraform -chdir=$Cluster validate
terraform -chdir=$Cluster plan "-out=$PlanDir/cluster.tfplan"
terraform -chdir=$Cluster show "$PlanDir/cluster.tfplan"
```

Review cluster control-plane price, node count, NAT, disks, log retention, permissions, network, expiration and cleanup budget. No inference GPU, RDS or MSK for this first lab. Record the approved plan and duration privately.

Only after Phase 21 cloud Helm values, workload identity/object adapter, OIDC, private network smoke scripts, image references and actual budget approval are ready:

```powershell
terraform -chdir=$Cluster apply "$PlanDir/cluster.tfplan"
terraform -chdir=$Cluster output
terraform -chdir=$Cluster output -raw kubeconfig_command
```

Run the printed kubeconfig command only after inspecting its region/cluster. Verify `kubectl config current-context`, `kubectl get nodes`, namespaces and storage class. Build/push approved images with short-lived registry login and deploy the reviewed Helm cloud profile from Phase 21. **Do not substitute desktop values or demo passwords** or deploy the default chart publicly. The exact Helm install command/secret refs will come from the implemented profile, not invented here.

Expected proofs: same application digest on selected Kubernetes, private endpoints, OIDC login and role denials, S3 upload/download via IRSA with no static key or local fallback, observed denied cross-role bucket access, ACL evidence, logs/traces and documented cleanup.

### 3.4 Cleanup after the experiment

- Stop new runs and public routes; remove approved Worker routes/Tunnel and Helm addons/workloads per deployment runbook; remove load balancers/controllers in dependency order and preserve required backups/Vault recovery material. Review K8s PV reclaim policy and what you intend to retain.
- Make and inspect a **destroy plan for the disposable cluster only**, using the same profile/state/region. Confirm exact resources and retained volumes before execution. Never use blanket destroy or delete retained foundation buckets/KMS to save time. A sample workflow is `terraform -chdir=$Cluster plan -destroy "-out=$PlanDir/cluster-destroy.tfplan"`, review locally with `show`, and apply that specific saved plan only after owner approval.
- Check AWS console/CLI for orphaned load balancers, EBS volumes/snapshots, elastic IPs, NAT gateways, EKS/EC2, RDS/MSK if later added, log groups, retained S3/ECR/KMS. Review Billing after delays. Record retained resources and continuing costs. Sign out of CLI when finished. Do not remove deletion protection from state/backup resources casually.

## 4. Prepare Cloudflare Workers AI (inference)

Cloudflare Workers (edge code) and Workers AI (managed models) are different products. We need an account and **scoped inference token**, not an always-on custom Worker for inference. In the target, application calls go through internal LiteLLM; no public browser-to-model route.

### 4.1 Dashboard setup (can prepare now)

1. Log in to [Cloudflare Dashboard](https://dash.cloudflare.com/). Enable MFA, use your own account and a controlled test domain if later using Edge. Do not change production DNS. A domain is not required for the Workers AI REST API.
2. Open **Workers AI**, review pricing/quotas, model catalog and supported chat/tool/streaming capabilities for your account. Choose a low-cost, non-deprecated compatible text generation model for a single synthetic smoke. As of 2026-12-03, Workers Free includes 10,000 shared Neurons/day for eligible models; the quota resets at 00:00 UTC, exhausted Free requests fail, and some frontier models require paid billing. Stay on Free for this initial lab and check live account availability/limits. Do not enable paid billing without explicit owner approval.
3. In Workers AI select **Use REST API** → **Create a Workers AI API Token**. Review the prefilled permissions; limit it to the intended account and only inference permission, short expiry if possible. Avoid the Global API Key, broad account admin scopes, and reusing a token that edits DNS/Tunnel/Worker. Copy Account ID separately. Store token privately (password manager, then Vault/ESO secret in deployed environment). Do not paste it into source, Cursor or chat.
4. Use clear names such as `coraium-lab-workers-ai` and a separate deploy/edge credential. Track token expiry and revoke/rotate on cleanup.

Official guides: [Workers AI REST quickstart](https://developers.cloudflare.com/workers-ai/get-started/rest-api/), [OpenAI-compatible APIs](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/), [pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/).

### 4.2 Single optional provider smoke (owner runs only after approving usage)

A single synthetic test confirms account/token/model availability. It does **not** prove Coraium, LiteLLM, agent authorization or security. The example selects [GLM-4.7-Flash](https://developers.cloudflare.com/workers-ai/models/glm-4.7-flash/), an eligible multilingual model with documented function calling. [Gemma 4](https://developers.cloudflare.com/workers-ai/models/gemma-4-26b-a4b-it/) and [Granite 4 Micro](https://developers.cloudflare.com/workers-ai/models/granite-4.0-h-micro/) are alternatives. Check the current model catalog, retirement status and Free eligibility before use; older Llama 3.1 and Qwen3 30B variants are deprecated. Select an explicitly approved alternate alias only if needed. Use PowerShell 7.2+ locally so masked input is available. Keep tokens out of CLI history, files, captured logs and screenshots.

```powershell
$AccountId = Read-Host "Cloudflare Account ID"
$Token = Read-Host -MaskInput "Scoped Workers AI token"
$Model = "@cf/zai-org/glm-4.7-flash"  # verify Free eligibility and availability
$Url = "https://api.cloudflare.com/client/v4/accounts/$AccountId/ai/v1/chat/completions"
$Body = @{
  model = $Model
  messages = @(@{role="user"; content="Reply with one short sentence about a fictional grocery item."})
  max_tokens = 32
  stream = $false
} | ConvertTo-Json -Depth 6

try {
    $Response = Invoke-RestMethod -Uri $Url -Method Post `
        -Headers @{Authorization="Bearer $Token"} `
        -ContentType "application/json" -Body $Body -TimeoutSec 30
    $Response.choices[0].message.content
    # Inspect usage if returned; do not print raw headers, token or account details.
} finally {
    Remove-Variable Token -ErrorAction SilentlyContinue
}
```

Expected: a successful answer and usage metadata where supported. On 401/403 check scoped token/account/model access, on 429 review quota, on unsupported model/parameters consult the catalog. No broadening permissions or retry storm. Keep exactly one approved bounded test. Validate billing; revoke temporary token if no longer needed. Do not call with private documents, actual product database, medical data or real users' prompt.

### 4.3 Connect to Coraium only after Phase 22

Cursor adds a reviewed pinned LiteLLM proxy and a new approved provider alias such as `chat-cloudflare-public`. Pass the Cloudflare token and account-specific endpoint through secret management to **gateway only**. Native LiteLLM Cloudflare support exists but exact pinned adapter/model parameters must be verified; OpenAI-compatible endpoint is the fallback integration design, not an automatic model fallback. Use gateway runtime key (not master/admin key) scoped to allowed aliases. Keep the existing direct profile and local gateway unchanged by default.

Confirm with a synthetic admitted agent call: authorized class/alias → LiteLLM → Workers AI → response; inspect sanitized trace and usage. Then deny external route with closed mode, unauthorized alias, unknown/secret class and provider outage; observe zero prohibited outbound calls/no other provider fallback. If any deny test fails, disable managed route. No actual provider call from browser or through a new edge bypass. Bedrock/Vertex are optional later and disabled without separately approved evidence.

## 5. Prepare Cloudflare edge Worker + Tunnel (after Phase 22 code)

The Worker is optional thin traffic routing/security, not the LLM orchestrator. There is no need to build a new autonomous agent stack on Cloudflare. Workers AI inference uses the separate API above.

1. Choose a **test** hostname in a domain you own (e.g. `lab.<your-domain>`; placeholders only). Verify domain and DNS ownership in dashboard. Do not move the production zone or use a domain you do not own. Plan a separate authenticated origin hostname/service route to avoid Worker recursion.
2. In Cloudflare Zero Trust / Networks, create a tunnel for the sandbox **only after EKS is ready and owner approves**. Follow the [Kubernetes guide](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/deployment-guides/kubernetes/). Use the same tunnel with two connector replicas. Configure its private K8s service/ingress target; secure the origin against direct public bypass (network policy, origin/service authentication, Access where appropriate). Tunnel is outbound; no public Kubernetes service opening. Confirm no extra unrestricted origin hostname and no interception of valid OIDC callbacks.
3. Store the connector credential in Vault/ESO/K8s protected secret, not Git. Restrict its egress and allowed origin. Verify replica loss and SSE reconnection; Cloudflare tunnel is not a cache or persistent agent state store.
4. Cursor will add a pinned Wrangler TypeScript project. In its reviewed repo directory, install with `npm ci`, run its typecheck/test and `npx wrangler --version`; use `npx wrangler dev` with local/mocked origin. For owner-approved deploy, `npx wrangler login` and `npx wrangler whoami`, verify account, config/env/routes, then use `npx wrangler deploy --env lab` **only if** the implementation defines that env. Use appropriate Worker secret command/dashboard for any edge service credentials. Never embed raw secrets in Wrangler config. Manage deploy scopes separately from inference token.
5. Attach the Worker to only the approved lab route, configure TLS and applicable WAF/rate limits after checking plan features, cache hashed public assets only, bypass API/session/upload/SSE, confirm cookies/OIDC redirect, deny spoofed headers and direct origin access. Expose no Neo4j/Qdrant/Postgres/Kafka/LiteLLM admin port. Do not send real customer traffic.

[Workers CLI guide](https://developers.cloudflare.com/workers/get-started/guide/) · [Worker secrets](https://developers.cloudflare.com/workers/configuration/secrets/) · [Tunnel availability](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/tunnel-availability/).

## 6. GCP preparation (later, not on the critical path)

After the AWS local and cloud profile works, prepare a separate GCP sandbox project, billing/budget alerts, region/quota review, `gcloud` CLI and short-lived user/workload identity. Phase 21 will supply provider-specific Terraform GKE/VPC/GCS/Artifact Registry configuration, Workload Identity Federation and common Helm mapping. Do not manually create a GKE cluster yet. Use Cloud Storage ADC rather than service-account JSON keys. Cloud SQL, managed Kafka and Vertex are separately evaluated; no simultaneous EKS+GKE lab is needed. A rendered GKE profile is not runtime proof.

[Workload Identity Federation for GKE](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/workload-identity) · [Cloud Storage authentication](https://docs.cloud.google.com/storage/docs/authentication).

## 7. Owner's decision checklist

- [ ] Dedicated AWS sandbox, MFA, short-lived profile and region/quotas confirmed.
- [ ] Cost estimate, alert thresholds, exact lab duration/teardown and retained resource budget approved.
- [ ] Foundation/cluster plans reviewed, Phase 21 cloud chart and native object-store tests green before EKS apply.
- [ ] Cloudflare account and synthetic Workers AI model selected; scoped token stored securely, explicit usage limit approved.
- [ ] Private AWS deployment and closed regression confirmed before public edge or external model route.
- [ ] Separate test domain/tunnel/worker route reviewed; no sensitive data, no bypass.
- [ ] Authorized Workers AI platform call + negative route policy tests observed.
- [ ] RDS/MSK lab, HA, Bedrock, GKE deployment and release approved individually only when needed.
- [ ] Evidence sanitized, cleanup verified and actual billing reviewed.

An absent account, provider quota, approved budget, domain, credentials, or verified integration is a blocker for the corresponding live gate, not a reason to fake a success or weaken security.
