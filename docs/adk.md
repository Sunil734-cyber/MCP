# Google ADK — End-to-End Guide

This document explains the half of the project that is **not** the MCP server: what Google
ADK is, how the agent wraps your MCP tools, how to run it, and exactly how it was deployed
to Cloud Run.

**Assumed background:** you already understand [`src/my_first_server`](../src/my_first_server) —
a FastMCP server exposing leave-management tools (`list_employees`, `get_leave_balance`,
`apply_leave`, `get_leave_history`) that talk to TiDB. That part is a plain MCP server; it
has no intelligence and does not call an LLM.

---

## 1. Where ADK fits (the mental model)

Three layers:

| Layer | What it does | In this project |
| --- | --- | --- |
| **Database** | Stores employees and leave | TiDB Cloud (`Leave` DB) |
| **MCP server** | Exposes *tools* (functions) over MCP | `src/my_first_server` |
| **ADK agent** | Decides *which* tool to call, calls it, and answers in natural language | `adk_agent` |

An MCP server alone is not an agent — it just answers JSON-RPC requests. A language model
alone can chat but cannot touch your database. **ADK is the glue**: it gives an LLM a set
of tools and runs the loop of *think → call a tool → read the result → answer*.

```mermaid
flowchart LR
    U["User text"] --> A["ADK agent (LlmAgent)"]
    A -->|"tool call: get_leave_balance(E001)"| T["McpToolset"]
    T -->|"MCP (JSON-RPC over stdio)"| M["LeaveManager MCP server"]
    M --> DB[("TiDB")]
    DB --> M --> T --> A
    A --> R["Natural-language answer"]
```

The important idea: **you did not write any "which tool do I call" logic.** ADK reads the
tool schemas from your MCP server and lets the model choose.

---

## 2. ADK vocabulary (the six things that matter)

| Term | Meaning | Where it appears |
| --- | --- | --- |
| **Agent** | An LLM + instructions + tools. The reasoning unit. | `LlmAgent` in `adk_agent/agent.py` |
| **Tool / Toolset** | Something the agent can call. `McpToolset` makes every MCP tool callable. | `McpToolset` in `adk_agent/agent.py` |
| **Session** | One conversation's state (message history). Identified by `session_id`. | `POST /run` body; `user_id` + `session_id` |
| **Runner** | Executes an agent for a session and streams the resulting events. | Created by `adk web` / `adk api_server` |
| **Event** | One step in a turn (a model reply, a tool call, a tool result). `/run` returns a list of these. | The JSON array returned by `POST /run` |
| **Services** | Pluggable storage for sessions/memory/artifacts (in-memory, or a database). | In-memory on Cloud Run |

An **ADK app** is just a folder. ADK looks for `agent.py` (or `__init__.py` / `root_agent.yaml`)
inside it and imports a variable named `root_agent`.

---

## 3. The agent in this repo — walkthrough of `adk_agent/`

The whole agent is two files.

### `adk_agent/__init__.py`

```python
from . import agent
```

That is all — it makes `root_agent` importable as `adk_agent.agent.root_agent`.

### `adk_agent/agent.py`

```python
_mcp_env = get_default_environment()
_mcp_env.update({k: v for k, v in os.environ.items() if k.startswith("DB_")})
_mcp_env["MCP_TRANSPORT"] = "stdio"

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
                    env=_mcp_env,
                ),
            ),
        ),
    ],
)
```

Four things to understand here:

1. **`command="my-first-server"`** — that string is the console script declared in
   [`pyproject.toml`](../pyproject.toml) (`[project.scripts]`). Installing the MCP server
   package puts `my-first-server` on `PATH`, which is what lets ADK launch it. Nothing
   is hard-coded to a Windows path.

2. **`StdioConnectionParams`** — the toolset launches the MCP server **as a subprocess**
   and speaks MCP over stdin/stdout. This is the "Option A" single-container design: the
   agent and the MCP server live in the same process tree.

3. **`_mcp_env` (the tricky bit)** — an MCP stdio client only inherits a small env
   whitelist (`PATH`, `HOME`, …). Passing `env=` *replaces* that environment, so the code
   starts from `get_default_environment()` and layers the `DB_*` credentials on top.
   Without this, the subprocess would start fine but fail to connect to TiDB. It also
   forces `MCP_TRANSPORT=stdio` so an inherited `streamable-http` value can't break the
   subprocess.

4. **`model` / `instruction`** — the model comes from `AGENT_MODEL`; the instruction is
   what the LLM is told to do. The *tools* are not listed here — ADK discovers them from
   the MCP server at run time.

---

## 4. Running it locally

Prerequisites: Python 3.10+, [uv](https://docs.astral.sh/uv/), a `.env` with your `DB_*`
values, and a Gemini API key (`GOOGLE_API_KEY`).

```powershell
cd my-first-server
uv sync
uv pip install -r adk_agent/requirements.txt   # installs google-adk[mcp]==2.11.0

# Dev UI in the browser (best for exploring)
adk web adk_agent

# One-shot CLI run
adk run adk_agent
```

`AGENTS_DIR` can be an agents directory (each subdirectory an agent) or — as used here — a
direct path to a single agent folder.

> `adk web` and `adk run` are **development** tools. Production uses `adk api_server`
> (next section).

---

## 5. What happens on one question (end-to-end trace)

Take the real question: *"How many leave days does emp_001 have?"*

1. **Request arrives.** The caller `POST`s to `/run` with the app name, user, session, and
   the user's message.
2. **Runner loads the agent** — `adk_agent/agent.py` is imported, `root_agent` is found
   (logged as `Found root_agent in adk_agent.agent`).
3. **Toolset starts the MCP server** as a subprocess. Your server prints
   `LeaveManager MCP Server Started (transport=stdio)`, and ADK issues a `ListToolsRequest`
   to discover the tools.
4. **First LLM call.** ADK sends the instruction, the conversation so far, and the tool
   schemas to Gemini (`Sending out request, model: ...`). The model replies with a tool
   call: `get_leave_balance(employee_id="emp_001")`.
5. **Tool executes.** ADK sends that call over MCP; the MCP server runs
   `db.py:get_employee_balance`, queries TiDB, and returns `"Employee ID not found."`
6. **Second LLM call.** The model sees the error, calls `list_employees()`, and learns the
   real IDs are `E001` and `E002`.
7. **Third LLM call.** It retries `get_leave_balance("E001")` and gets the balance.
8. **Final answer.** The model produces plain text, e.g. *"E001 has 17 leave days
   remaining."* ADK returns the whole turn as a **list of events**; the UI keeps the last
   assistant text.

The key takeaway: **multi-step, self-correcting tool use** — the model recovered from a
bad ID on its own because ADK gave it the tools and looped until it had an answer.

---

## 6. Deploying to Cloud Run

### Why a single container

Two designs were possible:

- **Option A — one container** (chosen): the ADK agent serves HTTP and spawns the MCP
  server over stdio. One deploy, no cross-service networking.
- **Option B — two services**: MCP server as its own Cloud Run service exposing
  `/mcp`, with the agent connecting over `StreamableHTTPConnectionParams`.

Option A was chosen for simplicity. Option B is still available via
[`Dockerfile.mcp`](../Dockerfile.mcp).

### The container: [`Dockerfile`](../Dockerfile)

```dockerfile
FROM python:3.10-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MCP_TRANSPORT=stdio PORT=8080
WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .                 # installs the `my-first-server` script

COPY adk_agent/requirements.txt ./adk_agent/requirements.txt
RUN pip install --no-cache-dir -r adk_agent/requirements.txt   # google-adk[mcp]

COPY adk_agent ./agents/adk_agent                # agent under an agents dir

EXPOSE 8080
CMD ["adk", "api_server", "--host=0.0.0.0", "--port=8080", "--no-reload", "--auto_create_session", "/app/agents"]
```

Three details that matter:

- The MCP server is installed **as a package**, so `my-first-server` exists on `PATH`
  inside the image — that is exactly what `agent.py` shells out to.
- `adk_agent` is copied to `agents/adk_agent`, so the agents directory is `/app/agents`.
- `--no-reload` is required: uvicorn's auto-reload does not work on Cloud Run.

### The deploy commands

```powershell
# 1. Authenticate and pick the project
gcloud auth login
gcloud config set project <PROJECT_ID>

# 2. One-time: enable the APIs
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com

# 3. Deploy (Cloud Build builds the image remotely — no local Docker needed)
cd my-first-server
gcloud run deploy leave-agent `
  --source . `
  --region asia-northeast1 `
  --port 8080 `
  --memory 1Gi --cpu 1 --timeout 300

# 4. Point it at TiDB + Gemini
gcloud run services update leave-agent --region asia-northeast1 `
  --set-env-vars "AGENT_MODEL=gemini-flash-latest,DB_HOST=<host>,DB_PORT=4000,DB_USER=<user>,DB_NAME=Leave,DB_PASSWORD=<password>,GOOGLE_API_KEY=<key>"
```

`--source .` must point at the directory that contains the `Dockerfile`. Region
`asia-northeast1` was chosen to sit next to the TiDB cluster (also in `ap-northeast-1`).

> ADK also ships its own deployers — `adk deploy cloud_run`, `adk deploy gke`,
> `adk deploy agent_engine`, `adk deploy docker`. They were **not** used here because they
> package only the agent directory; this project needs the MCP server installed in the
> same image, which the hand-written Dockerfile handles.

### Gotchas actually hit (worth remembering)

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Build failed`, Buildpacks looking for an entrypoint | `gcloud run deploy --source` was run from the **parent** folder, so no `Dockerfile` was found and buildpacks were used | Point `--source` at `my-first-server` |
| `DB_PASSWORD ` / `GOOGLE_API_KEY ` "missing" at runtime | Env var names picked up a **trailing space** while being typed into the console | Re-set them with clean names (`--set-env-vars` replaces the *entire* set) |
| `POST /run` → **504** timeout | The chosen model was unusually slow (~90–225 s per call) | Switch `AGENT_MODEL` to a faster Gemini model |
| `/mcp` → 404 on the agent URL | Expected in Option A — the MCP server is a stdio subprocess, there is no HTTP `/mcp` route | Use Option B (`Dockerfile.mcp`) if you need one |
| Browser gets 403 on the service URL | Cloud Run services are private by default | Call with an ID token, or make it public (needs `run.services.setIamPolicy`) |

---

## 7. Calling the deployed agent

The service is private, so callers must present an ID token:

```powershell
$tok = gcloud auth print-identity-token

curl -X POST "https://leave-agent-<hash>.asia-northeast1.run.app/run" `
  -H "Authorization: Bearer $tok" -H "Content-Type: application/json" `
  -d '{\"app_name\":\"adk_agent\",\"user_id\":\"u1\",\"session_id\":\"s1\",\"new_message\":{\"role\":\"user\",\"parts\":[{\"text\":\"How many leave days does E001 have?\"}]}}'
```

Endpoints: `GET /list-apps`, `POST /apps/{app}/users/{user}/sessions`,
`POST /run`. The `app_name` is the folder name, `adk_agent`.

On Cloud Run, ADK switches to **in-memory** session storage, so a `session_id` only exists
within the lifetime of an instance. Send a fresh `session_id` per conversation, or repeat
the same one for follow-up turns in the same conversation.

---

## 8. Verifying and troubleshooting

```powershell
gcloud run services logs read leave-agent --region asia-northeast1 --limit 100
```

What the healthy log lines look like:

```text
INFO - agent_loader.py:187 - Found root_agent in adk_agent.agent
LeaveManager MCP Server Started (transport=stdio)
Processing request of type ListToolsRequest
INFO - google_llm.py:263 - Sending out request, model: gemini-..., backend: GoogleLLMVariant.GEMINI_API
```

| Log line | Meaning |
| --- | --- |
| `Found root_agent in adk_agent.agent` | ADK loaded your agent correctly |
| `LeaveManager MCP Server Started (transport=stdio)` | The subprocess launched; your MCP code is running |
| `ListToolsRequest` | ADK asked the MCP server for its tool schemas |
| `Sending out request, model: ...` | A model call is in flight |
| `using in-memory services` | Expected on Cloud Run (no persistent sessions) |

If you see `Employee ID not found`, that is not a bug — it means the ID genuinely is not in
TiDB (the seed data uses `E001`/`E002`, not `emp_001`).

---

## 9. Cheat sheet

```powershell
# Local
uv sync
uv pip install -r adk_agent/requirements.txt
adk web adk_agent                                   # dev UI
adk run adk_agent                                   # CLI

# Deploy
gcloud run deploy leave-agent --source . --region asia-northeast1 --port 8080

# Logs
gcloud run services logs read leave-agent --region asia-northeast1

# Invoke
curl -H "Authorization: Bearer $(gcloud auth print-identity-token)" ^
  -X POST https://leave-agent-<hash>.asia-northeast1.run.app/run -d @body.json
```

Further reading: [`../README.md`](../README.md) · [`configuration.md`](configuration.md) ·
[`tools.md`](tools.md) · [ADK documentation](https://google.github.io/adk-docs/)
