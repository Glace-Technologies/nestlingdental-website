#!/bin/bash
# Nestling WP staging on the bridge EC2 (Ubuntu 24.04) — SQLite WP, tiny footprint,
# zero risk to the voice bridge. Idempotent. Run as root via SSM.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

echo "[1/6] swap (bridge insurance)"
swapon --show | grep -q swapfile || { fallocate -l 1G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile; grep -q /swapfile /etc/fstab || echo "/swapfile none swap sw 0 0" >> /etc/fstab; }

echo "[2/6] php-fpm + sqlite + unzip"
apt-get update -qq
apt-get install -y -qq php8.3-fpm php8.3-cli php8.3-gd php8.3-mbstring php8.3-xml php8.3-sqlite3 php8.3-curl php8.3-zip unzip >/dev/null
sed -i 's/^memory_limit.*/memory_limit = 128M/' /etc/php/8.3/fpm/php.ini
POOL=/etc/php/8.3/fpm/pool.d/www.conf
sed -i 's/^pm = .*/pm = ondemand/; s/^pm.max_children.*/pm.max_children = 3/; s/^user = .*/user = caddy/; s/^group = .*/group = caddy/; s/^listen.owner.*/listen.owner = caddy/; s/^listen.group.*/listen.group = caddy/' "$POOL"
systemctl enable --now php8.3-fpm && systemctl restart php8.3-fpm

echo "[3/6] wp-cli"
[ -x /usr/local/bin/wp ] || { curl -sL https://raw.githubusercontent.com/wp-cli/builds/gh-pages/phar/wp-cli.phar -o /usr/local/bin/wp && chmod +x /usr/local/bin/wp; }

echo "[4/6] wordpress core + sqlite integration"
mkdir -p /opt/nestling-wp && cd /opt/nestling-wp
[ -f wp-settings.php ] || /usr/local/bin/wp core download --allow-root --path=/opt/nestling-wp --quiet
if [ ! -d wp-content/plugins/sqlite-database-integration ]; then
  curl -sL https://downloads.wordpress.org/plugin/sqlite-database-integration.latest-stable.zip -o /tmp/sqlite.zip
  (cd wp-content/plugins && unzip -oq /tmp/sqlite.zip)
  cp wp-content/plugins/sqlite-database-integration/db.copy wp-content/db.php
  sed -i "s#{SQLITE_IMPLEMENTATION_FOLDER_PATH}#/opt/nestling-wp/wp-content/plugins/sqlite-database-integration#; s#{SQLITE_PLUGIN}#sqlite-database-integration/load.php#" wp-content/db.php
fi
[ -f wp-config.php ] || /usr/local/bin/wp config create --allow-root --path=/opt/nestling-wp --dbname=unused --dbuser=unused --skip-check --quiet
/usr/local/bin/wp core is-installed --allow-root --path=/opt/nestling-wp 2>/dev/null || \
  /usr/local/bin/wp core install --allow-root --path=/opt/nestling-wp \
    --url="https://nestlingdentalclinic.glace.sh" --title="Nestling Dental Trend Zone Clinic" \
    --admin_user=glace-admin --admin_password="$(openssl rand -base64 18)" --admin_email=mehul@glace.sh --skip-email
chown -R caddy:caddy /opt/nestling-wp

echo "[5/6] caddy site block"
cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak.nestling
grep -q nestlingdentalclinic /etc/caddy/Caddyfile || cat >> /etc/caddy/Caddyfile <<'CADDY'

nestlingdentalclinic.glace.sh {
    root * /opt/nestling-wp
    php_fastcgi unix//run/php/php8.3-fpm.sock
    file_server
    encode gzip
}
CADDY
systemctl reload caddy

echo "[6/6] health"
free -m | head -2
systemctl is-active glace-bridge glace-c4a php8.3-fpm caddy
curl -s -o /dev/null -w "local wp probe: %{http_code}\n" -H "Host: nestlingdentalclinic.glace.sh" http://127.0.0.1/wp-login.php || true
echo "DONE"
