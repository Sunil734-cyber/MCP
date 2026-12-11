# LeaveManager — MCP Server + Google ADK Agent

LeaveManager is an agentic leave-management system. It combines a
[Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server built with
**FastMCP**, a **Google ADK** agent that drives those MCP tools in natural language,
and a small web UI. Leave balances and history live in **TiDB Cloud** (MySQL-compatible).

## What this project is

The project ships three pieces that work together:

1. **MCP server** (`src/my_first_server/`) — exposes leave-management **tools** and a
   **resource** over MCP, backed by TiDB. It can run over `stdio` (local MCP clients) or
   `streamable-http` (remote/cloud clients).
2. **ADK agent** (`agent/`) — a Google ADK `LlmAgent` that connects to the MCP server
   and lets users check balances, apply for leave, and view history by chatting. This is
   the main way the tools are consumed.
3. **Web UI** (`../../frontend/`) — a Next.js chat interface that talks to the deployed ADK
   agent through a server-side API route.

The typical request flow looks like this:

```mermaid
flowchart LR
    Browser["Browser (Next.js UI)"] -->|"POST /api/run"| UI["Next.js API route"]
    UI -->|"ID token (Bearer)"| Agent["ADK agent (Cloud Run)"]
    Agent -->|"MCP over stdio"| MCP["LeaveManager MCP server (subprocess)"]
    MCP -->|"mysql-connector-python + TLS"| DB[("TiDB Cloud: Leave DB")]
```

The MCP server can also be used **on its own**, without the agent, by any MCP client
(Claude Desktop, an IDE, or the MCP SDK) over `stdio` or `streamable-http`.

## Repository layout

```text
MCP/
├── backend/                    # Backend repo (this project + agent)
│   ├── mcp_server/             # this project: the MCP server package
│   │   ├── src/my_first_server/    # MCP server package
│   │   │   ├── __init__.py         # FastMCP instance + transport loop
│   │   │   ├── config.py           # env-driven DB / server config
│   │   │   ├── db.py               # transactional TiDB/MySQL layer
│   │   │   └── endpoints.py        # MCP tools & resource
│   │   ├── docs/                   # configuration.md, tools.md
│   │   ├── sql/queries.sql         # example queries
│   │   ├── tests/                  # unit tests
│   │   └── pyproject.toml
│   ├── agent/                      # Google ADK agent (see agent/README.md)
│   │   ├── agent.py                # LlmAgent + McpToolset definition
│   │   ├── skills/                 # Agent Skills (one SKILL.md per capability)
│   │   └── requirements.txt        # google-adk[mcp]
│   ├── deploy/
│   │   └── Dockerfile             # single-container: ADK agent + MCP server
│   └── .dockerignore
├── frontend/                       # Next.js chat UI (separate repo)
└── .screenshots/
```

## Google ADK in this project

[Google Agent Development Kit (ADK)](https://google.github.io/adk-docs/) is an
open-source framework for building agents. An ADK **agent** is an LLM plus a set of
**tools**; a **runner** executes it against a **session** (conversation state). Agents
can be served programmatically or through the built-in CLI/Dev UI.

### The agent

The whole agent is defined in [`../agent/agent.py`](../agent/agent.py):

```python
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters

root_agent = LlmAgent(
    model=os.getenv("AGENT_MODEL", "gemini-flash-latest"),
    name="leave_manager_agent",
    instruction="Help users check leave balances, apply for leave, and view leave history.",
    tools=[
        McpToolset(
            connection_params=StdioConnectionParams(
                server_params=StdioServerParameters(
                    command=os.getenv("MCP_SERVER_COMMAND", "my-first-server"),
                    args=[],
                    env=_mcp_env,   # DB_* credentials forwarded explicitly
                ),
            ),
        ),
    ],
)
```

Key points:

- **`LlmAgent`** — the reasoning loop. The instruction and the MCP tool schemas are what
  the model sees; it decides which tools to call and composes the final answer.
- **`McpToolset`** — bridges MCP into ADK. Pointing it at the MCP server is all that is
  needed to make every MCP tool callable by the agent.
- **`StdioConnectionParams`** — launches the MCP server as a **subprocess** and speaks
  MCP over `stdio`. Because the stdio client only inherits a small environment whitelist,
  `agent.py` explicitly forwards the `DB_*` variables and forces `MCP_TRANSPORT=stdio`
  (see `_mcp_env` in the source). This is the connection mode used in the container.
- **Model** — configurable via `AGENT_MODEL` (default `gemini-flash-latest`). The Gemini
  API is used when `GOOGLE_API_KEY` is set; Vertex AI is used when
  `GOOGLE_GENAI_USE_VERTEXAI=true` with `GOOGLE_CLOUD_PROJECT` / `GOOGLE_CLOUD_LOCATION`.

> For a remote MCP server instead of a subprocess, swap `StdioConnectionParams` for
> `StreamableHTTPConnectionParams(url="https://.../mcp")`. See
> [`docs/configuration.md`](docs/configuration.md).

### Running the agent locally

ADK ships a CLI. `AGENTS_DIR` may be either a directory of agents (each subdirectory an
agent) **or a direct path to a single agent folder** — both forms work here. Run from
`mcp-server/` (the MCP server's venv, so the `my-first-server` script is on `PATH`):

```powershell
# Install the MCP server package and the agent's dependencies
uv sync
uv pip install -r ../agent/requirements.txt

# 1) Dev UI in the browser
uv run adk web ../agent

# 2) One-shot CLI run
uv run adk run ../agent

# 3) HTTP API server (FastAPI) — this is what runs in the container
uv run adk api_server --host 0.0.0.0 --port 8080 --no-reload --auto_create_session ../agent
```

In the image, `agent/` is copied to `agents/adk_agent/` (see [`../deploy/Dockerfile`](../deploy/Dockerfile)),
so the container passes the agents directory `/app/agents`.

### ADK HTTP endpoints

`adk api_server` exposes a small FastAPI surface (the UI and tests use these):

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/list-apps` | List discovered agent apps (returns `["adk_agent"]`) |
| `POST` | `/apps/{app}/users/{user}/sessions` | Create a session (implicit with `--auto_create_session`) |
| `POST` | `/run` | Run the agent; returns the event stream for the turn |

`POST /run` body:

```json
{
  "app_name": "adk_agent",
  "user_id": "u1",
  "session_id": "s1",
  "new_message": { "role": "user", "parts": [{ "text": "How many leave days does E001 have?" }] }
}
```

On Cloud Run, ADK detects the runtime and uses **in-memory** session/memory services
(logged as `Detected Cloud Run/Kubernetes runtime; using in-memory services`), so sessions
do not survive instance restarts. The web UI generates a new `session_id` per conversation.

Note that `adk api_server` is **unauthenticated** by design (per its CLI help). On Cloud
Run that is acceptable because the service is private — callers must present a valid ID
token to pass the platform's invoker check before any request reaches ADK.

## MCP server

Defined in [`src/my_first_server/endpoints.py`](src/my_first_server/endpoints.py).

| Tool | Description |
| --- | --- |
| `list_employees(include_balance=false)` | Lists employee IDs; adds leave balances when `include_balance=true` |
| `get_leave_balance(employee_id)` | Returns remaining leave days for an employee |
| `apply_leave(employee_id, leave_dates)` | Validates unique future `YYYY-MM-DD` dates, deducts days, records them |
| `get_leave_history(employee_id)` | Returns the sorted leave dates for an employee |
| `get_greeting(name)` | Returns a personalized greeting |
| `greeting://{name}` (resource) | The greeting as an MCP resource |

`apply_leave` runs inside a single transaction using row-level locking
(`SELECT ... FOR UPDATE`) so concurrent requests cannot over-deduct a balance; a
`UNIQUE (employee_id, leave_date)` constraint rejects duplicate dates. See
[`docs/tools.md`](docs/tools.md) for full parameter/response details.

### Database schema

The server does **not** create or seed the database. Provision it first:

- `employees` — `employee_id` (PK), `balance`
- `leave_history` — `id` (PK), `employee_id`, `leave_date`, `UNIQUE (employee_id, leave_date)`

Example queries are in [`sql/queries.sql`](sql/queries.sql).

### Transports

The transport is chosen by `MCP_TRANSPORT`:

- `stdio` (default) — for local MCP clients and the in-container subprocess.
- `streamable-http` — serves an HTTP MCP endpoint at `/mcp` for remote clients.

## Configuration

All settings come from environment variables; locally they are loaded from a `.env` at
the project root. Copy [`.env.example`](.env.example) to `.env` and fill it in.

| Variable | Default | Description |
| --- | --- | --- |
| `DB_HOST` | `localhost` | TiDB Cloud / MySQL host |
| `DB_PORT` | `4000` (TiDB) / `3306` | Database port |
| `DB_USER` | `root` | Database user |
| `DB_PASSWORD` | `""` | Database password |
| `DB_NAME` | `Leave` | Database name |
| `DB_SSL_CA` | certifi bundle (TiDB) | Optional custom CA path; TLS is automatic for TiDB Cloud |
| `DB_SSL_VERIFY_CERT` | `true` | Verify the server certificate |
| `MCP_TRANSPORT` | `stdio` | `stdio` or `streamable-http` |
| `MCP_HOST` / `MCP_PORT` / `PORT` | `0.0.0.0` / `8000` | HTTP bind address |
| `MCP_SERVER_COMMAND` | `my-first-server` | Command the agent runs as the MCP subprocess |
| `AGENT_MODEL` | `gemini-flash-latest` | Gemini model used by the agent |
| `GOOGLE_API_KEY` | — | Gemini API key (or use Vertex AI env vars instead) |

See [`docs/configuration.md`](docs/configuration.md) for detail, including the Claude
Desktop MCP client snippet.

## Local development

```powershell
cd mcp_server
Copy-Item .env.example .env      # then fill in your TiDB credentials
uv sync
uv run my-first-server           # runs the MCP server over stdio
```

To exercise the agent against it, install the agent deps and use `uv run adk web ../agent`.

## Deployment (Google Cloud Run)

The included [`../deploy/Dockerfile`](../deploy/Dockerfile) builds a **single container** that runs the
ADK agent over HTTP and spawns the MCP server as a `stdio` subprocess. Deploy from the
`backend/` directory:

```powershell
cd backend
gcloud run deploy leave-agent `
  --source . `
  --region asia-northeast1 `
  --port 8080 `
  --memory 1Gi --cpu 1 --timeout 300 `
  --set-env-vars "AGENT_MODEL=gemini-flash-latest,DB_HOST=<tidb-host>,DB_PORT=4000,DB_USER=<user>,DB_NAME=Leave,DB_PASSWORD=<password>,GOOGLE_API_KEY=<key>"
```

Notes:

- `--source .` must point at the `backend/` directory containing the `deploy/Dockerfile`.
- Keep secrets in **Secret Manager** and use `--set-secrets` rather than plain env vars.
- The service is **private** by default. Callers need `roles/run.invoker` and must send an
  ID token, e.g. `Authorization: Bearer $(gcloud auth print-identity-token)`.
- **Cold starts**: ADK + Gemini + the MCP subprocess can be slow on the first request;
  `--min-instances 1` removes that latency at extra cost.
- The MCP server can also be exposed on its own by running it with
  `MCP_TRANSPORT=streamable-http`, which serves `/mcp` for other MCP clients.

The [web UI](../../frontend/) is a static Next.js export deployed to **Firebase Hosting**
(`npm run build` then `firebase deploy --only hosting`).

## Testing

```powershell
cd mcp-server
uv run python -m unittest discover -s tests -v
```

## Documentation

- [Google ADK — End-to-End Guide](../agent/README.md)
- [Configuration](docs/configuration.md)
- [MCP Tools & Resources](docs/tools.md)
- [Example SQL queries](sql/queries.sql)
