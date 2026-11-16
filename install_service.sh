#!/usr/bin/env bash
# Antigravity Voice Chat - Permanent Systemd Service Installer

set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
SERVICE_DIR="$HOME/.config/systemd/user"
SERVICE_FILE="$SERVICE_DIR/antigravity-voice.service"

mkdir -p "$SERVICE_DIR"

cat <<EOF > "$SERVICE_FILE"
[Unit]
Description=Antigravity Voice Chat Companion Service
After=network.target

[Service]
Type=simple
WorkingDirectory=$DIR
ExecStart=/bin/bash -c 'cd "\$0" && source .venv/bin/activate && exec python main.py --no-open' "$DIR"
Restart=always
RestartSec=3
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload
systemctl --user enable antigravity-voice.service
systemctl --user restart antigravity-voice.service

echo "✅ Antigravity Voice Chat xizmati doimiy (fon rejimida) muvaffaqiyatli o'rnatildi va ishga tushirildi!"
echo "📌 Holatini tekshirish: systemctl --user status antigravity-voice.service"
