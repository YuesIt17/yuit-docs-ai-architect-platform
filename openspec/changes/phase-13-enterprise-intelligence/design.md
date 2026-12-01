# Design

`enterprise-evidence-reviewer` is `deterministic`. Tools are `lookup_supplier_product` and `compare_policy_versions`. A stale requested version does not create a run. The ledger outcome stays `evidence_grounded: false`. The product JSON carries `catalog_grounded`.
