---
title: 'Story 1.5 : Sauvegarder chaque jour et savoir restaurer'
type: 'feature'
created: '2026-11-30'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'ab6fe1b15213ab3db57de26cdd3a9ba8673e1cda'
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** La base ne vit que sur le volume du serveur : une panne de disque, une instance Oracle récupérée ou un `down -v` font tout perdre, et le retour arrière après une migration documenté en 1.4 n'a aucune restauration (NFR durabilité, AD-14).

**Approach:** Un service `backup` (même image que `server`) fait chaque jour une copie cohérente de la base, la chiffre au format `age`, l'envoie vers un stockage S3 situé dans l'UE (`EDT_BACKUP_*`) et supprime les copies de plus de 30 jours ; `deploy/restore` restaure une copie distante (ou une copie locale d'avant migration) à l'identique et redémarre l'application ; la CI fait un aller-retour complet contre un S3 de test.

## Boundaries & Constraints

**Always:**
- **Hexagonal :** port `BackupStorage` (`put`, `list`, `get`, `delete`) dans `domain/ports` ; adaptateur S3 `adapters/storage/s3.py` (`boto3`, seul module autorisé à l'importer — contrat import-linter) ; chiffrement `adapters/crypto/age.py` (`pyrage`, idem) ; cas d'usage `application/backup.py` (sauvegarder, purger, restaurer) ; copie cohérente réutilisant l'API `backup` de SQLite de `adapters/db/backup.py`.
- **Configuration `EDT_BACKUP_*`** lue dans `config.py` : `ENDPOINT_URL`, `REGION`, `BUCKET`, `PREFIX` (défaut `edt/`), `ACCESS_KEY_ID`, `SECRET_ACCESS_KEY`, la clé de chiffrement (voir décision), `HOUR` (heure UTC, défaut `2`), `RETENTION_DAYS` (défaut `30`). Le service refuse de démarrer si une variable obligatoire manque, en nommant la variable (sans jamais afficher un secret).
- **Objet :** `<PREFIX>edt-<AAAAMMJJTHHMMSSZ>-<révision>.sqlite.age`, métadonnée `sha256` de la copie en clair ; aucun fichier en clair laissé après l'envoi.
- **Planification :** `edt backup daemon` (commande du service `backup`) attend l'heure `HOUR`, lance une sauvegarde puis la purge, recommence le lendemain ; 3 essais d'envoi espacés (1, 5, 15 min). `edt backup run` fait une sauvegarde immédiate (manuelle et CI).
- **Purge :** supprime les objets du préfixe de plus de `RETENTION_DAYS` jours d'après l'horodatage du nom ; ne touche à rien d'autre ; ne supprime jamais la copie la plus récente.
- **Échec :** chaque échec (envoi, chiffrement, lecture de la base, purge) produit une ligne JSON `level=error` avec un code du registre : `SAUVEGARDE_ENVOI_ECHOUE`, `SAUVEGARDE_COPIE_ECHOUEE`, `SAUVEGARDE_PURGE_ECHOUEE` (catalogue `codes.*` complété) ; le démon continue (prochain essai le lendemain). Succès : une ligne `info` (objet, taille, durée).
- **Restauration :** `deploy/restore` (script shell sur l'hôte, depuis `deploy/`) : `deploy/restore --list`, `deploy/restore --latest`, `deploy/restore <objet>`, `deploy/restore --local <fichier de /data/backups>`. Il arrête `server`, lance `edt backup restore …` dans un conteneur ponctuel sur le volume, puis relance `server` et attend `healthy`. `edt backup restore` : télécharge, déchiffre, vérifie le `sha256` et `PRAGMA integrity_check`, refuse une copie dont la révision est inconnue du code (`DatabaseNewerThanCodeError` de 1.4), met la base actuelle de côté (`/data/backups/pre-restore-<horodatage>.sqlite`), remplace `edt.sqlite` et supprime `-wal`/`-shm`. Demande une confirmation (`--yes` pour l'automatiser).
- **CI :** job `restauration` : pile `server` + `backup` + MinIO (surcharge `deploy/compose.test.yaml`), compte créé, `edt backup run`, base modifiée, `deploy/restore --latest --yes`, vérification que la base est identique à l'octet près (sha256 de la copie cohérente) et que la connexion avec le compte d'origine renvoie 204 ; échec du job sinon.
- **Documentation :** `deploy/README.md` : choix d'un fournisseur S3 dans l'UE (région UE obligatoire), variables, garde de la clé hors du serveur, restauration et retour arrière après migration (remplace la mention « story 1.5 »).

**Décisions de Julien (2026-11-30) :**
- Chiffrement par **paire de clés age** : seule la clé publique est sur le serveur (`EDT_BACKUP_RECIPIENT`, `age1…`) ; la clé privée reste hors du serveur (gestionnaire de mots de passe). `deploy/restore` la demande pour une copie distante : `--identity <fichier>` (monté en lecture seule dans le conteneur ponctuel, jamais copié sur le volume) ou, à défaut, saisie masquée sur l'entrée standard ; `--local` n'en a pas besoin. `edt backup keygen` affiche une nouvelle paire (clé privée à ranger, clé publique pour `.env`) ; la documentation l'explique.
- Spécification gardée en un seul bloc (~2 300 tokens).
- Envoi : **3 essais au total** (le deuxième 1 min après le premier, le troisième 5 min après le deuxième), puis `SAUVEGARDE_ENVOI_ECHOUE` (décision après revue).

**Never:** sauvegarde sans chiffrement ; clé ou secret dans les journaux ou dans Git ; restauration par un autre chemin que `deploy/restore` ; règle de cycle de vie propre à un fournisseur ; anonymisation RGPD (epic 2).

## I/O & Edge-Case Matrix

| Scénario | Entrée / État | Résultat attendu | Erreur |
|---|---|---|---|
| Sauvegarde | `edt backup run`, base existante | objet `.age` envoyé, `sha256` en métadonnée, ligne `info` | — |
| Envoi impossible | S3 injoignable ou refus | 3 essais, puis ligne `error` `SAUVEGARDE_ENVOI_ECHOUE`, code de sortie ≠ 0 (`run`) ; le démon continue | — |
| Purge | objets de 31 et 29 jours | le premier supprimé, le second gardé | échec → `SAUVEGARDE_PURGE_ECHOUEE`, la sauvegarde reste réussie |
| Purge prudente | seule copie restante vieille de 40 jours | gardée | — |
| Config manquante | `EDT_BACKUP_BUCKET` absent | le service s'arrête en nommant la variable | — |
| Restauration | `deploy/restore --latest --yes` | base identique à l'octet près, ancienne base mise de côté, `server` relancé et `healthy` | — |
| Copie altérée | `sha256` différent ou `integrity_check` en échec | refus, base actuelle intacte | message explicite |
| Mauvaise clé | clé ne déchiffrant pas l'objet | refus, base actuelle intacte | message explicite |
| Copie trop récente | révision inconnue du code | refus (`DatabaseNewerThanCodeError`), base intacte | — |
| Restauration locale | `--local pre-migration-0001-….sqlite` | restaurée depuis `/data/backups` | fichier absent → refus |
| Journaux | toute opération | JSON, sans clé, secret ni contenu de la base | — |

</frozen-after-approval>

## Code Map

- `server/src/edt/adapters/db/backup.py` -- copie cohérente (`sqlite3.backup` vers `.partial` puis renommage), `list_backups`, `_revision` : à réutiliser pour la copie quotidienne et la mise de côté avant restauration (préfixe `pre-restore-`, hors rétention avant migration).
- `server/src/edt/adapters/db/engine.py` -- `DatabaseNewerThanCodeError`, détection de révision inconnue (`ScriptDirectory`) : réutiliser pour valider une copie avant restauration.
- `server/src/edt/cli.py` -- sous-commandes argparse (`create-account`) ; `CliError` ; `configure_logging()` ; ajouter `backup run|daemon|restore|list`.
- `server/src/edt/config.py` -- `Settings` frozen+slots, lecture unique ; ajouter un sous-objet ou des champs `backup_*` (lecture paresseuse : `server` n'exige pas les variables de sauvegarde).
- `server/src/edt/domain/codes.py` + `i18n/fr.json` -- registre et catalogue (test bidirectionnel `test_codes_catalogue.py`).
- `server/src/edt/domain/ports.py` -- ports existants (`AccountRepository`, `Clock`…) : ajouter `BackupStorage`, `Encryptor`.
- `server/pyproject.toml` -- dépendances `boto3`, `pyrage` ; contrats import-linter « `boto3` seulement dans `adapters.storage` », « `pyrage` seulement dans `adapters.crypto` » ; ajouter ces modules aux listes `forbidden` existantes.
- `deploy/compose.yaml` -- ajouter `backup` (même image, `command: ["edt", "backup", "daemon"]`, volume `edt-data`, `EDT_BACKUP_*` depuis `.env`, journaux plafonnés) ; `deploy/.env.example`.
- `deploy/smoke-test.sh` -- conserver ; le test de restauration est un script distinct (`deploy/restore-test.sh`) appelé par la CI.
- `.github/workflows/ci.yml` -- job `image` construit déjà `edt:ci` : y ajouter (ou dans un job dépendant) la restauration avec MinIO ; `release.yml` l'hérite via `workflow_call`.
- `deploy/README.md` -- section « Revenir à la version précédente », étape 4, à réécrire avec `deploy/restore --local`.

## Tasks & Acceptance

**Execution:**
- [x] `server/pyproject.toml`, `uv.lock` -- `boto3`, `pyrage`, contrats import-linter.
- [x] `server/src/edt/domain/ports.py`, `domain/codes.py`, `i18n/fr.json` -- ports et codes.
- [x] `server/src/edt/config.py` -- réglages `EDT_BACKUP_*` validés à la demande.
- [x] `server/src/edt/adapters/storage/s3.py`, `adapters/crypto/age.py` -- adaptateurs.
- [x] `server/src/edt/application/backup.py` -- sauvegarder (copie, chiffrement, envoi, 3 essais), purger, restaurer (vérifications, mise de côté, remplacement).
- [x] `server/src/edt/cli.py` -- `edt backup run|daemon|list|restore`.
- [x] `deploy/compose.yaml`, `deploy/.env.example`, `deploy/restore`, `deploy/compose.test.yaml`, `deploy/restore-test.sh` -- service, script, test de bout en bout avec MinIO.
- [x] `.github/workflows/ci.yml` -- étape de restauration.
- [x] `deploy/README.md`, `README.md` -- procédure et variables.
- [x] `server/tests/` -- une ligne de la matrice par test (stockage en mémoire et horloge factices ; « Restauration » de bout en bout couverte par `restore-test.sh`).

**Acceptance Criteria:**
- Given Docker en local, when `deploy/restore-test.sh edt:local`, then l'aller-retour sauvegarde → restauration passe.
- Given la CI, when elle tourne, then pytest, import-linter, SPA, contrat, image, fumée et restauration passent.

## Implementation Notes

- **Essais d'envoi :** 3 essais au total (décision de Julien après revue) : `RETRY_DELAYS = (60, 300)` dans `application/backup.py` (2e essai 1 min après le 1er, 3e 5 min après le 2e).
- **`--identity <fichier>` :** le fichier est lu par `deploy/restore` sur l'hôte et transmis au conteneur ponctuel sur l'entrée standard (`edt backup restore --identity-stdin`), au lieu d'un montage en lecture seule : le conteneur tourne en uid 10001 et ne pourrait pas lire un fichier de clé en mode 600 appartenant à l'utilisateur de l'hôte. L'intention est respectée (jamais copiée sur le volume ni journalisée). `edt backup restore --identity <fichier>` existe aussi pour un usage direct.
- **Ports :** en plus de `BackupStorage` et `Encryptor`, `Decryptor` et `BackupDatabase` (copie cohérente, validation, mise de côté et remplacement), implémenté par `adapters/db/snapshot.py` qui réutilise `consistent_copy` (extrait de `adapters/db/backup.py`) et `_check_revision_known` de `engine.py`.
- **`deploy/restore`** arrête et relance aussi `backup` s'il tournait (pas de sauvegarde pendant le remplacement).
- **`edt backup run`** purge aussi après la sauvegarde (même cycle que le démon) ; son code de sortie ne dépend que de la sauvegarde.
- **MinIO :** les images officielles `minio/minio` ne sont plus téléchargeables ; `compose.test.yaml` utilise le fork communautaire `pgsty/minio:RELEASE.2026-08-04T00-00-00Z` (test seulement).
- **Octet près :** vérifié dans `restore-test.sh` en comparant le sha256 de la copie cohérente de la base en service (après relance, avant toute connexion) au sha256 renvoyé par `edt backup run`.

## Spec Change Log

## Review Triage Log

| # | Source | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|---|
| 1 | edge | Base actuelle corrompue : la mise de côté par l'API `backup` échoue, donc la restauration est impossible — alors que c'est le premier cas où l'on restaure | high | `install()` lève `BackupRejectedError` si `consistent_copy` échoue | patch |
| 2 | blind | La purge tourne même quand la sauvegarde du jour a échoué : en cas de panne d'envoi prolongée, il ne reste qu'une copie de plus en plus vieille | medium | `run_cycle` et `_backup_run` purgent sans condition | patch |
| 3 | blind, edge | Heure de sauvegarde manquée (redémarrage, mise à jour, restauration) jamais rattrapée : la journée est perdue | medium | `run_daemon` attend toujours la prochaine `HOUR` future | patch |
| 4 | blind, edge | `validate()` accepte une base SQLite sans `alembic_version` (fichier vide, base étrangère) et l'installe | medium | `_check_revision_known(None)` ne refuse rien | patch |
| 5 | edge | `deploy/restore` interrompu (Ctrl-C, erreur) entre l'arrêt et la relance : application arrêtée sans message | medium | Aucun `trap` après `docker compose stop` | patch |
| 6 | blind | Clé passée par un tube : seule la première ligne est lue ; un fichier de clé age commence par des commentaires → refus | medium | `IFS= read -r key` hors terminal | patch |
| 7 | verif | Le test de restauration ne vérifie pas que `backup` tourne de nouveau après `deploy/restore` | medium | La ligne « prochaine sauvegarde » du premier démarrage suffit au `grep` | patch |
| 8 | verif, blind | La purge réelle sur S3 (`S3BackupStorage.delete`) n'est jamais exercée | medium | Une seule sauvegarde dans `restore-test.sh` ; tests pytest en mémoire | patch |
| 9 | blind, edge | Deux restaurations dans la même seconde : la première copie `pre-restore-` est écrasée | low | Horodatage à la seconde ; correction directe (`%f`) | patch |
| 10 | blind | Restauration : message de `DatabaseNewerThanCodeError` propre à la migration, contradictoire avec « base intacte » ; import d'une fonction privée | low | `snapshot.py` importe `_check_revision_known` | patch |
| 11 | edge | Modes contradictoires (`obj --latest`, `--local f --latest`) : le dernier gagne en silence | low | Contrôle `[ -z "$mode" ]` seulement pour l'objet | patch |
| 12 | edge | `OSError` (disque plein, droits) pendant la restauration : trace brute | low | `cli.py` n'attrape pas `OSError` | patch |
| 13 | edge | `encrypted.stat()` hors du `try` : trace brute sans code | low | `application/backup.py` | patch |
| 14 | blind | `EDT_BACKUP_PREFIX=edt` (sans `/`) produit `edtedt-…` | low | Préfixe non normalisé | patch |
| 15 | blind | Test de fuite : la clé d'accès de test est une sous-chaîne du nom du compartiment, donc absente de la liste interdite | low | `edt-test` pour les deux | patch |
| 16 | blind | Aucune alerte en cas d'échec (seulement des journaux) | false | Décision d'architecture : pas d'astreinte, journaux stdout ; la spec demande la journalisation | rejet |
| 17 | blind | Un serveur compromis peut supprimer toutes les copies (droit de suppression) | medium | Réel ; parade côté fournisseur (versionnage, verrouillage d'objets), à documenter | defer |
| 18 | blind, edge | Région UE non contrôlée dans le code | false | Choix de la spec : documentée (noms de région trop variables) | rejet |
| 19 | blind | Écriture de `install()` sans `fsync` du dossier ; `-wal` supprimé avant le renommage | low | La copie mise de côté contient ces données ; serveur arrêté | rejet (low) |
| 20 | blind | Pas de commande de vérification d'une sauvegarde sans l'installer | medium | Utile pour un exercice de restauration ; hors des critères | defer |
| 21 | blind | Adaptateur S3 sans tests unitaires | low | Couvert de bout en bout par MinIO (avec le n° 8) | rejet (low) |
| 22 | blind | Imports au milieu de `test_config.py`, paramètre inutilisé | low | Hygiène | rejet (low) |
| 23 | blind | Image MinIO non officielle, sans empreinte | low | CI seulement, identifiants de test | rejet (low) |
| 24 | blind, edge | Copies `pre-restore-` jamais purgées | low | Restaurations rares | rejet (low) |
| 25 | edge | `edt backup restore` lancé directement pendant que `server` tourne | low | La spec impose `deploy/restore`, qui arrête `server` | rejet (low) |
| 26 | edge | Dossier `.backup-*` en clair laissé après un `SIGKILL` | low | La base en clair est déjà sur le même volume | rejet (low) |
| 27 | edge | `RESTORE_HEALTH_TIMEOUT` non numérique | low | Variable interne au test | rejet (low) |
| 28 | edge | La copie la plus récente est gardée même au-delà de 30 jours | false | Exigé par la spec (« ne supprime jamais la copie la plus récente ») | rejet |
| 29 | edge | 4 envois au total (1 + 3 nouveaux essais), ~21 min d'attente | low | Ambiguïté de « 3 essais espacés (1, 5, 15 min) » tranchée par Julien (2026-11-30) : 3 essais au total, espacés de 1 puis 5 min | patch |
| 30 | verif | Le gestionnaire SIGTERM du démon n'est pas vérifié | low | Effet : ~10 s d'arrêt puis SIGKILL | defer |

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `docker build -f deploy/Dockerfile -t edt:local . && deploy/smoke-test.sh edt:local && deploy/restore-test.sh edt:local` -- passe.
- `cd deploy && EDT_DOMAIN=exemple.fr docker compose config --quiet` -- valide.
