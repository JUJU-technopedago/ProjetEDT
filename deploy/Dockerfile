# syntax=docker/dockerfile:1
# Image unique du serveur : SPA compilée + paquet edt (migrations embarquées).
# Construction depuis la racine du dépôt : docker build -f deploy/Dockerfile .

ARG PYTHON_IMAGE=python:3.14-slim

# --- 1. SPA : Node 26, npm ci && npm run build ---------------------------------
# Plate-forme de construction : le résultat (fichiers statiques) ne dépend pas de l'architecture.
FROM --platform=$BUILDPLATFORM node:26-slim AS spa
WORKDIR /src/app
COPY app/package.json app/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY i18n/ /src/i18n/
COPY app/ ./
RUN npm run build

# --- 2. Serveur : paquet edt installé (non éditable, sans dépendances de dev) ----
FROM ${PYTHON_IMAGE} AS server-build
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON=/usr/local/bin/python3 \
    UV_PROJECT_ENVIRONMENT=/app/venv
WORKDIR /src/server
COPY server/pyproject.toml server/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY server/src ./src
RUN uv sync --locked --no-dev --no-editable

# --- 3. Image finale -------------------------------------------------------------
FROM ${PYTHON_IMAGE}
LABEL org.opencontainers.image.source="https://github.com/juju-technopedago/projetedt" \
      org.opencontainers.image.description="Emploi du temps : serveur FastAPI et SPA"

RUN groupadd --system --gid 10001 edt \
    && useradd --system --uid 10001 --gid edt --home-dir /app --no-create-home edt \
    && mkdir -p /data \
    && chown edt:edt /data

COPY --from=server-build /app/venv /app/venv
COPY --from=spa /src/app/dist /app/spa
COPY deploy/logging.json /app/logging.json

ENV PATH=/app/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    EDT_ENVIRONMENT=production \
    EDT_DATABASE_PATH=/data/edt.sqlite \
    EDT_SPA_DIR=/app/spa

USER edt
WORKDIR /app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --start-interval=2s --retries=3 \
    CMD ["python", "-c", "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/', timeout=4).status == 200 else 1)"]

# Un seul worker, jamais --reload. Seul Caddy joint ce port (jamais publié) :
# X-Forwarded-For réécrit par Caddy donne l'adresse réelle du client.
# ATTENTION : --forwarded-allow-ips=* fait confiance à X-Forwarded-For venant de
# n'importe qui ; publier le port 8000 rendrait l'adresse du client falsifiable
# (et contournerait la limitation des tentatives de connexion). Ne jamais le publier.
CMD ["uvicorn", "edt.web.app:app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "1", \
     "--proxy-headers", "--forwarded-allow-ips=*", \
     "--no-access-log", "--log-config", "/app/logging.json"]
