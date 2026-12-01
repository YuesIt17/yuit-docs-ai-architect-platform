"""Chat entry for the enterprise evidence reviewer. The class is a marker."""

from __future__ import annotations

from kp.agents.registry import APPROVED_ENTERPRISE_ENTRYPOINT
from kp.agents.runtime import RuntimeTurn
from kp.products.enterprise.catalog import CURRENT_POLICY_VERSION, PRODUCT, SUPPLIER_ID
from kp.products.enterprise.workspace import EnterpriseWorkspace
from kp.runs.models import ENTERPRISE_AGENT_ID


class EnterpriseEvidenceAgent:
    entrypoint = APPROVED_ENTERPRISE_ENTRYPOINT


def run_enterprise(turn: RuntimeTurn) -> dict:
    from kp.deps import get_container

    declared = {tool.id for tool in turn.manifest.spec.tools}
    if declared != {"lookup_supplier_product", "compare_policy_versions"}:
        from kp.agents.registry import AgentPolicyDeniedError

        raise AgentPolicyDeniedError(turn.manifest.metadata.id, "disallowed_tool")
    version = CURRENT_POLICY_VERSION
    if "version 1" in turn.message.casefold() or "v1" in turn.message.casefold():
        version = 1
    key = f"ent-{turn.principal.user_id[-4:]}-oat-v{version}"
    key = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in key)
    if len(key) < 8:
        key = f"entreport-v{version}"
    report = EnterpriseWorkspace(get_container().run_service).report(
        turn.principal,
        supplier_id=SUPPLIER_ID,
        sku=PRODUCT.sku,
        policy_version=version,
        idempotency_key=key[:128],
        request_id=turn.request_id,
    )
    lines = [f"Status: {report['status']}. {report['notice']}"]
    for finding in report.get("findings") or []:
        lines.append(f"{finding['rule_id']} {finding['outcome']}: {finding['detail']}")
    return {
        "answer": " ".join(lines)[:2000],
        "citations": [
            {key: value for key, value in item.items() if key != "version"}
            for item in report.get("citations") or []
        ],
        "acl_decision": "allow" if report["status"] != "unavailable" else "deny",
        "degraded": False,
        "model_uri": "deterministic://enterprise-evidence",
        "tokens_in": 0,
        "tokens_out": 0,
        "agent_id": ENTERPRISE_AGENT_ID,
    }
