# EasyBiz AI

An India-first, multi-tenant SaaS platform for small businesses.

## Phase 1: Foundation

This repository currently implements **Phase 1 (Foundation)**:
- Monorepo structure (`backend/` and `frontend/`)
- Docker Compose for PostgreSQL 16 and Redis 7
- FastAPI + SQLAlchemy 2.0 (async) + Alembic + Pydantic v2
- JWT authentication (access + refresh tokens) with Argon2 password hashing
- Multi-tenant business & branch onboarding (`users`, `businesses`, `branches`, `memberships`, `audit_logs`)
- Strict tenant isolation via `get_tenant_context` (`X-Business-ID` header validation)
- React 18 + TypeScript + Vite + Tailwind CSS + Zustand dashboard shell

## Quick Start

### 1. Environment Variables
```bash
cp .env.example .env
```

### 2. Start PostgreSQL & Redis
```bash
docker compose up -d
```

### 3. Backend Setup & Migrations
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 4. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

### 5. Run Backend Tests
```bash
cd backend
pytest
```
