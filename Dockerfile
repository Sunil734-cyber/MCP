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
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

# Install the ADK agent dependencies.
COPY adk_agent/requirements.txt ./adk_agent/requirements.txt
RUN pip install --no-cache-dir -r adk_agent/requirements.txt

# Place the agent under an agents directory for `adk api_server`.
COPY adk_agent ./agents/adk_agent

EXPOSE 8080

# `--no-reload` is required: uvicorn auto-reload is not supported on Cloud Run.
CMD ["adk", "api_server", "--host=0.0.0.0", "--port=8080", "--no-reload", "--auto_create_session", "/app/agents"]
