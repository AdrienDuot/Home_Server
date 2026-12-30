# Nginx ingress — opt-in candidate

30/12/2026 — Adrien valide Nginx dans Home_Server et accès initial par IP/ports. Aucun service existant modifié ; projet Compose indépendant, non lancé ni configuré sur le serveur. Pas de redirection automatique ni port 80 ouvert. Ports HTTPS proposés : production 8100, staging 8101 (vérifier disponibilité). Par défaut bind loopback ; ne changer vers l'adresse locale du serveur qu'après validation TLS/pare-feu. Une IP publique NAT n'est pas nécessairement une IP locale assignée.

## Préparation locale admin
- Créer le réseau partagé une seule fois : `docker network create homeserver-ingress` (si absent).
- Certificat et clé valides pour l'adresse publique (SAN IP si accès par IP), chaîne de confiance reconnue par les appareils, renouvellement à configurer. Ne jamais déposer la clé dans le dépôt public. Pour test local isolé seulement, un certificat de test peut être utilisé ; ne pas contourner les vérifications de TLS sur des données réelles.
- Dans un fichier d'environnement local non versionné, mode 0600, définir TLS_CERT_DIR (chemin absolu contenant fullchain.pem et privkey.pem), INGRESS_BIND_IP=127.0.0.1, TLE_PROD_HTTPS_PORT=8100, TLE_STAGING_HTTPS_PORT=8101. Ne pas utiliser les données et secrets du Compose historique.
- Depuis ce dossier : `docker compose --env-file /chemin/protege/ingress.env config -q`, puis `docker compose --env-file /chemin/protege/ingress.env run --rm --no-deps nginx nginx -t`. Après validation : `docker compose --env-file /chemin/protege/ingress.env up -d`.
- Le réseau expose uniquement les conteneurs web THE LIFE EDIT via alias uniques thelifeedit-prod-web et thelifeedit-staging-web ; API/DB/Studio restent sur réseaux distincts. Tant qu'ils sont absents, HTTP 502 attendu. L'admin configure le pare-feu/NAT et la confiance TLS avant ouverture publique ; vérifier les deux routes HTTPS et absence de routage vers les services non concernés.
- Ne pas lancer update.sh ni docker compose down sur le projet historique. Après renouvellement du certificat, vérifier nginx -t puis recharger uniquement ce conteneur. Aucun autre service existant migré vers Nginx à ce stade.

Certification TLS, port et comportement Nginx à tester sur serveur ; aucune preuve de fonctionnement réelle encore.


## IP HTTPS public sans domaine — option validée en principe, à tester

Let's Encrypt émet des certificats IP publics de courte durée (160 h). Certbot 5.3+ prend en charge --ip-address, 5.4+ pour webroot ; privilégier une version maintenue récente. Mode standalone : vérifier que le port TCP 80 est libre **et accessible depuis Internet** (NAT/pare-feu). Aucun changement de routeur ni ouverture automatique par ce dépôt. Si IP dynamique, renouvellement sur nouvelle IP nécessaire ; un domaine/DNS dynamique peut simplifier plus tard.

- Configurer /etc/thelifeedit/ingress-ip avec l'IP publique exacte, et /etc/thelifeedit/ingress.env avec TLS_CERT_DIR=/etc/thelifeedit/tls et bind local au départ.
- Installer install-ip-certificate.sh en root-owned /usr/local/sbin/tle-install-ip-certificate, 0755. Vérifier le chemin /srv/homeserver/infra/nginx avant installation ; le hook copie les fichiers réels (pas des liens symboliques Let’s Encrypt cassés dans un montage Docker) et recharge uniquement l'ingress TLE s'il existe.
- Après vérification de l'accessibilité du port 80 et version Certbot, commande admin locale : `sudo certbot certonly --standalone --preferred-profile shortlived --ip-address IP_PUBLIQUE --deploy-hook /usr/local/sbin/tle-install-ip-certificate`. Fournir email si demandé. Ne pas servir de données réelles avec un certificat de staging ou non fiable.
- Vérifier timer de renouvellement Certbot et journal ; les certificats IP expirent rapidement. La validation ACME doit rester réalisable pour chaque renouvellement. Vérifier séparément le certificat/HTTPS sur téléphone et les deux ports. Pas de désactivation de la vérification TLS.
- Ports 8100 et 8101 confirmés libres par la pré-vérification SSH du 30/12/2026 (instantané, à revérifier). Port 80/NAT/certificat non testés. Ne pas modifier les autres services.

Sources : https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability et https://letsencrypt.org/2026/03/11/shorter-certs-certbot .

## Retour bootstrap Certbot
Adrien a installé Certbot Snap 5.12.1. Le premier bootstrap a refusé la capacité IP (détection par help et sélection PATH potentiellement apt). bootstrap-ip.sh privilégie désormais /snap/bin/certbot si présent et vérifie la version réellement choisie (>=5.3), sans tenter de supprimer un client apt éventuellement utilisé ailleurs. Bash -n et parsing 5.12.1 contrôlés localement ; émission réelle non encore confirmée. Aucun conteneur ingress n'existait au moment du refus.
