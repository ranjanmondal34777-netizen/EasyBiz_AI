# EasyBiz AI — Production Deployment Guide

This guide covers building, configuring, migrating, and verifying **EasyBiz AI** in production using Docker Compose.

---

## 1. Prerequisites

- **Docker Engine** (`>= 24.0`) and **Docker Compose v2** (`docker compose version`)
- **PostgreSQL 16** and **Redis 7** (included in `docker-compose.prod.yml`)
- Optional external AI key: `GEMINI_API_KEY` (or `OPENAI_API_KEY`). If omitted, core operations work normally and the AI Assistant degrades gracefully.

---

## 2. Environment Setup

Copy `.env.example` to `.env` at the repository root and configure production values:

```bash
cp .env.example .env
```

Generate a cryptographically random `JWT_SECRET` (minimum 32 characters — startup fails fast when `APP_ENV=production` if a placeholder or short secret is used):

```bash
openssl rand -hex 32
```

Required production variables in `.env`:

| Variable | Description | Example |
|---|---|---|
| `APP_ENV` | Runtime environment (`production` enforces strong secrets) | `production` |
| `JWT_SECRET` | Random >=32 char signing key for access & refresh JWTs | `<64-hex-chars>` |
| `POSTGRES_USER` | PostgreSQL role name | `easybiz` |
| `POSTGRES_PASSWORD` | Strong PostgreSQL password | `<strong-password>` |
| `POSTGRES_DB` | PostgreSQL database name | `easybiz` |
| `CORS_ORIGINS` | Comma-separated allowed browser origins | `https://app.easybiz.in` |
| `RATE_LIMIT_ENABLED` | Enable Redis-backed rate limiting | `true` |
| `RATE_LIMIT_AUTH_PER_MINUTE` | Auth brute-force threshold per IP | `10` |
| `RATE_LIMIT_AI_PER_MINUTE` | AI chat/workflow threshold per business+user | `20` |
| `AI_PROVIDER` | `gemini` (default) or `openai` | `gemini` |
| `GEMINI_API_KEY` | Google Gemini API key | `<secret>` |
| `GEMINI_MODEL` | Primary Gemini model slug | `gemini-3.5-flash-lite` |
| `VITE_API_URL` | Frontend API base path (use `/api/v1` behind Nginx) | `/api/v1` |

---

## 3. Build & Start Production Stack

Validate the Compose configuration first:

```bash
docker compose -f docker-compose.prod.yml config
```

Build and launch all services (`postgres`, `redis`, `backend`, `frontend`):

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

The backend container automatically runs `alembic upgrade head` on startup before launching Gunicorn with Uvicorn workers as non-root `appuser`.

---

## 4. Database Migrations & Verification

Inspect migration state:

```bash
docker compose -f docker-compose.prod.yml exec backend alembic current
```

Verify liveness and readiness probes:

```bash
# Fast process liveness (200 OK)
curl -fsS http://localhost/api/v1/../health/live || curl -fsS http://localhost:8000/health/live

# Inside Compose network (verifies PostgreSQL SELECT 1 and Redis PING)
docker compose -f docker-compose.prod.yml exec backend \
  python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health/ready').read().decode())"
```

---

## 5. Backups & Restore

Create a timestamped compressed PostgreSQL backup:

```bash
docker compose -f docker-compose.prod.yml exec -T postgres \
  pg_dump -U "${POSTGRES_USER:-easybiz}" -d "${POSTGRES_DB:-easybiz}" -Fc > "easybiz_$(date +%F_%H%M).dump"
```

Restore from backup:

```bash
cat easybiz_backup.dump | docker compose -f docker-compose.prod.yml exec -T postgres \
  pg_restore -U "${POSTGRES_USER:-easybiz}" -d "${POSTGRES_DB:-easybiz}" --clean --if-exists
```

---

## 6. Production Security Checklist

- [ ] `APP_ENV=production` and `JWT_SECRET` >= 32 random characters.
- [ ] `.env` is excluded from Git and Docker build contexts (`.gitignore` / `.dockerignore`).
- [ ] `CORS_ORIGINS` restricted strictly to production HTTPS origins.
- [ ] TLS termination configured in front of Nginx (e.g., Caddy, Cloudflare, or ALB/Let's Encrypt) with HSTS enabled.
- [ ] `POSTGRES_PASSWORD` rotated and database port (`5432`) kept unexposed externally (internal `easybiz_net` only in `docker-compose.prod.yml`).
- [ ] `RATE_LIMIT_ENABLED=true` with Redis healthy (`GET /health/ready` reports `"redis": "ok"`).
- [ ] Regular encrypted off-site backups scheduled for `easybiz_postgres_prod_data`.
