# Design: Phase 11

`PolicyChangeTrigger.consider` reads the Phase 9 head, the projection version, and the supplier link. It calls `RunService.create` only for `svc-adk-reviewer` / `category_manager`.

`RunWorker._execute_readonly` rechecks the kill switch, the alias, admission, the budget, the causal depth, and `can_access` against the current head. Success does not pass a side effect.

The new ledger transition is `running -> succeeded` for this action only.
