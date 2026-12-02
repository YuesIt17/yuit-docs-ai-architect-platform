---
name: kubernetes-helm
description: >-
  Reviews the existing Coraium Helm chart and the k8s hardening notes. Use when
  editing the chart or answering a deployment question. Do not install the chart
  or apply a cluster change.
paths:
  - "app/infra/helm/**"
  - "docs/infra/k8s/**"
---

# Kubernetes and Helm

Chart: `app/infra/helm/knowledge-platform/`. Hardening notes: `docs/infra/k8s/k8s-hardening.md`. ADR-020 defers Strimzi. Phase 12 rendered the template and did not install it. NetworkPolicy enforcement on Docker Desktop is documented as not enforced by that CNI.

## Procedure

1. Read the chart value you intend to change and the hardening doc section that mentions it.
2. If Helm security settings change, `AGENTS.md` requires `tests/architecture` and an update to the hardening doc.
3. Diagram drift: changing the chart can fail the diagrams workflow. Follow `docs/infra/diagrams/DIAGRAMS.md`.

## Stop

No `helm install`, no `kubectl apply`, no cluster credentials. Template rendering needs human approval when it needs a cluster or a network.
