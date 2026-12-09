#!/bin/bash
# One-time: serve the static site repo at nestlingdentalclinic.glace.sh and
# auto-pull it every 2 minutes (deploys become plain `git push`). Idempotent.
set -euo pipefail
REPO=https://github.com/Glace-Technologies/nestlingdental-website

[ -d /opt/nestling-site/.git ] || git clone -q "$REPO" /opt/nestling-site
git -C /opt/nestling-site pull --ff-only -q || true

cat > /etc/systemd/system/nestling-pull.service <<'UNIT'
[Unit]
Description=Pull the Nestling static site
[Service]
Type=oneshot
ExecStart=/usr/bin/git -C /opt/nestling-site pull --ff-only -q
UNIT
cat > /etc/systemd/system/nestling-pull.timer <<'UNIT'
[Unit]
Description=Auto-deploy Nestling static site
[Timer]
OnBootSec=2min
OnUnitActiveSec=2min
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload && systemctl enable --now nestling-pull.timer

# Point the existing vhost at the static build instead of WordPress.
sed -i 's|root \* /opt/nestling-wp|root * /opt/nestling-site/site|' /etc/caddy/Caddyfile
sed -i '/nestlingdentalclinic/,/^}/ s|^\(\s*\)php_fastcgi|\1# php_fastcgi|' /etc/caddy/Caddyfile
systemctl reload caddy

systemctl is-active caddy glace-bridge nestling-pull.timer
curl -s -o /dev/null -w "static probe: %{http_code}\n" -H "Host: nestlingdentalclinic.glace.sh" http://127.0.0.1/
echo DONE
