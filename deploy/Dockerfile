# Single-container deployment (Option A): the ADK agent is served over HTTP by
# `adk api_server` (FastAPI), and it spawns the LeaveManager MCP server as a
# stdio subprocess for each tool call.
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MCP_TRANSPORT=stdio \
    PORT=8080

WORKDIR /app

# Install the MCP server package (provides the `my-first-server` console script).
COPY mcp_server/pyproject.toml mcp_server/README.md ./
COPY mcp_server/src ./src
RUN pip install --no-cache-dir .

# Install the ADK agent dependencies.
COPY agent/requirements.txt ./agents/adk_agent/requirements.txt
RUN pip install --no-cache-dir -r ./agents/adk_agent/requirements.txt

# Place the agent under an agents directory for `adk api_server`. The folder name
# (`adk_agent`) is the ADK app name the web UI sends as `app_name`.
COPY agent ./agents/adk_agent

EXPOSE 8080

# `--no-reload` is required: uvicorn auto-reload is not supported on Cloud Run.
CMD ["adk", "api_server", "--host=0.0.0.0", "--port=8080", "--no-reload", "--auto_create_session", "--allow_origins", "https://leave-manager-ui.web.app", "--allow_origins", "https://leave-manager-ui.firebaseapp.com", "/app/agents"]
