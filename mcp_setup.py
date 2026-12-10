"""Connect Seekwise to your AI app (one time).

  python mcp_setup.py             show what to paste into Claude Desktop, VS Code or Gemini CLI
  python mcp_setup.py --install   add Seekwise to Claude Desktop's config for you (a backup is kept)
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent


def python_path() -> str:
    venv = HERE / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return str(venv if venv.exists() else Path(sys.executable))


def entry() -> dict:
    return {"command": python_path(), "args": [str(HERE / "run_mcp.py")]}


def claude_config_path() -> Path | None:
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        candidates = [Path(appdata) / "Claude" / "claude_desktop_config.json"] if appdata else []
        local = os.environ.get("LOCALAPPDATA")
        if local:   # Microsoft Store install keeps it in a package folder
            candidates += sorted((Path(local) / "Packages").glob("Claude_*/LocalCache/Roaming/Claude/claude_desktop_config.json"))
    elif sys.platform == "darwin":
        candidates = [Path.home() / "Library/Application Support/Claude/claude_desktop_config.json"]
    else:
        candidates = [Path.home() / ".config/Claude/claude_desktop_config.json"]
    for c in candidates:
        if c.exists():
            return c
    return candidates[0] if candidates else None


def install() -> int:
    path = claude_config_path()
    if not path:
        print("Could not work out where Claude Desktop keeps its settings. Use the manual steps shown without --install.")
        return 1
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8") or "{}")
        except json.JSONDecodeError:
            print(f"{path} is not valid JSON, so I left it alone. Fix it or add Seekwise by hand (see below).")
            return 1
        backup = path.with_name(f"claude_desktop_config.backup-{datetime.now():%Y%m%d-%H%M%S}.json")
        shutil.copy2(path, backup)
        print(f"Backup of your current settings: {backup}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
    data.setdefault("mcpServers", {})["seekwise"] = entry()
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Added Seekwise to {path}")
    print("Now quit Claude Desktop fully (also from the system tray) and open it again.")
    print('Then ask Claude: "Use Seekwise and run my daily job search."')
    return 0


def show() -> None:
    e = entry()
    print("\nSeekwise MCP: paste one of these into your AI app.\n")
    print("Claude Desktop  (Settings > Developer > Edit Config, inside \"mcpServers\"):")
    print(json.dumps({"mcpServers": {"seekwise": e}}, indent=2))
    print("\nVS Code  (.vscode/mcp.json):")
    print(json.dumps({"servers": {"seekwise": {"type": "stdio", **e}}}, indent=2))
    print("\nGemini CLI  (~/.gemini/settings.json):")
    print(json.dumps({"mcpServers": {"seekwise": e}}, indent=2))
    print("\nOr run:  python mcp_setup.py --install   to add it to Claude Desktop for you.\n")


if __name__ == "__main__":
    if "--install" in sys.argv:
        code = install()
        show() if code else None
        sys.exit(code)
    show()
