"""Errors for the platform run ledger. HTTP handlers map `code` to a stable detail."""

from __future__ import annotations


class RunError(Exception):
    """Base class for expected run-ledger failures."""

    code = "run_error"
    http_status = 409

    def __init__(self, code: str | None = None):
        self.code = code or type(self).code
        super().__init__(self.code)


class InvalidRequest(RunError):
    code = "invalid_request"
    http_status = 422


class UnsupportedAction(RunError):
    code = "action_not_supported"
    http_status = 422


class IdempotencyConflict(RunError):
    code = "idempotency_conflict"
    http_status = 409


class VersionConflict(RunError):
    code = "stale_version"
    http_status = 409


class LeaseLost(RunError):
    code = "lease_lost"
    http_status = 409


class IllegalTransition(RunError):
    code = "illegal_transition"
    http_status = 409


class ApprovalDenied(RunError):
    code = "approval_denied"
    http_status = 403


class StaleDigest(RunError):
    code = "stale_digest"
    http_status = 409


class ReplayedDecision(RunError):
    code = "replayed_decision"
    http_status = 409


class ApprovalExpired(RunError):
    code = "approval_expired"
    http_status = 409


class SideEffectExists(RunError):
    code = "side_effect_exists"
    http_status = 409


class RunHidden(RunError):
    """The caller must not learn whether another principal's run exists."""

    code = "not_found"
    http_status = 404


class RunMissing(RunError):
    code = "not_found"
    http_status = 404


class RunStoreUnavailable(RunError):
    code = "run_store_unavailable"
    http_status = 503


class GatewayUnavailable(RunError):
    """The optional gateway probe failed. This is not a grounded answer."""

    code = "gateway_unavailable"
    http_status = 503


class WorkerCrashed(Exception):
    """Test hook: the worker stopped at a named point around a commit."""

    def __init__(self, point: str):
        self.point = point
        super().__init__(point)
