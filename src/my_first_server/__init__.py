import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "my_first_server"

from mcp.server.fastmcp import FastMCP

from .config import get_server_config
from .endpoints import register_endpoints

_server_config = get_server_config()

# Create MCP server
mcp = FastMCP(
    "LeaveManager",
    host=_server_config.host,
    port=_server_config.port,
)
register_endpoints(mcp)


def main() -> None:
    print(
        f"LeaveManager MCP Server Started (transport={_server_config.transport})",
        file=sys.stderr,
    )
    mcp.run(transport=_server_config.transport)


if __name__ == "__main__":
    main()
