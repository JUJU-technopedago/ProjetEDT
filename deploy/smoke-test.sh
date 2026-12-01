#!/usr/bin/env bash
# Test de fumée de l'image : deploy/smoke-test.sh <image>   (ex. edt:local)
#
# Lance un conteneur sans base : migrations appliquées, SPA servie avec CSP,
# /api protégée, repli index.html, 404 JSON sous /api, journaux JSON, non root,
# HEALTHCHECK sain, CLI d'administration fonctionnelle. Utilisé en local et en CI.
set -euo pipefail
export MSYS_NO_PATHCONV=1 # Git Bash (Windows) : ne pas réécrire /data, /api…

IMAGE="${1:?usage : deploy/smoke-test.sh <image>}"
PORT="${SMOKE_PORT:-18000}"
# SMOKE_PLATFORM (ex. linux/arm64) : architecture de l'image à lancer (QEMU en CI).
PLATFORM_ARGS=()
if [ -n "${SMOKE_PLATFORM:-}" ]; then PLATFORM_ARGS=(--platform "$SMOKE_PLATFORM"); fi
HEALTH_TIMEOUT="${SMOKE_HEALTH_TIMEOUT:-60}"
NAME="edt-smoke-$$"
BASE="http://127.0.0.1:${PORT}"
WORK="$(mktemp -d)"
# Git Bash : curl et docker sont des programmes Windows, qui ne lisent pas /tmp.
if command -v cygpath >/dev/null 2>&1; then WORK="$(cygpath -m "$WORK")"; fi

cleanup() {
  status=$?
  if [ "$status" -ne 0 ]; then
    echo "--- journaux du conteneur ---" >&2
    docker logs "$NAME" >&2 2>&1 || true
  fi
  docker rm -f "$NAME" >/dev/null 2>&1 || true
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

# get <chemin> -> écrit $WORK/body et $WORK/headers, renvoie le statut sur stdout.
get() {
  curl -sS -o "$WORK/body" -D "$WORK/headers" -w '%{http_code}' "$BASE$1"
}

header() {
  # Valeur d'un en-tête (insensible à la casse), sans le retour chariot final.
  grep -i "^$1:" "$WORK/headers" | head -n 1 | cut -d' ' -f2- | tr -d '\r'
}

# Le port n'est publié que pour ce test, et seulement sur 127.0.0.1.
docker run -d "${PLATFORM_ARGS[@]}" --name "$NAME" -p "127.0.0.1:${PORT}:8000" "$IMAGE" >/dev/null

echo "Attente du HEALTHCHECK…"
for _ in $(seq 1 "$HEALTH_TIMEOUT"); do
  health="$(docker inspect -f '{{.State.Health.Status}}' "$NAME" 2>/dev/null || echo absent)"
  [ "$health" = "healthy" ] && break
  [ "$(docker inspect -f '{{.State.Running}}' "$NAME")" = "true" ] || fail "le conteneur s'est arrêté"
  sleep 1
done
[ "$health" = "healthy" ] || fail "HEALTHCHECK : $health"
ok "HEALTHCHECK sain"

uid="$(docker exec "$NAME" id -u)"
[ "$uid" != "0" ] || fail "le serveur tourne en root"
ok "utilisateur non root ($uid)"

revision="$(docker exec "$NAME" python -c "import sqlite3; print(sqlite3.connect('/data/edt.sqlite').execute('SELECT version_num FROM alembic_version').fetchone()[0])")"
[ -n "$revision" ] || fail "migrations non appliquées"
ok "migrations appliquées (révision $revision)"

status="$(get /)"
[ "$status" = "200" ] || fail "/ -> $status"
grep -q '<div id="root">' "$WORK/body" || fail "/ ne sert pas index.html"
csp="$(header content-security-policy)"
[[ "$csp" == *"default-src 'self'"* && "$csp" == *"script-src 'self'"* && "$csp" == *"frame-ancestors 'none'"* ]] \
  || fail "CSP incomplète : $csp"
[ "$(header cache-control)" = "no-cache" ] || fail "index.html : Cache-Control $(header cache-control)"
cp "$WORK/body" "$WORK/index.html"
ok "/ -> 200, SPA avec CSP"

asset="$(grep -o '/assets/[^"]*\.js' "$WORK/index.html" | head -n 1)"
[ -n "$asset" ] || fail "aucun script compilé référencé dans index.html"
status="$(get "$asset")"
[ "$status" = "200" ] || fail "$asset -> $status"
[ "$(header cache-control)" = "public, max-age=31536000, immutable" ] || fail "$asset : cache $(header cache-control)"
ok "$asset -> 200, immutable"

status="$(get /etablissement)"
[ "$status" = "200" ] || fail "/etablissement -> $status"
cmp -s "$WORK/body" "$WORK/index.html" || fail "/etablissement ne renvoie pas index.html"
ok "route SPA profonde -> index.html"

status="$(get /api/health)"
[ "$status" = "401" ] || fail "/api/health -> $status"
grep -q '"code":"NON_AUTHENTIFIE"' "$WORK/body" || fail "/api/health : $(cat "$WORK/body")"
ok "/api/health -> 401 JSON"

status="$(get /api/inconnu)"
[ "$status" = "404" ] || fail "/api/inconnu -> $status"
grep -q '"code":"RESSOURCE_INTROUVABLE"' "$WORK/body" || fail "/api/inconnu : $(cat "$WORK/body")"
ok "/api/inconnu -> 404 JSON"

status="$(get /api/docs)"
[ "$status" = "404" ] || fail "/api/docs servie en production ($status)"
ok "documentation de l'API masquée"

printf 'cheval-agrafe-correct-batterie\n' \
  | docker exec -i "$NAME" edt create-account --username fumee --password-stdin >/dev/null \
  || fail "edt create-account"
status="$(curl -sS -o "$WORK/body" -D "$WORK/headers" -w '%{http_code}' \
  -H 'Content-Type: application/json' \
  -d '{"username":"fumee","password":"cheval-agrafe-correct-batterie"}' \
  "$BASE/api/auth/login")"
[ "$status" = "204" ] || fail "connexion -> $status : $(cat "$WORK/body")"
header set-cookie | grep -q '__Host-edt_session=' || fail "connexion sans cookie de session"
ok "edt create-account puis connexion -> 204"

docker exec "$NAME" edt create-establishment "Alliance de fumée" >/dev/null \
  || fail "edt create-establishment"
docker exec "$NAME" edt grant --username fumee --establishment 1 >/dev/null || fail "edt grant"
docker exec "$NAME" edt list-establishments | grep -q "fumee" || fail "edt list-establishments"
ok "edt create-establishment, grant, list-establishments"

# Logo SVG converti en PNG (resvg, Pillow : dépendances natives de l'image).
status="$(curl -sS -o "$WORK/body" -D "$WORK/headers" -w '%{http_code}' \
  -H 'Content-Type: application/json' \
  -d '{"username":"fumee","password":"cheval-agrafe-correct-batterie"}' \
  "$BASE/api/auth/login")"
[ "$status" = "204" ] || fail "connexion (logo) -> $status"
session_cookie="$(header set-cookie | cut -d';' -f1)"
printf '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2 1"><rect width="2" height="1" fill="#0F766E"/></svg>' \
  >"$WORK/logo.svg"
status="$(curl -sS -o "$WORK/body" -w '%{http_code}' -X PUT -H "Cookie: $session_cookie" \
  -H 'Content-Type: image/svg+xml' --data-binary "@$WORK/logo.svg" \
  "$BASE/api/establishments/1/logo")"
[ "$status" = "204" ] || fail "envoi du logo SVG -> $status : $(cat "$WORK/body")"
status="$(curl -sS -o "$WORK/logo.png" -D "$WORK/headers" -w '%{http_code}' -H "Cookie: $session_cookie" \
  "$BASE/api/establishments/1/logo")"
[ "$status" = "200" ] || fail "lecture du logo -> $status"
[ "$(header content-type)" = "image/png" ] || fail "logo : Content-Type $(header content-type)"
head -c 8 "$WORK/logo.png" | od -An -tx1 | tr -d ' \n' | grep -q '^89504e470d0a1a0a$' || fail "logo : pas un PNG"
ok "logo SVG converti en PNG"

# Options proxy d'uvicorn (--proxy-headers --forwarded-allow-ips=*) : le blocage
# porte sur l'adresse de X-Forwarded-For (posé par Caddy en production).
login_from() {
  # Pas /dev/null : sous Git Bash, curl (Windows) ne le connaît pas (MSYS_NO_PATHCONV).
  curl -sS -o "$WORK/discard" -w '%{http_code}' \
    -H 'Content-Type: application/json' -H "X-Forwarded-For: $1" \
    -d "{\"username\":\"fumee\",\"password\":\"$2\"}" \
    "$BASE/api/auth/login"
}
for i in 1 2 3 4 5; do
  status="$(login_from 203.0.113.7 mauvais-mot-de-passe)"
  [ "$status" = "401" ] || fail "échec $i depuis 203.0.113.7 -> $status"
done
status="$(login_from 198.51.100.9 cheval-agrafe-correct-batterie)"
[ "$status" = "204" ] || fail "autre client (198.51.100.9) -> $status"
status="$(login_from 203.0.113.7 cheval-agrafe-correct-batterie)"
[ "$status" = "429" ] || fail "client bloqué (203.0.113.7) -> $status"
ok "X-Forwarded-For : 203.0.113.7 bloqué après 5 échecs, 198.51.100.9 non"

docker logs "$NAME" >"$WORK/logs" 2>&1
docker exec -i "$NAME" python -c '
import json, sys
lines = [l for l in sys.stdin.read().splitlines() if l.strip()]
assert lines, "aucun journal"
events = []
for line in lines:
    try:
        event = json.loads(line)
    except ValueError:
        sys.exit("ligne non JSON : " + line)
    for key in ("ts", "level", "logger", "event"):
        assert key in event, (key, line)
    events.append(event)
access = [e for e in events if e["logger"] == "edt.access"]
assert any(e["path"] == "/etablissement" and e["status"] == 200 for e in access), "accès absent"
assert not any(e["logger"] == "uvicorn.access" for e in events), "journal d’accès uvicorn présent"
text = "\n".join(lines)
for secret in ("fumee", "cheval-agrafe", "edt_session="):
    assert secret not in text, "donnée sensible dans les journaux : " + secret
print(len(lines), "lignes JSON")
' <"$WORK/logs" || fail "journaux"
ok "journaux JSON, sans identifiant ni cookie"

echo "Test de fumée réussi."
