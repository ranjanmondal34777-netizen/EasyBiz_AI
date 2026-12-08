# EasyBiz AI

An India-first, multi-tenant AI-powered small-business management platform built with FastAPI, PostgreSQL 16, Redis 7, LangGraph, and React 18 + TypeScript.

---

## Architecture Overview (Phases 1–6)

- **Phase 1 — Foundation & Multi-Tenancy:** JWT auth (access + refresh tokens, Argon2id password hashing), business/branch onboarding, RBAC (`owner`, `manager`, `cashier`, `accountant`), `X-Business-ID` tenant isolation (`get_tenant_context`), and immutable `audit_logs`.
- **Phase 2 — Core Operations:** Catalog (`categories`, `units`, `products`), multi-warehouse stock tracking (`stock_balances`, `stock_movements`), POS sales & refunds, customers, and suppliers.
- **Phase 3 — Indian GST Billing & Double-Entry Accounting:** GST tax splitting (`CGST`/`SGST` intra-state vs `IGST` inter-state), tax invoices, PDF generation (ReportLab), payments, credit notes, expenses, and auto-posted double-entry journal ledgers.
- **Phase 4 — AI Foundation:** LangGraph multi-agent orchestration (`executive_agent`, `inventory_agent`, `finance_agent`, `sales_agent`), provider-agnostic Gemini/OpenAI adapter with model fallback & graceful offline-safe mode, persistent runs/tasks/tool traces/token usage, and AI Assistant Chat UI.
- **Phase 5 — Advanced Agents & Human-in-the-Loop Approvals:** Procurement (`supplier_products`, `purchase_orders`), `supplier_agent`, `customer_agent`, `marketing_agent`, `bi_agent`, multi-agent Workflows A–D, idempotent Approval Execution Engine (`/approvals`), simulated notification events, and Approvals + Suppliers/PO UI.
- **Phase 6 — Security Hardening & Production Packaging:** RBAC audit across write endpoints, Redis-backed rate limiting with in-memory fallback (`rate_limit_auth`, `rate_limit_ai`), security headers middleware, secret-sanitized JSON logging, split `/health/live` & `/health/ready` probes, non-root production Dockerfiles, Nginx reverse-proxy, and `docker-compose.prod.yml`.

---

## Local Development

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

---

## Testing & Verification

### Backend Automated Tests (`pytest`)
```bash
cd backend
pytest -v
```

### Frontend TypeScript & Production Build
```bash
cd frontend
npm run build
```

---

## Production Deployment

See [DEPLOYMENT.md](./DEPLOYMENT.md) for `docker-compose.prod.yml` setup, environment hardening, migrations, backups, and security verification.
