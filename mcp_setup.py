"""Show how to connect Seekwise to your AI app.

  python mcp_setup.py          asks which app you use, then shows only its block and steps
  python mcp_setup.py --all    shows every app

Seekwise never edits your AI app's settings itself: you paste one block (see README, "Connect the MCP version").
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


def claude_config_file() -> str:
    """Where Claude Desktop's config most likely is on this computer (only looked up, never changed)."""
    if os.name == "nt":
        local, appdata = os.environ.get("LOCALAPPDATA", ""), os.environ.get("APPDATA", "")
        store = sorted(Path(local, "Packages").glob("Claude_*/LocalCache/Roaming/Claude/claude_desktop_config.json")) if local else []
        if store:
            return str(store[0])
        return str(Path(appdata, "Claude", "claude_desktop_config.json"))
    if sys.platform == "darwin":
        return str(Path.home() / "Library/Application Support/Claude/claude_desktop_config.json")
    return str(Path.home() / ".config/Claude/claude_desktop_config.json")


def block(app: str) -> str:
    e = entry()
    if app == "vscode":
        return json.dumps({"servers": {"seekwise": {"type": "stdio", **e}}}, indent=2)
    return json.dumps({"mcpServers": {"seekwise": e}}, indent=2)


APPS = {
    "1": ("claude", "Claude Desktop"),
    "2": ("vscode", "VS Code (GitHub Copilot agent mode)"),
    "3": ("gemini", "Gemini CLI"),
}


def steps(app: str) -> list[str]:
    if app == "claude":
        return [
            "Quit Claude fully: right-click the Claude icon in the system tray (next to the clock) > Quit.",
            "  Claude rewrites its config while it runs, so edit it only while Claude is closed.",
            f"Open this file in Notepad:  {claude_config_file()}",
            "  (Not sure? In Claude: Settings > Desktop app > Extensions > Edit config shows the file.)",
            "Paste the block:",
            "  - file empty or only {}  -> replace everything with the block below",
            "  - file has other settings -> paste only the \"mcpServers\": {...} part right after the first {",
            "    and put a comma after its closing }",
            "Save, open Claude, and check Settings > Desktop app > Extensions > Local MCP servers.",
            "Start a NEW chat and ask: \"Use Seekwise and run my daily job search.\"",
        ]
    if app == "vscode":
        return [
            "In your project folder, create .vscode/mcp.json (or run 'MCP: Open User Configuration' for all projects).",
            "Paste the block below and save.",
            "Open Copilot Chat in Agent mode; Seekwise's tools appear under the tools button.",
            "Ask: \"Use Seekwise and run my daily job search.\"",
        ]
    return [
        "Open ~/.gemini/settings.json (create it if it does not exist).",
        "Paste the block below (if the file has other settings, add the \"mcpServers\" part next to them).",
        "Start Gemini CLI with: gemini   then type /mcp to check that seekwise is listed.",
        "Ask: \"Use Seekwise and run my daily job search.\"",
    ]


def show(app: str, name: str) -> None:
    print(f"\n=== {name} ===\n")
    for i, s in enumerate(steps(app), 1):
        print(("    " + s.strip()) if s.startswith("  ") else f" {sum(1 for x in steps(app)[:i] if not x.startswith('  '))}. {s}")
    print("\n" + block(app) + "\n")


def main() -> None:
    if "--all" in sys.argv or not sys.stdin.isatty():
        for app, name in APPS.values():
            show(app, name)
    else:
        print("\nWhich AI app do you use?")
        for k, (_, name) in APPS.items():
            print(f"  {k}. {name}")
        print("  (ChatGPT can't be used yet: it only connects to MCP servers on the internet, and Seekwise runs on your computer.)")
        choice = input("Type 1, 2 or 3 and press Enter: ").strip()
        app, name = APPS.get(choice, APPS["1"])
        show(app, name)
    print("Full steps with pictures: README.md, section 'Connect the MCP version'.\n")


if __name__ == "__main__":
    main()
