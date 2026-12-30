#!/usr/bin/env bash
# Candidate Certbot deploy hook. Only for reviewed TLE IP; run as root.
set -euo pipefail
umask 077
[[ "$(id -u)" == 0 ]]
ip="$(cat /etc/thelifeedit/ingress-ip)"
[[ -n "$ip" && "${RENEWED_DOMAINS:-}" == "$ip" ]] || exit 0
lineage="${RENEWED_LINEAGE:?Certbot lineage required}"
dest=/etc/thelifeedit/tls
install -d -m 0700 "$dest"
tmp="$(mktemp -d "$dest/.new.XXXXXX")"
trap 'rm -rf -- "$tmp"' EXIT
install -m 0644 "$lineage/fullchain.pem" "$tmp/fullchain.pem"
install -m 0600 "$lineage/privkey.pem" "$tmp/privkey.pem"
openssl x509 -in "$tmp/fullchain.pem" -checkip "$ip" -noout
openssl x509 -in "$tmp/fullchain.pem" -checkend 86400 -noout
cmp <(openssl x509 -in "$tmp/fullchain.pem" -pubkey -noout) <(openssl pkey -in "$tmp/privkey.pem" -pubout)
mv -f "$tmp/fullchain.pem" "$dest/fullchain.pem"
mv -f "$tmp/privkey.pem" "$dest/privkey.pem"
# On first issuance the ingress may not be running; no automatic startup.
if docker ps -q --filter label=com.docker.compose.project=homeserver-ingress --filter label=com.docker.compose.service=nginx | grep -q .; then
  docker compose --project-directory /srv/homeserver/infra/nginx \
    --env-file /etc/thelifeedit/ingress.env -f /srv/homeserver/infra/nginx/compose.yaml exec -T nginx nginx -t
  docker compose --project-directory /srv/homeserver/infra/nginx \
    --env-file /etc/thelifeedit/ingress.env -f /srv/homeserver/infra/nginx/compose.yaml exec -T nginx nginx -s reload
fi
