#!/usr/bin/env bash
# Idempotent installer/upgrader for the Linux deployment on the Aliyun ECS.
# Run as root on the server after the application files are in /opt/dream-monitor.
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/dream-monitor}"
APP_USER="${APP_USER:-dreammonitor}"
PYTHON="${PYTHON:-/usr/bin/python3.11}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "run as root" >&2
  exit 1
fi
if [[ ! -f "$APP_DIR/run_local.py" || ! -f "$APP_DIR/gui_server.py" ]]; then
  echo "application files not found in $APP_DIR" >&2
  exit 1
fi
if [[ ! -x "$PYTHON" ]]; then
  echo "python runtime not found: $PYTHON" >&2
  exit 1
fi
"$PYTHON" - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit("Python >= 3.10 is required")
import yaml, requests  # noqa: F401
PY

if ! id -u "$APP_USER" >/dev/null 2>&1; then
  useradd --system --no-create-home --home-dir "$APP_DIR" --shell /sbin/nologin "$APP_USER"
fi

mkdir -p "$APP_DIR/data"
[[ -f "$APP_DIR/config.yaml" ]] || cp "$APP_DIR/config.example.yaml" "$APP_DIR/config.yaml"

# Keep code and deploy scripts root-owned; only runtime state goes to APP_USER.
# A compromised service user must not be able to rewrite its own code or the
# installer that an administrator later runs as root.
chown -R root:root "$APP_DIR"
# Normalize modes too: uploaded archives can arrive 0666/0777 from a Windows
# checkout, which would leave root-owned code world-writable.
chmod -R u=rwX,go=rX "$APP_DIR"
chown -R "$APP_USER:$APP_USER" "$APP_DIR/data"
chmod -R go-rwx "$APP_DIR/data"
chmod 750 "$APP_DIR/data"
chown "$APP_USER:$APP_USER" "$APP_DIR/config.yaml"
chmod 640 "$APP_DIR/config.yaml"

# http.server.HTTPServer.server_bind() calls socket.getfqdn(host). When the app
# binds 0.0.0.0, Python resolves this host's own name, which can hang for tens
# of seconds on ECS instances with slow DNS. Pin the hostname in /etc/hosts.
HOSTNAME_SHORT="$(hostname)"
HOSTNAME_RE="${HOSTNAME_SHORT//./\\.}"
if ! grep -qE "^[^#]*[[:space:]]${HOSTNAME_RE}([[:space:]]|$)" /etc/hosts; then
  echo "127.0.0.1 $HOSTNAME_SHORT" >> /etc/hosts
  echo "pinned hostname $HOSTNAME_SHORT in /etc/hosts (fast socket.getfqdn)"
fi

# Open the app port when ufw is active (BT-panel managed firewalls).
# LC_ALL=C forces English status output; localized ufw prints "状态： 激活".
# Set UFW_ALLOW_FROM=<CIDR/IP> to restrict access instead of opening to Anywhere.
if command -v ufw >/dev/null 2>&1 && LC_ALL=C ufw status 2>/dev/null | grep -q "^Status: active"; then
  if [[ -n "${UFW_ALLOW_FROM:-}" ]]; then
    ufw allow from "$UFW_ALLOW_FROM" to any port 8770 proto tcp comment 'dream-monitor' >/dev/null 2>&1 || true
  else
    ufw allow 8770/tcp comment 'dream-monitor' >/dev/null 2>&1 || true
  fi
fi

install -m 0644 "$HERE/dream-monitor.service" /etc/systemd/system/dream-monitor.service
systemctl daemon-reload
systemctl enable dream-monitor.service
systemctl restart dream-monitor.service

for _ in $(seq 1 30); do
  if curl -fsS -o /dev/null --max-time 2 http://127.0.0.1:8770/login.html; then
    echo "dream-monitor is up on 127.0.0.1:8770"
    systemctl --no-pager --lines=8 status dream-monitor.service
    exit 0
  fi
  sleep 0.5
done
journalctl -u dream-monitor.service -n 40 --no-pager >&2 || true
echo "dream-monitor failed to answer on 127.0.0.1:8770" >&2
exit 1
