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
    print(" 🚀 Antigravity Voice Chat fonda ishga tushdi...")
    print(" 🎙️  AI javoblari va chatdagi 🔊 tugmasi orqali avtomatik o'qiladi.")
    print("=" * 60)

    uvicorn.run("server.app:app", host=args.host, port=args.port, log_level="warning")

if __name__ == "__main__":
    main()
