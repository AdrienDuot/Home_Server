# 🏠 Home Server

Serveur maison sous Ubuntu, avec Docker Compose :

| Application | Rôle | Adresse |
|---|---|---|
| **Homepage** | Page d'accueil qui regroupe tout | `http://IP:3000` |
| **[Roma](#roma)** | Production du webtoon et commentaires Git (optionnel) | `http://IP:8000/roma/` |
| **Immich** | Sauvegarde des photos (comme Google Photos) | `http://IP:2283` |
| **Jellyfin** | Films et séries (« mini Netflix ») | `http://IP:8096` |
| **Seerr** (ex-Jellyseerr) | Demandes de films et séries | `http://IP:5055` |
| **Vaultwarden** | Gestionnaire de mots de passe (Bitwarden) | `http://IP:8222` |
| **Uptime Kuma** | Surveillance : te prévient si un service tombe | `http://IP:3001` |

> ℹ️ Jellyseerr a fusionné avec Overseerr sous le nom **Seerr**. C'est le même outil et la même interface.

---

## 📁 Organisation du dépôt

```
home_server/
├── docker-compose.yml     # définition de toutes les applications
├── .env.example           # modèle de configuration (copié en .env)
├── homepage/config/       # configuration de la page d'accueil
└── scripts/
    ├── install.sh         # installation automatique
    ├── update.sh          # mise à jour des applis
    └── backup.sh          # sauvegarde
```

Sur le serveur, les données sont rangées par défaut dans `/srv/homeserver/` :

```
/srv/homeserver/
├── appdata/   # configs et bases de données (Jellyfin, Vaultwarden…)
├── photos/    # photos Immich
└── media/
    ├── films/   # ← mets tes films ici
    └── series/  # ← et tes séries ici
```

Si tu as un deuxième disque, plus grand, change `PHOTOS_LOCATION` et `MEDIA_LOCATION` dans `.env` pour pointer dessus (ex : `/mnt/data/photos`).

---

## 🚀 Installation

### 1. Récupérer le dépôt sur le serveur

```bash
sudo apt install -y git
git clone https://github.com/AdrienDuot/Home_Server.git ~/home_server
cd ~/home_server
chmod +x scripts/*.sh
```

### 2. Lancer le script d'installation (2 fois)

```bash
./scripts/install.sh
```

- **1er lancement** : il crée le fichier `.env`. Il y met l'IP du serveur, ton fuseau horaire et un mot de passe aléatoire pour la base Immich, puis il s'arrête.
- Vérifie le fichier : `nano .env` (surtout les chemins des données).
- **2e lancement** : il crée les dossiers, télécharge les applis et démarre tout.

```bash
./scripts/install.sh
```

À la fin, il affiche les adresses de chaque application. Tu peux vérifier que tout tourne :

```bash
docker compose ps
```

### 3. Mettre une IP fixe au serveur

Dans l'interface de ta box internet, réserve l'adresse IP du serveur (« bail DHCP statique »). Sinon l'adresse peut changer et les liens ne marcheront plus.

---

## ⚙️ Première configuration de chaque appli

### Immich (photos)
1. Ouvre `http://IP:2283` et crée le compte administrateur.
2. Installe l'appli **Immich** sur ton téléphone (Android/iOS). Comme adresse du serveur, mets `http://IP:2283`.
3. Dans l'appli, active la **sauvegarde automatique** (icône nuage).

### Jellyfin (films & séries)
1. Copie tes films dans `/srv/homeserver/media/films` et tes séries dans `/srv/homeserver/media/series`.
   Nomme-les proprement : `Inception (2010)/Inception (2010).mkv`, `Breaking Bad/Season 01/Breaking Bad S01E01.mkv`.
2. Ouvre `http://IP:8096` et suis l'assistant :
   - Langue : Français.
   - Ajoute une médiathèque **Films**, dossier `/media/films`.
   - Ajoute une médiathèque **Séries**, dossier `/media/series`.
3. Sur la TV ou le téléphone, installe l'appli **Jellyfin**.

### Seerr (demandes de films)
1. Ouvre `http://IP:5055` et choisis **Jellyfin**.
2. Adresse de Jellyfin : `http://jellyfin:8096`. Connecte-toi ensuite avec ton compte Jellyfin.
3. Synchronise les médiathèques. Ta famille pourra se connecter avec ses comptes Jellyfin.

### Uptime Kuma (surveillance)
1. Ouvre `http://IP:3001` et crée un compte.
2. Ajoute une sonde par service, de type **HTTP**. Exemples : `http://immich_server:2283`, `http://jellyfin:8096`, `http://seerr:5055`, `http://vaultwarden:80`, `http://homepage:3000`.
3. Optionnel : ajoute une notification (Telegram, Discord, e-mail, ntfy…) pour être prévenu en cas de panne.

### Vaultwarden (mots de passe) — ⚠ HTTPS obligatoire
Le coffre web de Bitwarden **refuse de fonctionner en HTTP** (sauf depuis le serveur lui-même). La solution la plus simple est **Tailscale**, qui donne aussi l'accès depuis l'extérieur (voir plus bas).

```bash
# après avoir installé Tailscale (section suivante) :
sudo tailscale serve --bg --https=8443 http://localhost:8222
```

1. Tailscale affiche une adresse du type `https://mon-serveur.tailnet-xxxx.ts.net:8443`. Mets-la dans `.env` :
   `VAULTWARDEN_DOMAIN=https://mon-serveur.tailnet-xxxx.ts.net:8443`
2. Relance Vaultwarden : `docker compose up -d vaultwarden`.
3. Ouvre cette adresse et **crée ton compte**.
4. **Ferme les inscriptions** : dans `.env`, mets `VAULTWARDEN_SIGNUPS_ALLOWED=false`, puis relance `docker compose up -d vaultwarden`.
5. Dans l'appli ou l'extension **Bitwarden**, choisis « Auto-hébergé » et mets cette même adresse.

> 🔑 Ce coffre contient tous tes mots de passe : la sauvegarde (voir plus bas) est indispensable.

### Homepage (page d'accueil)
Ouvre `http://IP:3000` : toutes les applis y sont, avec leur état (en marche ou arrêtée).

Pour afficher des statistiques (nombre de films, de photos…) :
1. Crée une clé API dans l'appli voulue :
   - Jellyfin : *Tableau de bord → Clés API*.
   - Immich : *Paramètres du compte → Clés API*.
   - Seerr : *Paramètres → Général*.
2. Mets la clé dans `.env` (`HOMEPAGE_JELLYFIN_KEY=…`, etc.).
3. Décommente le bloc `widget:` correspondant dans `homepage/config/services.yaml`.
4. `docker compose up -d homepage`

---

## 🌍 Accès depuis l'extérieur (Tailscale)

**N'ouvre pas de ports sur ta box.** Utilise plutôt [Tailscale](https://tailscale.com), gratuit pour un usage perso. C'est un réseau privé entre tes appareils.

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

Installe aussi l'appli Tailscale sur ton téléphone et connecte-toi avec le même compte. Tu peux alors utiliser `http://mon-serveur:2283` (Immich), `http://mon-serveur:8096` (Jellyfin), etc., même en 4G.

Dans l'admin Tailscale, active **MagicDNS** et **HTTPS Certificates** (nécessaire pour `tailscale serve` et Vaultwarden).

Pour ouvrir Homepage via son nom Tailscale, ajoute-le dans `.env` :
`HOMEPAGE_ALLOWED_HOSTS=192.168.1.50:3000,localhost:3000,mon-serveur:3000`

---

## 💾 Sauvegardes

Branche un disque externe, puis :

```bash
./scripts/backup.sh /media/$USER/MonDisque/sauvegarde-serveur
```

Le script sauvegarde :
- la base de données Immich ;
- les photos ;
- toutes les configurations, dont Vaultwarden ;
- le fichier `.env`.

Il garde les 14 dernières sauvegardes.

**Automatiser** (tous les jours à 3h du matin) :
```bash
sudo crontab -e
# ajouter la ligne :
0 3 * * * /home/TON_USER/home_server/scripts/backup.sh /mnt/sauvegarde >> /var/log/homeserver-backup.log 2>&1
```

> 📸 Règle d'or : une photo qui n'existe qu'à un seul endroit n'est pas sauvegardée.

---

## 🔄 Commandes utiles

```bash
docker compose ps                  # état des services
docker compose logs -f jellyfin    # voir les journaux d'une appli
docker compose restart immich-server
docker compose down                # tout arrêter
docker compose up -d               # tout (re)démarrer
./scripts/update.sh                # tout mettre à jour
```

---

## 🎬 Accélération matérielle (optionnel)

Si ton PC a un processeur **Intel avec puce graphique intégrée** (Quick Sync), Jellyfin et Immich peuvent l'utiliser pour convertir les vidéos. Ça soulage beaucoup le processeur.

1. Vérifie : `ls /dev/dri` doit afficher `renderD128`.
2. Trouve le numéro du groupe `render` : `getent group render | cut -d: -f3`.
3. Dans `docker-compose.yml`, décommente les lignes `devices:` / `group_add:` de Jellyfin (mets le bon numéro de groupe), puis relance avec `docker compose up -d`.
4. Dans Jellyfin, va dans *Tableau de bord → Lecture → Transcodage*, choisis **Intel QuickSync (QSV)** ou **VAAPI**, et coche les codecs.

---

## 🧰 Dépannage

| Problème | Solution |
|---|---|
| `permission denied` sur docker | `sudo usermod -aG docker $USER`, puis déconnecte-toi et reconnecte-toi |
| Seerr ne démarre pas | `sudo chown -R 1000:1000 /srv/homeserver/appdata/seerr` |
| Homepage affiche « Host validation failed » | Ajoute l'adresse utilisée dans `HOMEPAGE_ALLOWED_HOSTS` (`.env`) |
| Jellyfin ne voit pas les films | Vérifie les droits : `sudo chown -R $USER: /srv/homeserver/media` |
| Vaultwarden : page blanche / erreur crypto | Il faut passer par HTTPS (voir la section Vaultwarden) |
| Immich lent au début | Normal : il analyse les photos (visages, recherche). Ça peut prendre des heures la première fois |

## Roma

Le profil Compose `roma` héberge [webtoon](https://github.com/AdrienDuot/webtoon/tree/codex/mise-en-scene-estia)
sur la branche `codex/mise-en-scene-estia`. Intégrer d’abord les modifications
de l’interface dans cette branche. Les lancements sur PC restent inchangés.

### Première installation sur Ubuntu

Depuis le dossier Home_Server avec le compte habituel (PUID et PGID du .env),
vérifier que SERVER_IP est l’IP LAN fixe de la machine. Prévoir de la place
pour le clone complet, ses médias et une seconde copie temporaire des fichiers.
Vérifier que le port 8000 est libre.

```bash
bash roma/setup.sh
```

Le script utilise curl, Python 3, OpenSSL et ssh-keygen. Il crée une clé SSH
dédiée et un mot de passe dans `$APPDATA/webtoon/keys`, hors du dépôt.
Il récupère les clés d’hôte SSH publiées par GitHub via HTTPS.
Copier **uniquement la clé publique affichée** dans
[webtoon → Settings → Deploy keys → Add deploy key](https://github.com/AdrienDuot/webtoon/settings/keys).
Cocher **Allow write access**. La branche doit accepter les push directs de cette clé.
Réserver les droits de modification du dépôt aux personnes de confiance, car le
bouton Pull exécute le code Python de cette branche avec accès à la clé.

Ajouter `COMPOSE_PROFILES=roma` dans le fichier `.env` existant (ou ajouter
`,roma` aux profils actifs). Puis lancer uniquement Roma et la page d’accueil.

```bash
docker compose config --quiet
docker compose up -d --build webtoon homepage
docker compose logs -f webtoon
```

Le premier clone peut prendre plusieurs minutes. Ouvrir la tuile Roma ou
`http://IP_DU_SERVEUR:8000/roma/`. L’identifiant est **roma**. La commande
pour lire le mot de passe est affichée par le script. Pour changer le mot de passe,
remplacer le contenu de `keys/password` et redémarrer le service.
Avec ce mot de passe, toute personne connectée peut commenter et déployer.

### Accès privé et HTTPS

Ne pas ouvrir le port sur la box. HTTP Basic transmet le mot de passe sans
chiffrement sur le LAN. Préférer HTTPS via Tailscale, notamment en Wi-Fi partagé.

```bash
sudo tailscale serve --bg --https=8444 http://127.0.0.1:8000
```

Dans `.env`, définir les origines exactes sans barre finale ni espaces, en
remplaçant les deux adresses par l’IP du serveur et le nom fourni par Tailscale.

```dotenv
ROMA_ORIGINS=http://192.168.1.50:8000,https://mon-serveur.exemple.ts.net:8444
```

Appliquer avec `docker compose up -d webtoon`, puis ouvrir
`https://mon-serveur.exemple.ts.net:8444/roma/`. Pour désactiver l’accès
LAN direct, retirer la publication du port sur SERVER_IP et conserver celle
sur 127.0.0.1. Adapter alors le lien Homepage à l’adresse HTTPS.

### Synchronisation et dépannage

- Chaque changement de `roma/production/commentaires.json` crée un commit local.
  L’envoi se fait en arrière-plan. En cas de panne, nouvel essai chaque minute.
  Sur le PC, récupérer les commentaires avec `git pull --ff-only` avant de travailler.
- **Pull et redéployer** récupère la branche, vérifie la page et l’API dans
  une copie temporaire, puis relance le serveur. La passerelle reste en place.
  Pour mettre à jour la passerelle elle-même, relancer la commande Compose avec `--build`.
- Si le PC a poussé entre-temps, utiliser Pull pour rejouer les commentaires
  locaux sur le nouveau code. Si les deux côtés ont modifié les commentaires,
  la bascule est bloquée. Sauvegarder le dossier `$APPDATA/webtoon/data`
  avant toute intervention. Consulter `docker compose logs webtoon`.
  Le clone `data/repo` peut être en HEAD détachée. Conserver le commit local
  sur une branche de secours et réconcilier les historiques manuellement avant
  de relancer le service. Ne pas forcer le push ni supprimer le volume.
- Pour tester hors production avec les deux dépôts locaux et les ports 8100–8101
  libres, lancer `WEBTOON=../webtoon python3 roma/test_gateway.py`. Le test crée
  un dépôt Git temporaire et ne contacte pas GitHub.
