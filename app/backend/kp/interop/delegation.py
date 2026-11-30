"""Demo delegation tokens for MCP and A2A.

The token is the only authority a remote service accepts. Tool arguments and
caller-supplied headers other than this bearer are not roles. HS256 with a
process key is a local demo mechanism: it is not a production identity provider,
the replay cache is process-local, and an empty tenant claim is rejected rather
than treated as isolation.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass

import jwt

from kp.interop import (
    AUD_A2A,
    AUD_ADK,
    AUD_MCP,
    SCOPE_EVIDENCE,
    SCOPE_KNOWLEDGE,
    SCOPE_REVIEW,
    SERVICE_ADK,
    SERVICE_API,
)
from kp.security.rbac import ROLE_CLEARANCE, Principal

ISSUER = "kp-interop"
ALGORITHM = "HS256"
LEEWAY_SECONDS = 5
_MAX_REPLAY = 4096

AUDIENCE_SCOPE = {
    AUD_MCP: SCOPE_KNOWLEDGE,
    AUD_A2A: SCOPE_EVIDENCE,
    AUD_ADK: SCOPE_REVIEW,
}
CALLER_SERVICES = frozenset({SERVICE_API, SERVICE_ADK})


class DelegationError(Exception):
    """Authentication failed. `reason` is a stable code, never token contents."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True)
class Delegation:
    user_id: str
    role: str
    audience: str
    scope: str
    jti: str
    service_id: str

    def principal(self) -> Principal:
        return Principal(user_id=self.user_id, role=self.role, name="")


class ReplayCache:
    """Remember `jti` until expiry. A second use is a replay, not a retry."""

    def __init__(self) -> None:
        self._seen: dict[str, float] = {}
        self._lock = threading.Lock()

    def consume(self, jti: str, expires_at: float) -> bool:
        now = time.time()
        with self._lock:
            expired = [key for key, exp in self._seen.items() if exp <= now]
            for key in expired:
                del self._seen[key]
            if jti in self._seen:
                return False
            if len(self._seen) >= _MAX_REPLAY:
                oldest = min(self._seen, key=self._seen.get)
                del self._seen[oldest]
            self._seen[jti] = expires_at
            return True

    def reset(self) -> None:
        with self._lock:
            self._seen.clear()


_REPLAY = ReplayCache()


def replay_cache() -> ReplayCache:
    return _REPLAY


def mint_delegation(
    principal: Principal,
    *,
    audience: str,
    key: str,
    service_id: str,
    ttl_seconds: int = 60,
) -> str:
    """Sign a short-lived token. Role comes from `principal`, never from the caller body."""
    if audience not in AUDIENCE_SCOPE:
        raise DelegationError("wrong_audience")
    if principal.role not in ROLE_CLEARANCE:
        raise DelegationError("bad_role")
    if service_id not in CALLER_SERVICES:
        raise DelegationError("bad_service")
    if len(key) < 16:
        raise DelegationError("unconfigured")
    now = int(time.time())
    payload = {
        "iss": ISSUER,
        "aud": audience,
        "sub": principal.user_id,
        "role": principal.role,
        "scope": AUDIENCE_SCOPE[audience],
        "svc": service_id,
        "iat": now,
        "exp": now + int(ttl_seconds),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, key, algorithm=ALGORITHM, headers={"kid": "demo-interop-1", "typ": "JWT"})


def verify_delegation(
    token: str,
    *,
    audience: str,
    key: str,
    consume: bool,
) -> Delegation:
    """Validate signature, issuer, audience, expiry, scope, and optional replay.

    A `tenant` claim is unsupported. The token is rejected. No partition is implied.
    """
    if not key or len(key) < 16:
        raise DelegationError("unconfigured")
    if not token or token.count(".") != 2:
        raise DelegationError("forged")
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as exc:
        raise DelegationError("forged") from exc
    if header.get("alg") != ALGORITHM:
        raise DelegationError("forged")
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=[ALGORITHM],
            audience=audience,
            issuer=ISSUER,
            leeway=LEEWAY_SECONDS,
            options={"require": ["exp", "iat", "iss", "aud", "sub", "jti", "role", "scope", "svc"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise DelegationError("expired") from exc
    except jwt.InvalidAudienceError as exc:
        raise DelegationError("wrong_audience") from exc
    except jwt.InvalidIssuerError as exc:
        raise DelegationError("forged") from exc
    except jwt.PyJWTError as exc:
        raise DelegationError("forged") from exc
    if claims.get("tenant"):
        raise DelegationError("unsupported_tenant")
    role = str(claims.get("role") or "")
    if role not in ROLE_CLEARANCE:
        raise DelegationError("bad_role")
    if str(claims.get("scope") or "") != AUDIENCE_SCOPE.get(audience, ""):
        raise DelegationError("scope")
    service_id = str(claims.get("svc") or "")
    if service_id not in CALLER_SERVICES:
        raise DelegationError("bad_service")
    jti = str(claims["jti"])
    if consume and not _REPLAY.consume(jti, float(claims["exp"])):
        raise DelegationError("replay")
    return Delegation(
        user_id=str(claims["sub"])[:128],
        role=role,
        audience=audience,
        scope=str(claims["scope"]),
        jti=jti,
        service_id=service_id,
    )


def bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise DelegationError("missing")
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        raise DelegationError("missing")
    return value.strip()
