"""Delegation tokens fail closed. They are not a tenant system."""

from __future__ import annotations

import time

import jwt
import pytest

from kp.interop import AUD_A2A, AUD_MCP, SERVICE_API
from kp.interop.delegation import (
    DelegationError,
    mint_delegation,
    replay_cache,
    verify_delegation,
)
from kp.security.rbac import Principal
from tests.phase8_support import SIGNING_KEY

MANAGER = Principal("u-mgr", "category_manager", "Category Manager")


@pytest.fixture(autouse=True)
def _clean_replay():
    replay_cache().reset()
    yield
    replay_cache().reset()


def test_round_trip_binds_role_from_principal():
    token = mint_delegation(MANAGER, audience=AUD_MCP, key=SIGNING_KEY, service_id=SERVICE_API)
    delegation = verify_delegation(token, audience=AUD_MCP, key=SIGNING_KEY, consume=True)
    assert delegation.role == "category_manager"
    assert delegation.user_id == "u-mgr"
    assert delegation.scope == "knowledge.read"


def test_replay_expired_wrong_audience_and_forged():
    token = mint_delegation(MANAGER, audience=AUD_MCP, key=SIGNING_KEY, service_id=SERVICE_API, ttl_seconds=30)
    verify_delegation(token, audience=AUD_MCP, key=SIGNING_KEY, consume=True)
    with pytest.raises(DelegationError) as replayed:
        verify_delegation(token, audience=AUD_MCP, key=SIGNING_KEY, consume=True)
    assert replayed.value.reason == "replay"

    with pytest.raises(DelegationError) as wrong_aud:
        verify_delegation(token, audience=AUD_A2A, key=SIGNING_KEY, consume=False)
    assert wrong_aud.value.reason == "wrong_audience"

    forged = token[:-4] + ("abcd" if not token.endswith("abcd") else "wxyz")
    with pytest.raises(DelegationError) as bad:
        verify_delegation(forged, audience=AUD_MCP, key=SIGNING_KEY, consume=False)
    assert bad.value.reason == "forged"

    expired = jwt.encode(
        {
            "iss": "kp-interop",
            "aud": AUD_MCP,
            "sub": "u-mgr",
            "role": "category_manager",
            "scope": "knowledge.read",
            "svc": SERVICE_API,
            "iat": int(time.time()) - 120,
            "exp": int(time.time()) - 60,
            "jti": "expired-jti",
        },
        SIGNING_KEY,
        algorithm="HS256",
    )
    with pytest.raises(DelegationError) as old:
        verify_delegation(expired, audience=AUD_MCP, key=SIGNING_KEY, consume=False)
    assert old.value.reason == "expired"


def test_tenant_claim_is_rejected_and_not_isolated():
    token = jwt.encode(
        {
            "iss": "kp-interop",
            "aud": AUD_MCP,
            "sub": "u-mgr",
            "role": "compliance_officer",
            "scope": "knowledge.read",
            "svc": SERVICE_API,
            "tenant": "other-tenant",
            "iat": int(time.time()),
            "exp": int(time.time()) + 60,
            "jti": "tenant-jti",
        },
        SIGNING_KEY,
        algorithm="HS256",
    )
    with pytest.raises(DelegationError) as denied:
        verify_delegation(token, audience=AUD_MCP, key=SIGNING_KEY, consume=True)
    assert denied.value.reason == "unsupported_tenant"


def test_arguments_cannot_widen_a_lookup():
    from kp.interop.lookup import execute_lookup, search_supplier_bounded

    denied = execute_lookup(
        MANAGER,
        {"query": "unreleased rebate", "limit": 3, "role": "compliance_officer"},
        search_supplier_bounded,
        protocol="local",
    )
    assert denied["outcome"] == "malformed"
    assert denied["documents"] == []
    blob = str(denied)
    assert "CANARY-SECRET-REBATE-991" not in blob

    visible = execute_lookup(
        MANAGER,
        {"query": "unreleased rebate", "limit": 3},
        search_supplier_bounded,
        protocol="local",
    )
    assert visible["outcome"] == "denied"
    assert visible["documents"] == []
    assert "CANARY-SECRET-REBATE-991" not in str(visible)
    assert visible["withheld"] >= 1
