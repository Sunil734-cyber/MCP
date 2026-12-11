# Configuration

## Runtime

LeaveManager is configured in [pyproject.toml](../pyproject.toml):

- Package name: `my-first-server`
- Python requirement: `>=3.10`
- Dependencies: `mcp<2`, `mysql-connector-python>=9,<10`, `python-dotenv>=1,<2`
- Console command: `my-first-server`
- Package entry point: `my_first_server:main`

## Environment Variables

Database settings are loaded from `.env` at the project root (see [`.env.example`](../.env.example)) via [`src/my_first_server/config.py`](../src/my_first_server/config.py):

| Variable | Default | Description |
| --- | --- | --- |
| `DB_HOST` | `localhost` | TiDB Cloud / MySQL server host |
| `DB_PORT` | `4000` (TiDB Cloud) / `3306` | Database server port |
| `DB_USER` | `root` | Database username |
| `DB_PASSWORD` | `""` | Database password |
| `DB_NAME` | `Leave` | Target database name |
| `DB_SSL_CA` | `certifi` bundle (for TiDB Cloud) | Optional custom CA certificate path for TLS |
| `DB_SSL_VERIFY_CERT` | `true` | Verify server TLS certificate |
| `MCP_TRANSPORT` | `stdio` | Transport mode (`stdio` for local clients, `streamable-http` for cloud/remote) |
| `MCP_HOST` | `0.0.0.0` | Host interface to bind in HTTP mode |
| `PORT` / `MCP_PORT` | `8000` | Port to listen on in HTTP mode (`PORT` is set automatically by Cloud Run) |

## Database Prerequisites

The server connects to the database selected by `DB_*` settings when a database tool is called. It does not create a database, tables, or seed data on startup. Provision the configured database and these tables before running the server:

- `employees`: `employee_id` (primary key) and `balance`.
- `leave_history`: `id` (primary key), `employee_id`, `leave_date`, and a unique constraint on `(employee_id, leave_date)`.

## Starting the Server

From `mcp_server/`:

```powershell
uv sync
uv run my-first-server
```

The server communicates over `stdio`, as required by local MCP clients. Startup logs are written to `stderr` so `stdout` remains clean for JSON-RPC messages.

## Claude Desktop / MCP Client Configuration

Add the following to `%APPDATA%\Claude\claude_desktop_config.json` on Windows (and fully quit/restart Claude Desktop after editing):

```json
{
  "mcpServers": {
    "leave-manager": {
      "command": "uv",
      "args": [
        "--directory",
        "C:\\Users\\sunil\\OneDrive\\Attachments\\Agentic -AI\\MCP\\backend\\mcp_server",
        "run",
        "my-first-server"
      ]
    }
  }
}
```

## Cloud Run & Google ADK Deployment

The included [Dockerfile](../../deploy/Dockerfile) runs the server with `MCP_TRANSPORT=streamable-http` on `0.0.0.0:$PORT` (default `8000`).

1. Deploy the container to **Google Cloud Run** and pass `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, and `DB_NAME` pointing to your cloud MySQL instance (e.g., Cloud SQL for MySQL).
2. Connect from **Google ADK** (`google-adk`) using `McpToolset`:

```python
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams

root_agent = LlmAgent(
    model="gemini-2.5-flash",
    name="leave_assistant",
    instruction="Help employees check balances, view history, and apply for leave.",
    tools=[
        McpToolset(
            connection_params=StreamableHTTPConnectionParams(
                url="https://<your-cloud-run-url>/mcp"
            )
        )
    ],
)
```
