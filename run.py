"""Start Seekwise:  python run.py   (then your browser opens the dashboard)

Options:
  --port 8000        port to use (default 8000)
  --no-browser       don't open the browser
  --host 127.0.0.1   keep the default: only this computer can reach the dashboard
"""
from __future__ import annotations

import argparse
import sys
import threading
import webbrowser
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit("Seekwise needs Python 3.10 or newer.")

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))


def port_state(host: str, port: int) -> str:
    """'free', 'seekwise' (already running there) or 'busy' (another program)."""
    import json
    import socket
    import urllib.request
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, port))
            return "free"
        except OSError:
            pass
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=2) as r:
            if "agent" in json.loads(r.read().decode()):
                return "seekwise"
    except Exception:
        pass
    return "busy"


def main() -> None:
    ap = argparse.ArgumentParser(description="Seekwise job-search agent")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    try:
        import uvicorn
        from seekwise.main import create_app
    except ImportError as e:
        sys.exit(f"Missing package ({e.name}). Run:  pip install -r requirements.txt")

    port = args.port
    for candidate in range(args.port, args.port + 10):
        state = port_state(args.host, candidate)
        if state == "seekwise":
            url = f"http://localhost:{candidate}"
            print(f"\n  Seekwise is already running at {url}. Opening it in your browser.\n"
                  "  (Only one Seekwise window is needed. You can close this one.)\n")
            if not args.no_browser:
                webbrowser.open(url)
            return
        if state == "free":
            port = candidate
            break
    else:
        sys.exit(f"Ports {args.port}-{args.port + 9} are all in use. Start with another port, e.g.  python run.py --port 8800")

    url = f"http://localhost:{port}"
    if port != args.port:
        print(f"\n  Port {args.port} is used by another program, so Seekwise uses {port} instead.")
    print(f"\n  Seekwise is running at {url}\n  Your data stays in the 'data' folder next to this file.\n  Keep this window open; the daily run happens while it is open.\n  Press Ctrl+C to stop.\n")
    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(create_app(), host=args.host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
