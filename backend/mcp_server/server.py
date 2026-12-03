"""CallSense CRM MCP server.

python -m mcp_server.server                         # stdio (Claude Desktop / MCP Inspector)
python -m mcp_server.server --transport http        # streamable HTTP on :8765/mcp
"""

import argparse

from mcp.server.fastmcp import FastMCP

from mcp_server import tools_read, tools_write

mcp = FastMCP("callsense-crm", host="127.0.0.1", port=8765)

for fn in (
    tools_read.get_customer,
    tools_read.search_past_calls,
    tools_read.get_open_tasks,
    tools_write.create_task,
    tools_write.schedule_callback,
    tools_write.draft_email,
    tools_write.flag_call_for_review,
    tools_write.update_ticket_status,
):
    mcp.tool()(fn)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    a = ap.parse_args()
    mcp.run(transport="stdio" if a.transport == "stdio" else "streamable-http")


if __name__ == "__main__":
    main()
