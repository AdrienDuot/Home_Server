#!/usr/bin/env bash
# Install only the separate ingress project; does not alter existing home services.
set -euo pipefail
umask 077
[[ "$(id -u)" == 0 && $# == 1 ]] || { echo 'Usage: sudo bash bootstrap-ip.sh PUBLIC_IPV4' >&2; exit 2; }
ip="$1"
python3 - "$ip" <<'PY'
import ipaddress, sys
a=ipaddress.ip_address(sys.argv[1])
if a.version != 4 or not a.is_global:
    raise SystemExit("Expected a public IPv4 address")
PY
src="$(cd -- "$(dirname -- "$0")" && pwd)"
dest=/srv/homeserver/infra/nginx
etc=/etc/thelifeedit
for tool in docker openssl ss; do
  command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
# Prefer the recent Snap client when present; sudo PATH may select an older apt client.
if [[ -x /snap/bin/certbot ]]; then
  certbot_bin=/snap/bin/certbot
else
  certbot_bin="$(command -v certbot)" || { echo 'Certbot not installed.' >&2; exit 1; }
fi
certbot_version="$("$certbot_bin" --version 2>&1)"
if [[ ! "$certbot_version" =~ certbot[[:space:]]+([0-9]+)\.([0-9]+) ]]; then
  echo 'Cannot determine Certbot version.' >&2; exit 1
fi
major="${BASH_REMATCH[1]}"
minor="${BASH_REMATCH[2]}"
(( major > 5 || (major == 5 && minor >= 3) )) || {
  echo "Certbot with IP certificates (5.3+) needed; selected $certbot_bin ($certbot_version)." >&2; exit 1;
}
echo "Using $certbot_bin ($certbot_version)."
[[ -z "$(docker ps -aq --filter label=com.docker.compose.project=homeserver-ingress)" ]] || {
  echo 'Ingress project already exists; refusing to replace it.' >&2; exit 1;
}
for port in 80 8100 8101; do
  [[ -z "$(ss -H -ltn "sport = :$port")" ]] || { echo "Port $port occupied; stop." >&2; exit 1; }
done
docker network inspect homeserver-ingress >/dev/null
install -d -m 0755 "$dest"
# Refuse differing existing files; retain installed files on a retry.
for f in compose.yaml thelifeedit.conf; do
  if [[ -e "$dest/$f" ]]; then
    cmp -s "$src/$f" "$dest/$f" || { echo "Existing ingress $f differs; stop." >&2; exit 1; }
  else
    install -o root -g root -m 0644 "$src/$f" "$dest/$f"
  fi
done
install -d -m 0700 "$etc"
if [[ -e "$etc/ingress-ip" ]]; then
  [[ "$(cat "$etc/ingress-ip")" == "$ip" ]] || { echo 'Existing ingress IP differs; stop.' >&2; exit 1; }
else
  printf '%s\n' "$ip" > "$etc/ingress-ip"
fi
if [[ ! -e "$etc/ingress.env" ]]; then
  cat > "$etc/ingress.env" <<'ENV'
TLS_CERT_DIR=/etc/thelifeedit/tls
INGRESS_BIND_IP=0.0.0.0
TLE_PROD_HTTPS_PORT=8100
TLE_STAGING_HTTPS_PORT=8101
ENV
fi
hook=/usr/local/sbin/tle-install-ip-certificate
if [[ -e "$hook" ]]; then
  cmp -s "$src/install-ip-certificate.sh" "$hook" || { echo 'Existing cert hook differs; stop.' >&2; exit 1; }
else
  install -o root -g root -m 0755 "$src/install-ip-certificate.sh" "$hook"
fi
# Standalone ACME requires externally reachable TCP 80; Certbot prompts for email/terms.
"$certbot_bin" certonly --standalone --preferred-profile shortlived --ip-address "$ip" \
  --keep-until-expiring --deploy-hook "$hook"
# Also handle an existing valid certificate, for which deploy hook may not run.
if [[ ! -s "$etc/tls/fullchain.pem" || ! -s "$etc/tls/privkey.pem" ]]; then
  RENEWED_DOMAINS="$ip" RENEWED_LINEAGE="/etc/letsencrypt/live/$ip" "$hook"
fi
openssl x509 -in "$etc/tls/fullchain.pem" -checkip "$ip" -noout
openssl x509 -in "$etc/tls/fullchain.pem" -checkend 86400 -noout
cmd=(docker compose --project-directory "$dest" --env-file "$etc/ingress.env" -f "$dest/compose.yaml")
"${cmd[@]}" config -q
"${cmd[@]}" run --rm --no-deps nginx nginx -t
"${cmd[@]}" up -d --wait
echo 'Ingress started. Public ports: staging 8101, production 8100 (no app until deployed). Verify external TLS and Certbot renewal timer.'
