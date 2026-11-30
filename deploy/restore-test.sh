#!/usr/bin/env bash
# Test de bout en bout de la sauvegarde et de la restauration :
#   deploy/restore-test.sh <image>   (ex. edt:local)
#
# Pile server + backup + MinIO (compose.yaml + compose.test.yaml) : compte créé,
# « edt backup run », base modifiée, refus d'une mauvaise clé (base intacte),
# « deploy/restore --latest --yes » ; la base restaurée doit être identique à
# l'octet près (sha256 de la copie cohérente) et le compte d'origine se connecter
# (204). Puis retour à la base mise de côté par « deploy/restore --local ».
# Utilisé en local et en CI.
set -euo pipefail
export MSYS_NO_PATHCONV=1 # Git Bash (Windows) : ne pas réécrire /data, /api…

IMAGE="${1:?usage : deploy/restore-test.sh <image>}"
DEPLOY="$(cd "$(dirname "$0")" && pwd)"
PORT="${RESTORE_TEST_PORT:-18001}"
BASE="http://127.0.0.1:${PORT}"
WORK="$(mktemp -d)"
if command -v cygpath >/dev/null 2>&1; then WORK="$(cygpath -m "$WORK")"; fi

export EDT_IMAGE="$IMAGE" RESTORE_TEST_PORT="$PORT"
export COMPOSE_FILE="compose.yaml:compose.test.yaml" COMPOSE_PATH_SEPARATOR=":"
export COMPOSE_PROJECT_NAME="edt-restore-test-$$"
export EDT_DOMAIN="exemple.test"
# Heure de la sauvegarde quotidienne loin de maintenant : le démon ne se déclenche
# pas pendant le test (il ne doit pas créer une copie « plus récente »).
EDT_BACKUP_HOUR="$(( ($(date -u +%-H) + 12) % 24 ))"
export EDT_BACKUP_HOUR
# Une deploy/.env locale ne doit pas fuiter dans le test.
export COMPOSE_ENV_FILES="$WORK/empty.env"
: >"$WORK/empty.env"

USERNAME="restauration"
PASSWORD_1="cheval-agrafe-correct-batterie"
PASSWORD_2="autre-mot-de-passe-tres-long"

compose() {
  (cd "$DEPLOY" && docker compose "$@")
}

cleanup() {
  status=$?
  if [ "$status" -ne 0 ]; then
    echo "--- journaux ---" >&2
    compose logs --no-color server backup >&2 2>&1 || true
  fi
  compose down -v --remove-orphans >/dev/null 2>&1 || true
  rm -rf "$WORK"
  exit "$status"
}
trap cleanup EXIT

fail() {
  echo "ÉCHEC : $*" >&2
  exit 1
}

ok() {
  echo "ok : $*"
}

login() {
  curl -sS -o "$WORK/discard" -w '%{http_code}' \
    -H 'Content-Type: application/json' \
    -d "{\"username\":\"$USERNAME\",\"password\":\"$1\"}" \
    "$BASE/api/auth/login"
}

wait_healthy() {
  local container health=absent
  container="$(compose ps -q server)"
  for _ in $(seq 1 "${RESTORE_HEALTH_TIMEOUT:-120}"); do
    health="$(docker inspect -f '{{.State.Health.Status}}' "$container" 2>/dev/null || echo absent)"
    [ "$health" = healthy ] && return 0
    sleep 1
  done
  fail "server : $health"
}

# Après chaque deploy/restore (réussi ou refusé), backup doit tourner de nouveau.
assert_backup_running() {
  compose ps --status running --services | grep -qx backup || fail "backup non relancé après deploy/restore ($1)"
}

# Python dans un conteneur ponctuel « backup » (boto3 et variables EDT_BACKUP_* disponibles).
s3_python() {
  compose run --rm --no-deps -T backup python -c "
import os, boto3
s3 = boto3.client('s3', endpoint_url=os.environ['EDT_BACKUP_ENDPOINT_URL'],
    region_name=os.environ['EDT_BACKUP_REGION'],
    aws_access_key_id=os.environ['EDT_BACKUP_ACCESS_KEY_ID'],
    aws_secret_access_key=os.environ['EDT_BACKUP_SECRET_ACCESS_KEY'])
bucket = os.environ['EDT_BACKUP_BUCKET']
$1"
}

# sha256 de la copie cohérente (API backup de SQLite) de la base en service.
snapshot_sha() {
  compose exec -T server python -c '
import hashlib, os, sqlite3, tempfile
fd, path = tempfile.mkstemp(suffix=".sqlite"); os.close(fd)
source, target = sqlite3.connect("/data/edt.sqlite"), sqlite3.connect(path)
source.backup(target); target.close(); source.close()
print(hashlib.sha256(open(path, "rb").read()).hexdigest()); os.remove(path)
'
}

# --- Clés age, MinIO, compartiment ----------------------------------------------------
docker run --rm "$IMAGE" edt backup keygen >"$WORK/keygen"
grep '^AGE-SECRET-KEY-1' "$WORK/keygen" >"$WORK/identity.txt" || fail "keygen : clé privée absente"
EDT_BACKUP_RECIPIENT="$(sed -n 's/^EDT_BACKUP_RECIPIENT=//p' "$WORK/keygen")"
[[ "$EDT_BACKUP_RECIPIENT" == age1* ]] || fail "keygen : clé publique absente"
export EDT_BACKUP_RECIPIENT
ok "edt backup keygen"

compose up -d minio >/dev/null
compose run --rm --no-deps -T backup python -c '
import os, time, boto3
s3 = boto3.client("s3", endpoint_url=os.environ["EDT_BACKUP_ENDPOINT_URL"],
    region_name=os.environ["EDT_BACKUP_REGION"],
    aws_access_key_id=os.environ["EDT_BACKUP_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["EDT_BACKUP_SECRET_ACCESS_KEY"])
for attempt in range(60):
    try:
        s3.create_bucket(Bucket=os.environ["EDT_BACKUP_BUCKET"]); break
    except Exception:
        if attempt == 59: raise
        time.sleep(1)
' || fail "création du compartiment MinIO"
ok "MinIO prêt, compartiment créé"

# --- Pile, compte, sauvegarde ----------------------------------------------------------
compose up -d server backup >/dev/null
wait_healthy
ok "server healthy"

# Le démon fait d'abord une sauvegarde de rattrapage (compartiment vide) : attendre
# qu'il soit en attente de l'heure prévue pour qu'elle ne croise pas la suite.
for _ in $(seq 1 60); do
  compose logs --no-color --no-log-prefix backup 2>/dev/null | grep -q '"event": "prochaine sauvegarde"' && break
  sleep 1
done
compose logs --no-color --no-log-prefix backup | grep -q '"event": "prochaine sauvegarde"'   || fail "démon de sauvegarde inactif"
ok "démon de sauvegarde en attente"

printf '%s\n' "$PASSWORD_1" \
  | compose exec -T server edt create-account --username "$USERNAME" --password-stdin >/dev/null
[ "$(login "$PASSWORD_1")" = 204 ] || fail "connexion initiale"
ok "compte créé"

# Objet de plus de 30 jours : la purge de « edt backup run » doit le supprimer du S3.
OLD_OBJECT="edt/edt-20000101T000000Z-0001.sqlite.age"
s3_python "s3.put_object(Bucket=bucket, Key='$OLD_OBJECT', Body=b'ancienne')" || fail "envoi de l'objet ancien"

compose exec -T backup edt backup run >"$WORK/run" || { cat "$WORK/run" >&2; fail "edt backup run"; }
expected="$(sed -n 's/^Sauvegarde envoyée : .*sha256 \([0-9a-f]\{64\}\)).*$/\1/p' "$WORK/run")"
object="$(sed -n 's/^Sauvegarde envoyée : \([^ ]*\) .*$/\1/p' "$WORK/run")"
[ -n "$expected" ] && [ -n "$object" ] || { cat "$WORK/run" >&2; fail "sortie de edt backup run"; }
grep -q '"level": "info".*"event": "sauvegarde envoyee"' "$WORK/run" || fail "ligne info absente"
ok "edt backup run -> $object"

bash "$DEPLOY/restore" --list >"$WORK/list"
grep -q "^$object" "$WORK/list" || { cat "$WORK/list" >&2; fail "deploy/restore --list"; }
if grep -qF "$OLD_OBJECT" "$WORK/list"; then cat "$WORK/list" >&2; fail "objet ancien non purgé"; fi
ok "deploy/restore --list ; objet de plus de 30 jours purgé du S3"

# --- Modification de la base -----------------------------------------------------------
printf '%s\n' "$PASSWORD_2" \
  | compose exec -T server edt create-account --reset --username "$USERNAME" --password-stdin >/dev/null
[ "$(login "$PASSWORD_1")" = 401 ] || fail "le mot de passe d'origine fonctionne encore"
[ "$(snapshot_sha)" != "$expected" ] || fail "base non modifiée"
ok "base modifiée"

# --- Mauvaise clé : refus, base intacte ------------------------------------------------
wrong="$(docker run --rm "$IMAGE" edt backup keygen | grep '^AGE-SECRET-KEY-1')"
if printf '%s\n' "$wrong" | bash "$DEPLOY/restore" --latest --yes >"$WORK/wrong" 2>&1; then
  cat "$WORK/wrong" >&2
  fail "restauration acceptée avec une mauvaise clé"
fi
grep -q "Restauration refusée" "$WORK/wrong" || { cat "$WORK/wrong" >&2; fail "message de refus"; }
assert_backup_running "mauvaise clé"
[ "$(login "$PASSWORD_2")" = 204 ] || fail "base altérée après un refus"
ok "mauvaise clé refusée, base intacte, server relancé"

# --- Restauration --------------------------------------------------------------------
bash "$DEPLOY/restore" --latest --yes --identity "$WORK/identity.txt"
wait_healthy
assert_backup_running "--latest"
actual="$(snapshot_sha)"
[ "$actual" = "$expected" ] || fail "base restaurée différente : $actual au lieu de $expected"
ok "base identique à l'octet près ($actual)"

[ "$(login "$PASSWORD_1")" = 204 ] || fail "connexion avec le compte d'origine après restauration"
[ "$(login "$PASSWORD_2")" = 401 ] || fail "le mot de passe modifié fonctionne encore"
ok "connexion du compte d'origine -> 204"

aside="$(compose exec -T server sh -c 'ls /data/backups' | grep '^pre-restore-.*\.sqlite$' | tail -n 1)"
[ -n "$aside" ] || fail "ancienne base non mise de côté"
ok "ancienne base mise de côté : $aside"

# --- Restauration locale (retour à la base mise de côté) -------------------------------
bash "$DEPLOY/restore" --local "$aside" --yes
assert_backup_running "--local"
[ "$(login "$PASSWORD_2")" = 204 ] || fail "restauration locale"
ok "deploy/restore --local $aside"

if bash "$DEPLOY/restore" --local pre-migration-absente.sqlite --yes >"$WORK/absent" 2>&1; then
  fail "copie locale absente acceptée"
fi
grep -q "introuvable" "$WORK/absent" || { cat "$WORK/absent" >&2; fail "message copie absente"; }
assert_backup_running "--local absente"
ok "copie locale absente refusée"

# --- Journaux ---------------------------------------------------------------------------
compose logs --no-color --no-log-prefix backup >"$WORK/logs" 2>&1
cat "$WORK/run" >>"$WORK/logs"
for secret in "AGE-SECRET-KEY" "cleacces4271" "motsecret9038xyz" "$PASSWORD_1" "$PASSWORD_2"; do
  if grep -qF "$secret" "$WORK/logs"; then fail "secret dans les journaux : $secret"; fi
done
ok "journaux sans clé ni secret"

echo "Test de restauration réussi."
