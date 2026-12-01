"""Phase 12 negatives. Denial of an unsupported tenant is not isolation."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import time
from pathlib import Path

import jwt
import pytest

from evals.feedback.redact import RedactionError, redact_spans_to_candidate
from kp.interop import AUD_MCP, SERVICE_API
from kp.interop.delegation import DelegationError, verify_delegation
from tests.phase8_support import SIGNING_KEY

BACKEND = Path(__file__).resolve().parents[1]


def test_unsupported_tenant_context_is_denied_and_not_isolated():
    token = jwt.encode(
        {
            "iss": "kp-interop",
            "aud": AUD_MCP,
            "sub": "u-mgr",
            "role": "category_manager",
            "scope": "knowledge.read",
            "svc": SERVICE_API,
            "tenant": "synthetic-tenant",
            "iat": int(time.time()),
            "exp": int(time.time()) + 60,
            "jti": "phase12-tenant",
        },
        SIGNING_KEY,
        algorithm="HS256",
    )
    with pytest.raises(DelegationError) as denied:
        verify_delegation(token, audience=AUD_MCP, key=SIGNING_KEY, consume=False)
    assert denied.value.reason == "unsupported_tenant"


def test_secret_marker_is_redacted_from_a_candidate():
    with pytest.raises(RedactionError):
        redact_spans_to_candidate(
            [{"name": "agent", "attrs": {"outcome": "sk-live-marker", "mode": "MOCK"}}],
            fixture_ref="supplier.policy_change.readonly",
            mode="MOCK",
        )


def test_streaming_smoke_shape_and_stopped_consumer_recovery():
    script = BACKEND / "scripts" / "load_smoke.py"
    spec = importlib.util.spec_from_file_location("load_smoke_phase12", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    measured = module.run_streaming_samples(8)
    assert measured["samples"] == 8
    assert measured["errors"] == 0
    assert measured["stopped_consumer_unread"] is True
    assert measured["recovered"] is True
    assert measured["model"].startswith("MOCK")
    assert set(measured["lag_ms"]) >= {"p50", "p95", "p99"}


def _uv_executable() -> Path:
    """CI installs uv on PATH. A local Windows venv keeps it under Scripts."""
    found = shutil.which("uv")
    if found:
        return Path(found)
    for candidate in (
        BACKEND / ".venv" / "Scripts" / "uv.exe",
        BACKEND / ".venv" / "bin" / "uv",
    ):
        if candidate.is_file():
            return candidate
    pytest.fail("uv is not on PATH and not in the backend virtualenv")


def test_lockfile_check_is_clean_and_processors_are_absent():
    checked = subprocess.run(
        [str(_uv_executable()), "lock", "--check"],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        check=False,
    )
    assert checked.returncode == 0, checked.stderr
    text = (BACKEND / "pyproject.toml").read_text(encoding="utf-8").lower()
    lock = (BACKEND / "uv.lock").read_text(encoding="utf-8").lower()
    assert "aiokafka" in lock
    for name in ("debezium", "apicurio", "flink", "strimzi"):
        assert name not in text
        assert name not in lock
