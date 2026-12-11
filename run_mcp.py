"""Start Seekwise as an MCP server for your own AI app (Claude Desktop, VS Code, Gemini CLI, ...).

Your AI app starts this itself; you don't run it by hand. See docs/MCP.md for the one-time setup.
It uses the same data as the dashboard, so start.bat shows everything your AI did.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from seekwise.mcp_server import build  # noqa: E402

def check() -> int:
    """python run_mcp.py --check : start the server once, list its tools, and stop."""
    import asyncio
    try:
        server = build()
        tools = asyncio.run(server.list_tools())
        asyncio.run(server.call_tool("get_started", {}))
    except Exception as e:  # noqa: BLE001
        print(f"Seekwise MCP could not start: {type(e).__name__}: {e}")
        return 1
    print(f"Seekwise MCP is ready: {len(tools)} tools. Python: {sys.executable}")
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        sys.exit(check())
    build().run()   # stdio
