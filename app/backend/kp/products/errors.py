"""Product errors. Domain separation is not a tenant boundary."""


class UnsupportedTenant(ValueError):
    """The platform does not accept a tenant id. Roles are not tenants."""

    code = "unsupported_tenant"


class AccessDenied(PermissionError):
    code = "denied"


class StaleEvidence(ValueError):
    code = "stale"


class NotApproved(PermissionError):
    code = "not_approved"


class IsolationNotProven(RuntimeError):
    """A container was not shown to be a sandbox. Patch text stays manual."""

    code = "NOT_IMPLEMENTED"


def reject_tenant(tenant_id: str | None) -> None:
    if tenant_id:
        raise UnsupportedTenant("tenant context is not enforced and is rejected")
