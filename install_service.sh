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

# Configure permanent Antigravity launcher with DevTools enabled
BIN_DIR="$HOME/.local/bin"
APP_DIR="$HOME/.local/share/applications"
mkdir -p "$BIN_DIR" "$APP_DIR"

cat <<'EOF' > "$BIN_DIR/antigravity"
#!/usr/bin/env bash
# Wrapper to ensure Antigravity always launches with Chrome DevTools Protocol enabled
# This allows Antigravity Voice Chat to inject speaker buttons permanently
exec /opt/Antigravity/antigravity --remote-debugging-port=0 "$@"
EOF
chmod +x "$BIN_DIR/antigravity"

cat <<EOF > "$APP_DIR/antigravity.desktop"
[Desktop Entry]
Name=Antigravity
Comment=Experience liftoff with Antigravity Voice Chat
GenericName=Agentic Platform
Exec=$BIN_DIR/antigravity %U
Icon=antigravity
Type=Application
StartupNotify=false
StartupWMClass=Antigravity
Categories=Development;Utility;
EOF
update-desktop-database "$APP_DIR" 2>/dev/null || true

echo "✅ Antigravity Voice Chat xizmati doimiy (fon rejimida) muvaffaqiyatli o'rnatildi va ishga tushirildi!"
echo "✅ Antigravity doimiy ishga tushirish yorlig'i (--remote-debugging-port=0) muvaffaqiyatli o'rnatildi!"
echo "📌 Holatini tekshirish: systemctl --user status antigravity-voice.service"
