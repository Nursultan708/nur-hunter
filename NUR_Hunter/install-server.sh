#!/bin/sh
set -eu
cd "$(dirname "$0")"
test "$(id -u)" != 0 || { echo 'Use a regular user'; exit 1; }
python3 -c 'import sys; assert sys.version_info >= (3,10)'
umask 077
mkdir -p "$HOME/.local/share/nurhunter" "$HOME/.config/systemd/user"
cp hunter.py index.html "$HOME/.local/share/nurhunter/"
cat > "$HOME/.config/systemd/user/nurhunter.service" <<'UNIT'
[Unit]
Description=NUR Hunter
[Service]
ExecStart=/usr/bin/python3 %h/.local/share/nurhunter/hunter.py --server
Restart=always
RestartSec=15
UMask=0077
NoNewPrivileges=true
[Install]
WantedBy=default.target
UNIT
systemctl --user daemon-reload
systemctl --user enable nurhunter.service
systemctl --user restart nurhunter.service
systemctl --user is-active nurhunter.service
loginctl show-user "$(id -un)" -p Linger
