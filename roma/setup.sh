#!/usr/bin/env bash
# À exécuter en tant qu'utilisateur du serveur, depuis Home_Server.
set -euo pipefail
source .env
if [[ $(id -u) != "$PUID" || $(id -g) != "$PGID" || "$PUID" == 0 ]]; then
  echo "Utiliser le compte non root correspondant à PUID et PGID dans .env." >&2
  exit 1
fi
root="${APPDATA:?}/webtoon"
sudo install -d -o "$PUID" -g "$PGID" -m 700 "$root" "$root/keys" "$root/data"
umask 077
cd "$root/keys"
if [[ ! -f id_ed25519 ]]; then
  ssh-keygen -q -t ed25519 -N '' -C 'Roma Home Server' -f id_ed25519
fi
if [[ ! -s password ]]; then
  openssl rand -hex 16 > password
fi
curl -fsSL https://api.github.com/meta | python3 -c '
import json, sys
keys = [key for key in json.load(sys.stdin)["ssh_keys"] if key.startswith("ssh-ed25519 ")]
if not keys:
    sys.exit("Clé GitHub introuvable")
for key in keys:
    print("github.com", key)
' > known_hosts.tmp
mv known_hosts.tmp known_hosts
echo "Ajouter cette clé publique en écriture sur https://github.com/AdrienDuot/webtoon/settings/keys"
cat id_ed25519.pub
echo "Identifiant roma. Pour afficher le mot de passe, exécuter cat $root/keys/password"
