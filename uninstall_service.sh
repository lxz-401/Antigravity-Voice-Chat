#!/usr/bin/env bash
# Antigravity Voice Chat - Service Uninstaller

systemctl --user stop antigravity-voice.service 2>/dev/null || true
systemctl --user disable antigravity-voice.service 2>/dev/null || true
rm -f "$HOME/.config/systemd/user/antigravity-voice.service"
systemctl --user daemon-reload

echo "ℹ️ Antigravity Voice Chat fon xizmati o'chirildi."
