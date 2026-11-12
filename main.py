#!/usr/bin/env python3
"""
Antigravity Voice Chat — Entry point
Launches the background transcript watcher and the web control panel.
"""

import argparse
import os
import sys
import uvicorn

def main():
    parser = argparse.ArgumentParser(description="Antigravity Voice Chat — Text-to-Speech Companion")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind the web interface")
    parser.add_argument("--port", type=int, default=8765, help="Port for web dashboard (default: 8765)")
    parser.add_argument("--no-open", action="store_true", help="Do not automatically open browser")
    args = parser.parse_args()

    project_dir = os.path.dirname(os.path.abspath(__file__))
    if project_dir not in sys.path:
        sys.path.insert(0, project_dir)

    print("=" * 60)
    print(" 🚀 Antigravity Voice Chat ishga tushmoqda...")
    print(f" 🌐 Boshqaruv paneli: http://{args.host}:{args.port}")
    print(" 🎙️  AI javoblari avtomatik tarzda ovozda o'qiladi.")
    print("=" * 60)

    # Optional: open browser
    if not args.no_open:
        try:
            import webbrowser
            # Delay browser open slightly so uvicorn starts first
            import threading
            threading.Timer(1.2, lambda: webbrowser.open(f"http://{args.host}:{args.port}")).start()
        except Exception:
            pass

    uvicorn.run("server.app:app", host=args.host, port=args.port, log_level="info")

if __name__ == "__main__":
    main()
