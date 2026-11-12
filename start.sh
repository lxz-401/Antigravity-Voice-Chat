#!/usr/bin/env bash
# Antigravity Voice Chat Quick Launch Script

set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
cd "$DIR"

if [ ! -d ".venv" ]; then
    echo "📦 Virtual environment yaratilmoqda..."
    uv venv
    uv pip install edge-tts fastapi "uvicorn[standard]" websockets
fi

source .venv/bin/activate
exec python main.py "$@"
