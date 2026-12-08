<div align="center">

<!-- HERO BANNER -->
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0F172A,50:064E3B,100:10B981&height=220&section=header&text=EasyBiz%20AI&fontSize=54&fontColor=FFFFFF&fontAlignY=38&desc=Autonomous%20Multi-Agent%20Business%20OS%20for%20Indian%20Retail%20%26%20Grocery&descSize=17&descAlignY=62&animation=fadeIn" width="100%" alt="EasyBiz AI Hero Banner" />

<br/>

[![Live Demo](https://img.shields.io/badge/LIVE_DEMO-easy--biz--ai--ashy.vercel.app-10B981?style=for-the-badge&logo=vercel&logoColor=white)](https://easy-biz-ai-ashy.vercel.app)
[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18.3-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Redis-7-DC382D?style=for-the-badge&logo=redis&logoColor=white)](https://redis.io/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-1C3C3C?style=for-the-badge)](https://langchain-ai.github.io/langgraph/)
[![Gemini](https://img.shields.io/badge/Google_Gemini-AI_Engine-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![Docker](https://img.shields.io/badge/Docker-Production%20Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)](./docker-compose.prod.yml)

<p align="center">
  <b>Multi-Tenant SaaS</b> • <b>POS &amp; SKU Inventory</b> • <b>Indian GST (CGST/SGST/IGST)</b> • <b>Double-Entry Ledger</b> • <b>8-Agent AI + HITL Approvals</b>
</p>

[Live Application](https://easy-biz-ai-ashy.vercel.app) · [Tech Stack](#complete-tech-stack) · [Multi-Agent AI](#8-agent-langgraph-orchestration) · [Architecture](#system-architecture) · [Local Setup](#local-development-setup) · [Deploy Guide](#production--cloud-deployment)

</div>

---

## Table of Contents

1. [Overview & Problem Solved](#overview--problem-solved)
2. [Complete Tech Stack](#complete-tech-stack)
3. [Core Modules & Features](#core-modules--features)
4. [8-Agent LangGraph Orchestration](#8-agent-langgraph-orchestration)
5. [System Architecture](#system-architecture)
6. [Database Schema & Migrations](#database-schema--migrations)
7. [Security, Multi-Tenant RBAC & Observability](#security-multi-tenant-rbac--observability)
8. [Project Folder Structure](#project-folder-structure)
9. [Local Development Setup](#local-development-setup)
10. [Testing & Verification](#testing--verification)
11. [Production & Cloud Deployment](#production--cloud-deployment)
12. [Environment Variables Reference](#environment-variables-reference)
13. [API Endpoints Overview](#api-endpoints-overview)

---

## Overview & Problem Solved

**EasyBiz AI** is an India-first, multi-tenant SaaS Business Operating System engineered for retail and grocery SMBs. Store owners typically rely on disconnected spreadsheets, manual billing registers, and guesswork for supplier restocking—causing GST mismatches, unrecorded ledger entries, and frequent stockouts.

EasyBiz AI unifies **deterministic financial accounting** with **safe autonomous AI workflows**:
- **Real-Time Store Operations:** Instant POS checkout (`cash`, `upi`, `card`, `credit`), multi-warehouse SKU stock tracking (`FOR UPDATE` concurrency locks), supplier catalog pricing, and automated Indian GST invoicing (`CGST + SGST` vs `IGST`).
- **Atomic Double-Entry Bookkeeping:** Finalizing invoices, recording payments, issuing credit notes, or logging expenses automatically posts balanced debit/credit entries to the general ledger (`accounts`, `journal_entries`, `journal_lines`).
- **Human-in-the-Loop (HITL) AI Agents:** An 8-agent LangGraph system routes business questions and multi-step operational workflows across read-only analysis and draft proposals—never mutating `purchase_orders`, campaigns, or stock without explicit `owner` / `manager` approval and idempotency keys.
- **Graceful Degradation:** Core operations continue running uninterrupted even if `GEMINI_API_KEY` or `REDIS_URL` is absent or temporarily unreachable.

---

## Complete Tech Stack

<table>
  <thead>
    <tr>
      <th align="left">Layer</th>
      <th align="left">Technologies</th>
      <th align="left">Role in EasyBiz AI</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><b>Frontend UI</b></td>
      <td>React 18.3, TypeScript 5.7, Vite 6, Tailwind CSS, Zustand, Axios, Lucide Icons</td>
      <td>Responsive multi-tenant dashboard, POS terminal, GST invoice builder, supplier pricing drawer, ledger viewer &amp; AI console</td>
    </tr>
    <tr>
      <td><b>Backend API</b></td>
      <td>Python 3.12+, FastAPI, Pydantic v2, Uvicorn / Gunicorn</td>
      <td>Async REST API, dependency-injected RBAC &amp; tenant isolation, structured JSON logs &amp; OpenAPI docs</td>
    </tr>
    <tr>
      <td><b>ORM &amp; Migrations</b></td>
      <td>SQLAlchemy 2.0 (Async), Alembic, Psycopg 3</td>
      <td>Multi-tenant relational modeling, <code>NUMERIC(12,2)</code> currency / <code>NUMERIC(12,3)</code> qty precision &amp; 5 sequential migrations</td>
    </tr>
    <tr>
      <td><b>Database &amp; Cache</b></td>
      <td>PostgreSQL 16 (Docker / Neon.tech), Redis 7 (Optional)</td>
      <td>ACID transactional storage + Redis Lua rate limiting (with automatic in-memory sliding-window fallback)</td>
    </tr>
    <tr>
      <td><b>AI &amp; Agents</b></td>
      <td>LangGraph, LangChain Core, Google Gemini (<code>google-genai</code>), OpenAI fallback</td>
      <td>8 seeded agents, 17 allowlisted service tools, Workflows A–D, token accounting &amp; offline-safe mode</td>
    </tr>
    <tr>
      <td><b>Billing PDFs</b></td>
      <td>ReportLab</td>
      <td>Server-side GST tax invoice PDF generation</td>
    </tr>
    <tr>
      <td><b>Security &amp; Auth</b></td>
      <td>JWT (Access + Refresh Tokens via PyJWT), Argon2id (<code>argon2-cffi</code>)</td>
      <td><code>X-Business-ID</code> workspace isolation, 4-role RBAC, security headers &amp; secret log/audit scrubbing</td>
    </tr>
    <tr>
      <td><b>DevOps &amp; Cloud</b></td>
      <td>Docker, Docker Compose, Nginx 1.27, Vercel, Render, Neon.tech</td>
      <td>Non-root backend image, Nginx SPA + <code>/api/</code> proxy, split health probes &amp; Render Blueprint</td>
    </tr>
    <tr>
      <td><b>Testing</b></td>
      <td>Pytest, pytest-asyncio, HTTPX</td>
      <td>18 automated tests covering Phases 1–6 (multi-tenant isolation, RBAC, GST/ledger, HITL idempotency &amp; 429 rate limits)</td>
    </tr>
  </tbody>
</table>

---

## Core Modules & Features

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>POS &amp; Smart Inventory</h3>
      <ul>
        <li><b>Real-Time Stock Ledger:</b> Tracks opening balances, <code>purchase_in</code>, <code>sale_out</code>, adjustments, and refunds with row-level locking to block overselling.</li>
        <li><b>Reorder Threshold Alerts:</b> Flags low-stock SKUs automatically and computes exact restock gaps.</li>
        <li><b>Supplier Catalog Linking:</b> Maps products to preferred vendors via the <b>Manage Products</b> drawer (supplier SKU, ₹ unit cost, lead time).</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>GST Billing &amp; Double-Entry Ledger</h3>
      <ul>
        <li><b>Indian GST Engine:</b> Auto-computes intra-state (<b>CGST + SGST</b>) vs. inter-state (<b>IGST</b>) tax splits with GSTIN validation and PDF export.</li>
        <li><b>Atomic Accounting:</b> Finalizing invoices, recording payments, or logging expenses automatically posts balanced debit/credit journal vouchers.</li>
        <li><b>Credit Notes &amp; Refunds:</b> Reverses stock and tax liabilities cleanly while preserving immutable audit history.</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>Multi-Tenant Workspaces &amp; HITL</h3>
      <ul>
        <li><b>Strict Tenant Isolation:</b> Scopes every query and tool call via verified <code>X-Business-ID</code> memberships.</li>
        <li><b>Approvals Center (<code>/approvals</code>):</b> Review, approve, or reject AI-drafted Purchase Orders and marketing campaigns with idempotency protection.</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>Observability &amp; Hardening</h3>
      <ul>
        <li><b>Split Health Probes:</b> <code>/health/live</code> and <code>/health/ready</code> verifying PostgreSQL (<code>SELECT 1</code>) and optional Redis status.</li>
        <li><b>Request Tracing &amp; Headers:</b> Attaches <code>X-Request-ID</code>, JSON access logs, <code>X-Content-Type-Options: nosniff</code>, and <code>X-Frame-Options: DENY</code>.</li>
      </ul>
    </td>
  </tr>
</table>

---

## 8-Agent LangGraph Orchestration

EasyBiz AI routes natural-language questions and one-click workflows through an **Executive Agent** (`executive_agent`) supervising **7 domain specialists** across **17 allowlisted service tools**:

### Seeded Agents & Tools

| Agent Slug | Allowed Roles | Allowlisted Tools |
|---|---|---|
| `executive_agent` | `owner`, `manager`, `cashier`, `accountant` | Intent routing &amp; ₹ INR executive synthesis |
| `inventory_agent` | `owner`, `manager`, `cashier` | `get_low_stock_products`, `get_stock_summary`, `get_recent_stock_movements` |
| `finance_agent` | `owner`, `manager`, `accountant` | `get_financial_summary`, `get_outstanding_receivables`, `get_gst_tax_summary`, `get_recent_expenses` |
| `sales_agent` | `owner`, `manager`, `cashier`, `accountant` | `get_sales_overview`, `get_top_selling_products` |
| `supplier_agent` | `owner`, `manager` | `get_suppliers_for_product`, `compare_supplier_prices`, `propose_purchase_order` |
| `customer_agent` | `owner`, `manager`, `cashier`, `accountant` | `get_inactive_customers`, `get_customer_purchase_profile` |
| `marketing_agent` | `owner`, `manager` | `propose_retention_campaign` |
| `bi_agent` | `owner`, `manager`, `accountant` | `compare_period_performance`, `analyze_profit_drivers` |

### Prebuilt Multi-Agent Workflows

| Workflow | Endpoint | Agents Invoked | Human-in-the-Loop Behavior |
|---|---|---|---|
| **A: Low-Stock Purchasing** | `POST /api/v1/ai/workflows/low-stock-purchasing` | `inventory_agent` -> `supplier_agent` | Calculates reorder gaps, compares supplier quotes, writes `'pending'` `create_purchase_order` approval (creates PO only after approval). |
| **B: Daily Financial Report** | `POST /api/v1/ai/workflows/daily-report` | `sales_agent` -> `finance_agent` -> `bi_agent` | Synthesizes daily sales, expenses, receivables, GST totals, and period comparisons. |
| **C: Customer Retention** | `POST /api/v1/ai/workflows/customer-retention` | `customer_agent` -> `marketing_agent` | Identifies dormant customers and drafts `'pending'` `send_marketing_campaign` approval (logs `whatsapp_simulated` notification upon approval). |
| **D: Profit Decline Analysis** | `POST /api/v1/ai/workflows/profit-decline` | `finance_agent` -> `sales_agent` -> `bi_agent` | Correlates revenue shifts, expense spikes, discounts, and stock-outs across comparison periods. |

---

## System Architecture

```mermaid
flowchart LR
    U["React 18 + TypeScript SPA<br/>(Vercel or Nginx)"] -->|HTTPS + Bearer JWT + X-Business-ID| API["FastAPI Backend<br/>(Uvicorn / Gunicorn)"]
    API -->|Rate Limit| R["Redis 7<br/>(Optional In-Memory Fallback)"]
    API -->|SQLAlchemy 2.0 Async + psycopg3| DB["PostgreSQL 16<br/>(Docker or Neon.tech)"]
    API -->|LangGraph Graph| AI["8-Agent Orchestrator<br/>(17 Service Tools)"]
    AI -->|Primary + Model Fallback| LLM["Gemini API / OpenAI API"]
    AI -->|Pending Proposals| HITL["Approval Engine<br/>(Owner/Manager + Idempotency)"]
    HITL -->|Deterministic Execution| DB
```

---

## Database Schema & Migrations

All schema changes are versioned in `backend/migrations/versions/`:

| Migration | Phase | Tables & Seed Data |
|---|---|---|
| `0001_phase1_foundation` | **Phase 1** | `users`, `businesses`, `branches`, `memberships`, `audit_logs` |
| `0002_phase2_core_operations` | **Phase 2** | `categories`, `units`, `products`, `warehouses`, `stock_balances`, `stock_movements`, `customers`, `suppliers`, `sales`, `sale_items`, `refunds` |
| `0003_phase3_billing_and_finance` | **Phase 3** | `invoices`, `invoice_items`, `payments`, `credit_notes`, `expenses`, `accounts`, `journal_entries`, `journal_lines` |
| `0004_phase4_ai_foundation` | **Phase 4** | `agent_definitions` (4 core agents seeded), `agent_runs`, `agent_tasks`, `agent_tool_calls`, `agent_memory`, `ai_usage` |
| `0005_phase5_approvals` | **Phase 5** | `supplier_products`, `supplier_quotations`, `purchase_orders`, `purchase_order_items`, `agent_approvals`, `idempotency_records`, `notification_events` + 4 Phase 5 agents seeded |

---

## Security, Multi-Tenant RBAC & Observability

- **Strict Tenant Context (`get_tenant_context`):** Every business-scoped endpoint extracts `X-Business-ID`, validates active `Membership` and `Business` ownership, and injects `TenantContext(user_id, business_id, role)` down to every repository and AI tool.
- **Role-Based Access Control (`require_roles`):**
  - `owner` / `manager`: Required for invoice finalization, credit notes, manual stock movements, AI approval/rejection, purchase orders, supplier management, and categories/units/products.
  - `owner` / `manager` / `accountant`: Permitted to create chart-of-accounts entries and record expenses.
  - `cashier`: Permitted for POS sales checkout, product/customer lookup, and customer-safe read endpoints; blocked (`403 Forbidden`) from approvals, invoice finalization, stock adjustments, and supplier mutations.
- **Rate Limiting (`backend/app/core/rate_limit.py`):**
  - Auth endpoints (`/auth/login`, `/register`, `/refresh`): `10` requests/minute per client IP (`429` + `Retry-After`).
  - AI endpoints (`/ai/chat`, `/ai/workflows/*`): `20` requests/minute per `(business_id, user_id)`.
- **Secret Hygiene:** `APP_ENV=production` fails fast if `JWT_SECRET` / `APP_SECRET_KEY` is missing, shorter than 32 characters, or uses a placeholder; `JsonLogFormatter` and `AuditRepository.append` redact `password`, `token`, `secret`, `api_key`, and Bearer/API key patterns.

---

## Project Folder Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── agents/          # LangGraph state/graph/orchestrator, Gemini/OpenAI LLM adapter, prompts, 17 tools
│   │   ├── api/v1/          # Versioned routers (auth, businesses, catalog, inventory, parties, sales, billing, finance, ai, approvals, procurement)
│   │   ├── config/          # Settings (Neon URL normalization, prod secret check) & Argon2id/JWT security
│   │   ├── core/            # TenantContext, RBAC permissions, RateLimiter, middleware, JSON logger, exception handlers
│   │   ├── database/        # Async SQLAlchemy engine & base mixins
│   │   ├── models/          # SQLAlchemy 2.0 ORM models across Phases 1–5
│   │   ├── repositories/    # Tenant-scoped data access & sanitized audit log repository
│   │   ├── schemas/         # Pydantic v2 schemas
│   │   └── services/        # Business services (auth, inventory, POS sales, GST billing, finance, approvals, procurement)
│   ├── migrations/          # Alembic async env & 5 schema migrations
│   ├── tests/               # Pytest integration & security suites across Phases 1–6
│   ├── Dockerfile           # Multi-stage non-root Python 3.12 production container
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── layouts/         # DashboardLayout with pending approval badge
│   │   ├── pages/           # Auth, Overview, Inventory, Sales, Billing, Finance, Customers, Suppliers, Approvals, AI Assistant
│   │   ├── services/        # Axios client with Bearer JWT, X-Business-ID & refresh interceptors
│   │   ├── stores/          # Zustand auth & active business store
│   │   ├── types/           # TypeScript API contracts
│   │   └── utils/           # INR currency, IST date/time & quantity helpers
│   ├── Dockerfile           # Multi-stage Node 20 -> Nginx 1.27 SPA + /api/ reverse proxy
│   └── nginx.conf
├── docker-compose.yml       # Local PostgreSQL 16 + Redis 7
├── docker-compose.prod.yml  # Full production stack (postgres, redis, backend, frontend)
├── render.yaml              # Render web service blueprint (backend + Alembic migrate)
├── DEPLOYMENT.md            # Production Docker, migrations, backups & security checklist
└── .env.example             # Root env template (plus backend/.env.example & frontend/.env.example)
```

---

## Local Development Setup

### 1. Environment Variables
```bash
cp .env.example .env
```
*(Set `GEMINI_API_KEY` in `.env` for live Gemini responses, or leave blank to use offline-safe fallback mode.)*

### 2. Start PostgreSQL 16 & Redis 7
```bash
docker compose up -d
```

### 3. Backend Setup & Migrations
```bash
cd backend
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows:     .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```
Interactive API documentation is served at `http://localhost:8000/docs`.

### 4. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Testing & Verification

### Backend Automated Suite (`pytest`)
Tests run against an isolated `easybiz_test` PostgreSQL database created and cleaned automatically by `backend/tests/conftest.py`:
```bash
cd backend
pytest -v
```
Verifies all 18 tests across `test_auth.py`, `test_businesses_isolation.py`, `test_phase2_operations.py`, `test_phase3_billing_finance.py`, `test_phase4_ai.py`, `test_phase5_workflows_approvals.py`, and `test_security_phase6.py`.

### Frontend TypeScript & Production Build
```bash
cd frontend
npm run build
```

### Production Compose Validation
```bash
docker compose -f docker-compose.prod.yml config -q
```

---

## Production & Cloud Deployment

- **Render + Neon.tech + Vercel (Cloud Stack):**
  - **Backend (Render):** Deploy using [render.yaml](./render.yaml) (`rootDir: backend`, `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health probe `/health/live`). Standard Neon `postgresql://...` URLs are normalized to `postgresql+psycopg://...`, and `REDIS_URL=""` runs smoothly with the in-memory rate limiter.
  - **Frontend (Vercel):** Set Root Directory to `frontend` and configure `VITE_API_BASE_URL` / `VITE_API_URL` to your Render backend `/api/v1` URL; add your Vercel origin to `CORS_ORIGINS` on Render.
- **Self-Hosted Docker Compose:** Follow [DEPLOYMENT.md](./DEPLOYMENT.md) to run `postgres`, `redis`, `backend`, and `frontend` with [docker-compose.prod.yml](./docker-compose.prod.yml).

---

## Environment Variables Reference

| Variable | Scope | Description |
|---|---|---|
| `APP_ENV` | Backend | `development` or `production` (enforces strong >=32-char `JWT_SECRET`) |
| `JWT_SECRET` | Backend | Cryptographically random signing secret (generate via `secrets.token_urlsafe(48)`) |
| `DATABASE_URL` | Backend | PostgreSQL connection URI (`postgres://`, `postgresql://`, or `postgresql+psycopg://`) |
| `REDIS_URL` | Backend | Redis URI (`redis://...`) or empty string `""` for in-memory fallback |
| `CORS_ORIGINS` | Backend | Comma-separated or JSON list of allowed frontend origins |
| `RATE_LIMIT_ENABLED` | Backend | Enable/disable auth & AI rate limiting (`true` default) |
| `AI_PROVIDER` | Backend | `gemini` (default) or `openai` |
| `GEMINI_API_KEY` | Backend | Google Gemini API key |
| `GEMINI_MODEL` | Backend | Primary Gemini model slug (`gemini-3.5-flash-lite` default) |
| `VITE_API_BASE_URL` | Frontend | Backend API base URL (e.g., `http://localhost:8000/api/v1` or `/api/v1` behind Nginx) |

---

## API Endpoints Overview

| Domain | Endpoints |
|---|---|
| **Health Probes** | `GET /health`, `GET /health/live`, `GET /health/ready` |
| **Auth** | `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `GET /api/v1/auth/me` |
| **Businesses** | `GET /api/v1/businesses`, `POST /api/v1/businesses`, `GET /api/v1/businesses/{id}` |
| **Catalog & Inventory** | `GET/POST /api/v1/categories`, `GET/POST /api/v1/units`, `GET/POST /api/v1/inventory/products`, `PATCH /api/v1/inventory/products/{id}`, `GET /api/v1/inventory/warehouses`, `GET /api/v1/inventory/stock`, `POST /api/v1/inventory/movements` |
| **Customers & Suppliers** | `GET/POST /api/v1/customers`, `GET/PATCH /api/v1/customers/{id}`, `GET/POST /api/v1/suppliers`, `GET/PATCH /api/v1/suppliers/{id}` |
| **POS Sales** | `GET/POST /api/v1/sales`, `GET /api/v1/sales/{id}`, `POST /api/v1/sales/{id}/refund` |
| **Billing & Finance** | `GET/POST /api/v1/invoices`, `GET/PATCH /api/v1/invoices/{id}`, `POST /api/v1/invoices/{id}/finalize`, `GET /api/v1/invoices/{id}/pdf`, `POST /api/v1/invoices/{id}/credit-notes`, `GET/POST /api/v1/payments`, `GET/POST /api/v1/expenses`, `GET/POST /api/v1/finance/accounts`, `GET /api/v1/finance/journal-entries`, `GET /api/v1/finance/reports/summary` |
| **AI & Agents** | `GET /api/v1/ai/status`, `POST /api/v1/ai/chat`, `GET /api/v1/ai/conversations/{id}`, `GET /api/v1/agents`, `GET /api/v1/agents/runs`, `GET /api/v1/agents/runs/{id}`, `POST /api/v1/ai/workflows/{low-stock-purchasing \| daily-report \| customer-retention \| profit-decline}` |
| **Approvals & Procurement** | `GET /api/v1/approvals`, `GET /api/v1/approvals/notifications`, `POST /api/v1/approvals/{id}/approve`, `POST /api/v1/approvals/{id}/reject`, `GET/POST /api/v1/purchase-orders`, `POST /api/v1/purchase-orders/{id}/receive`, `GET/POST /api/v1/suppliers/{id}/products` |
