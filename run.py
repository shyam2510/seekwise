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

    url = f"http://{'localhost' if args.host in ('127.0.0.1', '0.0.0.0') else args.host}:{args.port}"
    print(f"\n  Seekwise is running at {url}\n  Your data stays in the 'data' folder next to this file.\n  Press Ctrl+C to stop.\n")
    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(create_app(), host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
