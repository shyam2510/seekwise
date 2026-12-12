"""Show the lines that connect Seekwise to your AI app.

  python mcp_setup.py     prints the block to paste, with the paths of this Seekwise folder filled in

Seekwise never edits your AI app's settings itself. You paste the block (see README: "Connect the MCP version").
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def python_path() -> str:
    venv = HERE / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return str(venv if venv.exists() else Path(sys.executable))


def entry() -> dict:
    return {"command": python_path(), "args": [str(HERE / "run_mcp.py")]}


def show() -> None:
    e = entry()
    print("\nCopy the block for your AI app and paste it into its config file.\n")
    print("Claude Desktop  (Settings > Desktop app > Extensions > Edit config):")
    print(json.dumps({"mcpServers": {"seekwise": e}}, indent=2))
    print("\nVS Code  (.vscode/mcp.json):")
    print(json.dumps({"servers": {"seekwise": {"type": "stdio", **e}}}, indent=2))
    print("\nGemini CLI  (~/.gemini/settings.json):")
    print(json.dumps({"mcpServers": {"seekwise": e}}, indent=2))
    print("\nIf the file already has an \"mcpServers\" section, add only the \"seekwise\" part inside it.")
    print("Then quit the app fully and open it again.\n")


if __name__ == "__main__":
    show()
