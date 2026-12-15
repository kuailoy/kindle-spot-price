#!/bin/sh
# Install the external timer on a Linux VM with systemd (tested target: Ubuntu 24.04).
#
#   sudo ./install.sh [owner/repo]        default repo: kuailoy/kindle-spot-price
#
# Asks for the GitHub token if /etc/kindle-spot-price/token does not exist yet.
# Safe to run again (e.g. after pulling changes): keeps the token and env file.
set -eu

[ "$(id -u)" -eq 0 ] || { echo "run with sudo" >&2; exit 1; }
here=$(cd "$(dirname "$0")" && pwd)
repo=${1:-kuailoy/kindle-spot-price}
conf=/etc/kindle-spot-price

command -v curl >/dev/null || apt-get install -y curl

install -m 755 "$here/ksp-dispatch.sh" /usr/local/bin/ksp-dispatch
install -m 644 "$here/ksp-dispatch@.service" "$here/ksp-main.timer" "$here/ksp-check.timer" \
    /etc/systemd/system/

install -d -m 755 "$conf"
if [ ! -f "$conf/env" ]; then
    printf 'KSP_REPO=%s\nKSP_WORKFLOW=update.yml\nKSP_REF=main\n' "$repo" > "$conf/env"
    chmod 644 "$conf/env"
fi
if [ ! -s "$conf/token" ]; then
    printf 'GitHub token (input hidden): '
    stty -echo 2>/dev/null || true
    read -r token
    stty echo 2>/dev/null || true
    echo
    [ -n "$token" ] || { echo "no token given" >&2; exit 1; }
    ( umask 077; printf '%s\n' "$token" > "$conf/token" )
fi
chown root:root "$conf/token"; chmod 600 "$conf/token"

systemctl daemon-reload
systemctl enable --now ksp-main.timer ksp-check.timer

echo
echo "Installed. Next runs (times shown in the VM's time zone):"
systemctl list-timers 'ksp-*' --no-pager
echo
echo "Test now (safe, check only):  sudo systemctl start ksp-dispatch@false.service"
echo "Log:                          journalctl -u 'ksp-dispatch@*' -n 20 --no-pager"
