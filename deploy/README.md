# Mise en ligne

L'application tourne en deux conteneurs décrits par `deploy/compose.yaml` :

- `caddy` : seul point d'entrée (ports 80 et 443). Obtient et renouvelle automatiquement le certificat HTTPS (Let's Encrypt) pour `EDT_DOMAIN`, redirige HTTP vers HTTPS, ajoute HSTS (un an) et relaie tout vers `server`.
- `server` : image `ghcr.io/juju-technopedago/projetedt` (FastAPI, un seul worker uvicorn, SPA compilée sur `/`, API sur `/api`). Son port n'est jamais publié. La base SQLite vit dans le volume nommé `edt-data` (`/data/edt.sqlite`).

Les volumes `caddy-data` et `caddy-config` conservent certificats et configuration de Caddy.

> **Ne jamais publier le port du serveur (8000)** (pas de `ports:` sur `server`, pas de `-p`) : seul Caddy doit pouvoir le joindre. Le serveur fait confiance à l'en-tête `X-Forwarded-For` (`--forwarded-allow-ips=*`) ; joignable directement, n'importe qui pourrait falsifier son adresse et contourner la limitation des tentatives de connexion.

## Prérequis

- Un serveur Linux situé dans l'UE (Oracle Cloud Always Free UE en ARM, ou un VPS Linux UE), avec Docker Engine et le plugin Docker Compose v2 (`docker compose version`).
- Un nom de domaine dont l'enregistrement DNS `A` (et `AAAA` si IPv6) pointe vers l'adresse publique du serveur. Vérifier avant le premier lancement : `dig +short edt.exemple.fr`.
- Ports **80** et **443** (TCP, et 443/UDP pour HTTP/3) ouverts vers le serveur : pare-feu du système (`ufw`, `firewalld`) **et** pare-feu de l'hébergeur (liste de sécurité Oracle Cloud, groupe de sécurité…). Le port 80 est nécessaire à Let's Encrypt.
- Si l'image n'est pas publique sur GHCR : `docker login ghcr.io` avec un jeton GitHub ayant le droit `read:packages`.

## Premier lancement

```sh
# Récupérer uniquement le dossier deploy/ (ou cloner le dépôt)
git clone https://github.com/juju-technopedago/projetedt.git
cd projetedt/deploy

# Configuration (jamais commitée)
cp .env.example .env
nano .env          # EDT_DOMAIN=edt.mondomaine.fr ; EDT_IMAGE_TAG=latest

docker compose pull
docker compose up -d
docker compose ps  # server doit être « healthy », caddy « running »
docker compose logs -f caddy   # attendre « certificate obtained successfully »
```

Au démarrage, le serveur crée la base et applique les migrations. Ouvrir `https://<EDT_DOMAIN>` : l'écran de connexion s'affiche.

## Créer le compte

Une seule fois ; le mot de passe est demandé deux fois, sans écho :

```sh
docker compose exec server edt create-account --username julien
```

Pour remplacer le mot de passe (toutes les sessions sont fermées) :

```sh
docker compose exec server edt create-account --reset --username julien
```

## Mettre à jour

Chaque tag de version `vX.Y.Z` poussé sur GitHub publie l'image `X.Y.Z` et `latest` (amd64 et arm64), après les tests et un test de fumée sur chaque architecture. `latest` suit **le dernier tag de version poussé**, pas le plus grand numéro : ne jamais pousser un tag de correctif plus ancien (ex. `v0.1.3`) après un plus récent (ex. `v0.2.0`), sinon `latest` reculerait. Avec `EDT_IMAGE_TAG=latest` (ou en posant la nouvelle version dans `.env`) :

```sh
cd projetedt/deploy
git pull                      # si compose.yaml ou Caddyfile ont changé
docker compose pull
docker compose up -d
docker compose ps
```

Si la nouvelle version contient une migration, le serveur copie d'abord la base dans `/data/backups/pre-migration-<révision>-<horodatage UTC>.sqlite` (les 10 plus récentes sont gardées), puis migre. Si la copie échoue, il ne migre pas et s'arrête : `docker compose logs server` donne la raison.

## Revenir à la version précédente

1. Noter la version actuelle et la précédente (page « Packages » du dépôt GitHub, ou `docker compose images`).
2. Dans `.env`, poser la version précédente, par exemple `EDT_IMAGE_TAG=0.1.0`.
3. Relancer :

   ```sh
   docker compose pull
   docker compose up -d
   ```

4. **Si la version abandonnée avait appliqué une migration**, l'ancienne version ne sait pas lire la base migrée (les migrations ne reviennent jamais en arrière) : il faut restaurer une sauvegarde antérieure à la migration. La procédure de restauration (`deploy/restore`) arrive avec la story 1.5.

Pour suivre de nouveau les mises à jour : remettre `EDT_IMAGE_TAG=latest`.

## Exploitation

- Journaux (JSON, une ligne par événement, sans nom de professeur, identifiant de connexion ni cookie) : `docker compose logs -f server`.
- État : `docker compose ps` (le `HEALTHCHECK` de l'image interroge `GET /`).
- Arrêt : `docker compose down` (les volumes, donc la base et les certificats, sont conservés ; ne **jamais** ajouter `-v`).

## Vérifier l'image en local

Depuis la racine du dépôt, avec Docker :

```sh
docker build -f deploy/Dockerfile -t edt:local .
deploy/smoke-test.sh edt:local
docker run --rm -v "$PWD/deploy/Caddyfile:/etc/caddy/Caddyfile:ro" -e EDT_DOMAIN=exemple.fr \
  caddy:2.11 caddy validate --config /etc/caddy/Caddyfile
```
