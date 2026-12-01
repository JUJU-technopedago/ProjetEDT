# Mise en ligne

L'application tourne en trois conteneurs décrits par `deploy/compose.yaml` :

- `caddy` : seul point d'entrée (ports 80 et 443). Obtient et renouvelle automatiquement le certificat HTTPS (Let's Encrypt) pour `EDT_DOMAIN`, redirige HTTP vers HTTPS, ajoute HSTS (un an) et relaie tout vers `server`.
- `server` : image `ghcr.io/juju-technopedago/projetedt` (FastAPI, un seul worker uvicorn, SPA compilée sur `/`, API sur `/api`). Son port n'est jamais publié. La base SQLite vit dans le volume nommé `edt-data` (`/data/edt.sqlite`).

- `backup` : même image que `server`, lancée en `edt backup daemon`. Chaque jour à `EDT_BACKUP_HOUR` (UTC), copie cohérente de la base, chiffrée (age), envoyée vers un stockage S3 situé dans l'UE ; les copies de plus de `EDT_BACKUP_RETENTION_DAYS` jours sont supprimées (cf. [Sauvegarde et restauration](#sauvegarde-et-restauration)).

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
nano .env          # EDT_DOMAIN=edt.mondomaine.fr ; EDT_IMAGE_TAG=latest ; EDT_BACKUP_* (cf. plus bas)

docker compose pull
docker compose up -d
docker compose ps  # server doit être « healthy », caddy et backup « running »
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

## Établissements

Chaque établissement (Alliance) a ses données isolées ; un compte ne voit que les établissements auxquels il est rattaché, et sans rattachement il voit « Aucun établissement ne vous est encore ouvert ». Créer l'établissement (l'identifiant est affiché), puis y rattacher le compte :

```sh
docker compose exec server edt create-establishment "Alliance de Lyon"   # → identifiant 1
docker compose exec server edt grant --username julien --establishment 1
docker compose exec server edt list-establishments                     # identifiant, nom, comptes
```

`edt revoke --username julien --establishment 1` retire le rattachement ; il prend effet à la requête suivante du compte. `grant` et `revoke` sont idempotents ; un compte ou un établissement inconnu est refusé sans rien écrire. Le nom (80 caractères au plus) n'a pas à être unique.

**Mise à jour vers la version multi-établissements (migration `0002`) :** la migration ne crée aucun établissement ni rattachement. Juste après `docker compose up -d`, lancer `create-establishment` puis `grant` pour chaque compte existant ; d'ici là, le compte voit « Aucun établissement ».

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

4. **Si la version abandonnée avait appliqué une migration**, l'ancienne version ne sait pas lire la base migrée (les migrations ne reviennent jamais en arrière) : `server` s'arrête avec « Base plus récente que le code ». Restaurer la copie faite juste avant la migration :

   ```sh
   docker compose run --rm --no-deps backup ls /data/backups
   ./restore --local pre-migration-<révision>-<horodatage>.sqlite
   ```

   Choisir la plus récente `pre-migration-<révision>-…` dont la révision est celle de la version précédente. Les données saisies depuis la migration sont perdues (elles restent dans la base mise de côté `pre-restore-…`, lisible par la nouvelle version).

Pour suivre de nouveau les mises à jour : remettre `EDT_IMAGE_TAG=latest`.

## Sauvegarde et restauration

### Choisir le stockage (une fois)

Tout stockage **S3 compatible situé dans l'UE** convient ; la **région doit être dans l'UE** (données hébergées dans l'UE). Exemples : Scaleway Object Storage (`fr-par`, `nl-ams`, `pl-waw`), OVHcloud (`gra`, `sbg`), Hetzner (`fsn1`, `nbg1`, `hel1`), AWS (`eu-west-3` Paris, `eu-central-1` Francfort). Quelques Mo suffisent.

1. Créer un compartiment (bucket) **privé** dans une région UE, sans règle de cycle de vie : la purge à `EDT_BACKUP_RETENTION_DAYS` jours est faite par `backup`.
2. Créer une clé d'accès limitée à ce compartiment (lister, lire, écrire, supprimer).
3. Générer la paire de clés de chiffrement age :

   ```sh
   docker compose run --rm --no-deps backup edt backup keygen
   ```

   - La ligne `AGE-SECRET-KEY-1…` est la **clé privée** : la ranger **hors du serveur**, dans le gestionnaire de mots de passe (avec une copie de secours). Elle n'est jamais posée dans `.env`, ni dans Git, ni sur le serveur. **Sans elle, aucune sauvegarde distante ne peut être restaurée.**
   - La ligne `EDT_BACKUP_RECIPIENT=age1…` est la clé publique : elle va dans `.env`. Elle ne permet que de chiffrer.

### Variables (`deploy/.env`)

| Variable | Défaut | Rôle |
|---|---|---|
| `EDT_BACKUP_ENDPOINT_URL` | *(vide : AWS)* | Adresse S3 du fournisseur, ex. `https://s3.fr-par.scw.cloud`. |
| `EDT_BACKUP_REGION` | *(obligatoire)* | Région UE du compartiment, ex. `fr-par`. |
| `EDT_BACKUP_BUCKET` | *(obligatoire)* | Nom du compartiment. |
| `EDT_BACKUP_PREFIX` | `edt/` | Préfixe des objets ; seuls les objets `<préfixe>edt-….sqlite.age` sont purgés. |
| `EDT_BACKUP_ACCESS_KEY_ID` | *(obligatoire)* | Clé d'accès S3. |
| `EDT_BACKUP_SECRET_ACCESS_KEY` | *(obligatoire)* | Secret S3 (jamais journalisé). |
| `EDT_BACKUP_RECIPIENT` | *(obligatoire)* | Clé publique age `age1…`. |
| `EDT_BACKUP_HOUR` | `2` | Heure UTC de la sauvegarde quotidienne (0-23). |
| `EDT_BACKUP_RETENTION_DAYS` | `30` | Les copies plus anciennes sont supprimées, jamais la plus récente. |

Si une variable obligatoire manque, `backup` s'arrête en la nommant (`docker compose logs backup`) ; `server` n'en dépend pas. Après modification de `.env` : `docker compose up -d backup`.

### Fonctionnement et surveillance

- Objet envoyé : `<préfixe>edt-<AAAAMMJJTHHMMSSZ>-<révision>.sqlite.age`, avec la métadonnée `sha256` de la copie en clair. Aucun fichier en clair ne reste sur le serveur.
- Envoi impossible : 3 essais au total (le 2e 1 minute après le 1er, le 3e 5 minutes après le 2e), puis une ligne `"level": "error"` avec `"code": "SAUVEGARDE_ENVOI_ECHOUE"` ; le service réessaie le lendemain. Autres codes : `SAUVEGARDE_COPIE_ECHOUEE` (lecture ou chiffrement de la base), `SAUVEGARDE_PURGE_ECHOUEE` (la sauvegarde du jour reste valable).
- Vérifier : `docker compose logs backup | grep -E 'sauvegarde envoyee|"error"'`, ou `./restore --list`.
- Sauvegarde immédiate (avant une opération délicate) : `docker compose exec backup edt backup run`.

### Restaurer

`deploy/restore` est le **seul** moyen de restaurer. Depuis `deploy/` :

```sh
./restore --list                                     # sauvegardes distantes
./restore --latest                                   # la plus récente
./restore edt/edt-20261130T020000Z-0001.sqlite.age   # une sauvegarde précise
./restore --latest --identity ~/cle-age.txt          # clé privée lue dans un fichier
./restore --local pre-migration-0001-….sqlite        # copie locale de /data/backups
```

- Pour une sauvegarde distante, la clé privée est demandée sans écho (ou lue dans `--identity <fichier>`, à supprimer ensuite) ; elle est transmise au conteneur ponctuel sur son entrée standard et n'est jamais écrite sur le serveur. `--local` n'en a pas besoin.
- Une confirmation est demandée (`--yes` pour l'automatiser).
- Déroulé : arrêt de `server` (et `backup`), téléchargement, déchiffrement, vérification du `sha256` et de `PRAGMA integrity_check`, refus d'une copie d'une version plus récente que l'image en service, mise de côté de la base actuelle dans `/data/backups/pre-restore-<horodatage>.sqlite`, remplacement, relance et attente de l'état `healthy`.
- Copie altérée, mauvaise clé, révision inconnue, copie locale absente : refus explicite, **la base actuelle est intacte** et `server` est relancé tel quel.
- Annuler une restauration : `./restore --local pre-restore-<horodatage>.sqlite`.

Le test de bout en bout (`deploy/restore-test.sh`, en CI) fait l'aller-retour sauvegarde → restauration contre un S3 MinIO local.

## Exploitation

- Journaux (JSON, une ligne par événement, sans nom de professeur, identifiant de connexion, cookie ni secret) : `docker compose logs -f server backup`.
- État : `docker compose ps` (le `HEALTHCHECK` de l'image interroge `GET /`).
- Arrêt : `docker compose down` (les volumes, donc la base et les certificats, sont conservés ; ne **jamais** ajouter `-v`).

## Vérifier l'image en local

Depuis la racine du dépôt, avec Docker :

```sh
docker build -f deploy/Dockerfile -t edt:local .
deploy/smoke-test.sh edt:local
deploy/restore-test.sh edt:local   # sauvegarde puis restauration contre MinIO
docker run --rm -v "$PWD/deploy/Caddyfile:/etc/caddy/Caddyfile:ro" -e EDT_DOMAIN=exemple.fr \
  caddy:2.11 caddy validate --config /etc/caddy/Caddyfile
```
