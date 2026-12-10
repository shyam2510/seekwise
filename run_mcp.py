"""Start Seekwise as an MCP server for your own AI app (Claude Desktop, VS Code, Gemini CLI, ...).

Your AI app starts this itself; you don't run it by hand. See docs/MCP.md for the one-time setup.
It uses the same data as the dashboard, so start.bat shows everything your AI did.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from seekwise.mcp_server import build  # noqa: E402

if __name__ == "__main__":
    build().run()   # stdio
