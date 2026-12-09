# Justfile
set dotenv-load := true
set dotenv-filename := ".env"

default:
    @just --list

# ─────────────────────────────────────────────────────────────────────────────
# Dependencies
# ─────────────────────────────────────────────────────────────────────────────

# Install dependencies
install:
    uv sync

# Install dev dependencies
install-dev:
    uv sync --dev

# After install-dev: use editable supervaizer from monorepo checkout (not for CI; path is relative to supervaize_hello_world/)
# Bare `uv sync` / `uv run` reinstalls the locked release and undoes this. `uv-run` skips that sync while the checkout stays editable.
use-local-supervaizer:
    uv pip install -e ../supervaizer

# Project venv. An editable supervaizer must survive `uv run`, or start/test drop back to the locked release.
[private]
[positional-arguments]
uv-run *args:
    #!/usr/bin/env bash
    set -euo pipefail
    if uv pip show supervaizer 2>/dev/null | grep -q 'Editable project location'; then
        exec uv run --no-sync "$@"
    fi
    exec uv run "$@"

# Dev deps + local editable supervaizer
install-dev-local:
    uv sync --dev
    just use-local-supervaizer

# ─────────────────────────────────────────────────────────────────────────────
# Server
# ─────────────────────────────────────────────────────────────────────────────

start:
    #!/usr/bin/env bash
    set -euo pipefail
    supervaizer start --port 3000 --local

# Needs SUPERVAIZE_API_URL / SUPERVAIZE_API_KEY / SUPERVAIZE_WORKSPACE_ID in the env.
# A Studio running in Docker on this machine calls back through host.docker.internal.
# Set SUPERVAIZER_SERVER_ID to the id Studio already knows, or each run registers a new server and agent.
# Production Studio (supervaizer>=2.0.1): workspace authorization defaults from SUPERVAIZE_API_URL + workspace slug.
# SUPERVAIZER_WORKSPACE_AUTH_ISSUER / _JWKS_URL / _PUBLIC_KEY: If you set any of these variables yourself, the SDK derives none of them. Set the issuer and either the JWKS URL or the public key.
# Another Studio deployment: set SUPERVAIZER_WORKSPACE_AUTH_* from Developer → Environment variables.
# Run with Studio registration (`just start` is local mode: it never registers)
start-studio port="8001":
    #!/usr/bin/env bash
    set -euo pipefail
    export SUPERVAIZER_LOCAL_MODE=false
    just uv-run supervaizer start --port {{port}} --public-url "http://host.docker.internal:{{port}}"

# ─────────────────────────────────────────────────────────────────────────────
# Testing
# ─────────────────────────────────────────────────────────────────────────────

# Run all tests
test:
    just uv-run pytest tests/ -v

# Run a specific test
test-one test_name:
    just uv-run pytest tests/ -k "{{test_name}}" -v

# Always-on hosts (Railway / Render). Vercel uses the ASGI `app` in main.py instead.
cloud_start_command := "supervaizer start --host 0.0.0.0 --port $PORT"

# ─────────────────────────────────────────────────────────────────────────────
# Cloud: Vercel (default release path — ASGI Function, not supervaizer start)
# https://vercel.com/docs/frameworks/backend/fastapi
# ─────────────────────────────────────────────────────────────────────────────

# Push Studio + controller env to Vercel Production (https://vercel.com/docs/environment-variables)
vercel_add_env:
    #!/usr/bin/env bash
    set -euo pipefail
    : "${SUPERVAIZE_API_URL:?}"
    : "${SUPERVAIZE_API_KEY:?}"
    : "${SUPERVAIZE_WORKSPACE_ID:?}"
    : "${SUPERVAIZER_HOST:?}"
    : "${SUPERVAIZER_PORT:?}"
    : "${SUPERVAIZER_SCHEME:?}"
    : "${SUPERVAIZER_PUBLIC_URL:?}"
    : "${SUPERVAIZER_SERVER_ID:?Set the persistent Studio server ID}"
    : "${SUPERVAIZER_API_KEY:?Set the persistent controller API key}"
    : "${SUPERVAIZER_PRIVATE_KEY:?Set the persistent controller RSA private key}"
    printf '%s' "$SUPERVAIZE_API_URL" | vercel env add SUPERVAIZE_API_URL production --force
    printf '%s' "$SUPERVAIZE_API_KEY" | vercel env add SUPERVAIZE_API_KEY production --sensitive --force
    printf '%s' "$SUPERVAIZE_WORKSPACE_ID" | vercel env add SUPERVAIZE_WORKSPACE_ID production --force
    printf '%s' "$SUPERVAIZER_HOST" | vercel env add SUPERVAIZER_HOST production --force
    printf '%s' "$SUPERVAIZER_PORT" | vercel env add SUPERVAIZER_PORT production --force
    printf '%s' "$SUPERVAIZER_SCHEME" | vercel env add SUPERVAIZER_SCHEME production --force
    printf '%s' "$SUPERVAIZER_PUBLIC_URL" | vercel env add SUPERVAIZER_PUBLIC_URL production --force
    printf '%s' "$SUPERVAIZER_SERVER_ID" | vercel env add SUPERVAIZER_SERVER_ID production --force
    printf '%s' "$SUPERVAIZER_API_KEY" | vercel env add SUPERVAIZER_API_KEY production --sensitive --force
    printf '%s' "$SUPERVAIZER_PRIVATE_KEY" | vercel env add SUPERVAIZER_PRIVATE_KEY production --sensitive --force
    for setting in REQUIRED ISSUER JWKS_URL PUBLIC_KEY AUDIENCE LEEWAY_SECONDS; do
        name="SUPERVAIZER_WORKSPACE_AUTH_${setting}"
        if [[ -n "${!name:-}" ]]; then
            printf '%s' "${!name}" | vercel env add "$name" production --force
        fi
    done

# Tag v<version> on origin/main, push the tag, then deploy to Vercel production
deploy:
    #!/usr/bin/env bash
    set -euo pipefail
    version="$(uv version --short)"
    git fetch -q origin
    # The deployed tree must be exactly origin/main, so the tag points at what is live.
    git diff --quiet origin/main || { echo "Working tree differs from origin/main: merge the PR and run 'but pull' first"; exit 1; }
    grep -q "AGENT_VERSION = \"$version\"" supervaizer_control.py || { echo "AGENT_VERSION in supervaizer_control.py is not $version"; exit 1; }
    git tag -a "v$version" -m "v$version" origin/main
    git push origin "v$version"
    vercel --prod

# Redeploy the current version without a new tag
vercel_redeploy:
    vercel --prod

# Test locally with Vercel Functions wiring
vercel_dev:
    vercel dev

# ─────────────────────────────────────────────────────────────────────────────
# Cloud: Railway (always-on). CLI: brew install railway — https://docs.railway.com/guides/cli
# Start command lives in railway.toml (https://docs.railway.com/builds/build-and-start-commands)
# ─────────────────────────────────────────────────────────────────────────────

railway_login:
    railway login

# Create or link a project in this directory (https://docs.railway.com/quick-start)
railway_init:
    railway init

# Generate a public *.up.railway.app domain (https://docs.railway.com/guides/public-networking)
railway_domain:
    railway domain

# Push Studio + controller env; public URL via Railway-provided domain reference
# https://docs.railway.com/guides/variables · https://docs.railway.com/reference/variables
railway_add_env:
    #!/usr/bin/env bash
    set -euo pipefail
    : "${SUPERVAIZE_API_URL:?}"
    : "${SUPERVAIZE_API_KEY:?}"
    : "${SUPERVAIZE_WORKSPACE_ID:?}"
    railway variable set \
        "SUPERVAIZE_API_URL=${SUPERVAIZE_API_URL}" \
        "SUPERVAIZE_API_KEY=${SUPERVAIZE_API_KEY}" \
        "SUPERVAIZE_WORKSPACE_ID=${SUPERVAIZE_WORKSPACE_ID}" \
        'SUPERVAIZER_PUBLIC_URL=https://${{{{RAILWAY_PUBLIC_DOMAIN}}}}' \
        'SUPERVAIZER_HOST=${{{{RAILWAY_PUBLIC_DOMAIN}}}}' \
        SUPERVAIZER_SCHEME=https \
        SUPERVAIZER_PORT=443
    if [[ -n "${SUPERVAIZER_PRIVATE_KEY:-}" ]]; then
        railway variable set "SUPERVAIZER_PRIVATE_KEY=${SUPERVAIZER_PRIVATE_KEY}"
    fi
    if [[ -n "${SUPERVAIZER_SERVER_ID:-}" ]]; then
        railway variable set "SUPERVAIZER_SERVER_ID=${SUPERVAIZER_SERVER_ID}"
    fi
    if [[ -n "${SUPERVAIZER_WORKSPACE_AUTH_ISSUER:-}" ]]; then
        railway variable set "SUPERVAIZER_WORKSPACE_AUTH_ISSUER=${SUPERVAIZER_WORKSPACE_AUTH_ISSUER}"
    fi
    if [[ -n "${SUPERVAIZER_WORKSPACE_AUTH_JWKS_URL:-}" ]]; then
        railway variable set "SUPERVAIZER_WORKSPACE_AUTH_JWKS_URL=${SUPERVAIZER_WORKSPACE_AUTH_JWKS_URL}"
    fi
    if [[ -n "${SUPERVAIZER_WORKSPACE_AUTH_PUBLIC_KEY:-}" ]]; then
        railway variable set "SUPERVAIZER_WORKSPACE_AUTH_PUBLIC_KEY=${SUPERVAIZER_WORKSPACE_AUTH_PUBLIC_KEY}"
    fi

# Upload & deploy current directory
railway_up:
    railway up

railway_redeploy:
    railway redeploy

railway_logs:
    railway logs

railway_open:
    railway open

# Domain + env from .env + deploy (project must already be linked via railway_init)
railway_deploy:
    just railway_domain
    just railway_add_env
    just railway_up

# ─────────────────────────────────────────────────────────────────────────────
# Cloud: Render (always-on). CLI: brew install render — https://render.com/docs/cli
# Create the Web Service in the dashboard first (https://render.com/docs/web-services)
# ─────────────────────────────────────────────────────────────────────────────

render_login:
    render login

# Print Web Service form values (https://render.com/docs/deploy-fastapi · health checks)
render_settings:
    #!/usr/bin/env bash
    set -euo pipefail
    echo "Language:       Python 3"
    echo "Build Command:  uv sync --frozen --no-dev"
    echo "Start Command:  {{cloud_start_command}}"
    echo "Health Check:   /.well-known/health"
    echo "PYTHON_VERSION: from .python-version (or set env PYTHON_VERSION)"
    echo "Then set SUPERVAIZER_PUBLIC_URL=https://<service-name>.onrender.com"
    echo "               SUPERVAIZER_HOST=<service-name>.onrender.com"
    echo "               SUPERVAIZER_SCHEME=https SUPERVAIZER_PORT=443"
    echo "Set RENDER_SERVICE_ID in .env for just render_deploy / render_logs."

# Trigger a deploy for RENDER_SERVICE_ID (https://render.com/docs/cli#deploys-create)
render_deploy:
    #!/usr/bin/env bash
    set -euo pipefail
    : "${RENDER_SERVICE_ID:?Set RENDER_SERVICE_ID to the Web Service id from the Render dashboard}"
    render deploys create "$RENDER_SERVICE_ID" --confirm --wait -o text

render_logs:
    #!/usr/bin/env bash
    set -euo pipefail
    : "${RENDER_SERVICE_ID:?Set RENDER_SERVICE_ID to the Web Service id from the Render dashboard}"
    render logs "$RENDER_SERVICE_ID"

# List services in the active workspace (pick an id for RENDER_SERVICE_ID)
render_services:
    render services -o text
