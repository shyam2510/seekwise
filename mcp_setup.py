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


def claude_config_paths() -> list[Path]:
    """Every place Claude Desktop may read its config from on this computer.

    The Microsoft Store / MSIX build keeps its own copy inside a package folder, so on Windows
    Seekwise writes to each place that exists (plus the normal one), not just the first.
    """
    found: list[Path] = []
    if os.name == "nt":
        appdata, local = os.environ.get("APPDATA"), os.environ.get("LOCALAPPDATA")
        if local:
            for pkg in sorted((Path(local) / "Packages").glob("*Claude*")):
                found.append(pkg / "LocalCache" / "Roaming" / "Claude" / "claude_desktop_config.json")
        if appdata:
            found.append(Path(appdata) / "Claude" / "claude_desktop_config.json")
    elif sys.platform == "darwin":
        found.append(Path.home() / "Library/Application Support/Claude/claude_desktop_config.json")
    else:
        found.append(Path.home() / ".config/Claude/claude_desktop_config.json")
    return found


def _write(path: Path) -> bool:
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig") or "{}")
        except json.JSONDecodeError:
            print(f"  Skipped {path}: it is not valid JSON, so I left it alone.")
            return False
        backup = path.with_name(f"claude_desktop_config.backup-{datetime.now():%Y%m%d-%H%M%S}.json")
        shutil.copy2(path, backup)
        print(f"  Backup: {backup}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
    data.setdefault("mcpServers", {})["seekwise"] = entry()
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"  Added Seekwise to {path}")
    return True


def install() -> int:
    paths = claude_config_paths()
    if not paths:
        print("Could not work out where Claude Desktop keeps its settings. Use the manual steps below.")
        return 1
    ok = [p for p in paths if _write(p)]
    if not ok:
        return 1
    print("\nNow quit Claude Desktop fully (right-click its icon in the system tray > Quit) and open it again.")
    print("Check: Claude > Settings > Developer should list \"seekwise\" as running.")
    print('Then ask Claude: "Use Seekwise and run my daily job search."')
    print("If it is not listed, open Settings > Developer > Edit Config in Claude and paste the Claude Desktop block below.")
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
        show()
        sys.exit(code)
    show()
