"""Optional MCP and A2A adapters. Local agent execution does not import them."""

SERVICE_API = "svc-kp-api"
SERVICE_MCP = "svc-mcp-knowledge"
SERVICE_ADK = "svc-adk-reviewer"
SERVICE_LANGGRAPH = "svc-langgraph-retail"

AUD_MCP = "mcp-knowledge"
AUD_A2A = "a2a-retail"
AUD_ADK = "adk-reviewer"

SCOPE_KNOWLEDGE = "knowledge.read"
SCOPE_EVIDENCE = "supplier.evidence.read"
SCOPE_REVIEW = "supplier.review"

# The knowledge tool is the engineering-policy lookup. It is not wider than the reviewer.
TOOL_ROLES = frozenset({"category_manager", "compliance_officer"})
