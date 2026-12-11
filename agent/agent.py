import os

from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from mcp.client.stdio import get_default_environment

from .skills_loader import list_skills, load_skill

# The MCP stdio client only inherits a small whitelist of environment variables
# (PATH, HOME, ...), so the TiDB credentials must be forwarded explicitly.
# Passing `env` replaces the default environment, so start from it and layer the
# DB_* variables (set as Cloud Run env vars, or loaded from .env locally).
_mcp_env = get_default_environment()
_mcp_env.update({key: value for key, value in os.environ.items() if key.startswith("DB_")})
# Force the subprocess to speak stdio regardless of any inherited transport setting.
_mcp_env["MCP_TRANSPORT"] = "stdio"

root_agent = LlmAgent(
    model=os.getenv("AGENT_MODEL", "gemini-flash-latest"),
    name="leave_manager_agent",
    instruction=(
        "You are the Leave Manager assistant. Before answering, call list_skills() "
        "to see the available skills, then call load_skill(name) for the relevant one "
        "and follow its instructions. Use the leave_management skill for balances, "
        "applications, and history, and the employee_directory skill for listing "
        "employees. Skills marked as placeholders are not available yet - say so politely."
    ),
    tools=[
        list_skills,
        load_skill,
        McpToolset(
            connection_params=StdioConnectionParams(
                server_params=StdioServerParameters(
                    # `my-first-server` is the console script installed by the
                    # MCP server package; it is on PATH both locally (venv) and
                    # in the container.
                    command=os.getenv("MCP_SERVER_COMMAND", "my-first-server"),
                    args=[],
                    env=_mcp_env,
                ),
            ),
        ),
    ],
)
