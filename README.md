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
  <b>1-Click Isolated Demo Store</b> • <b>Quick POS + Dynamic UPI QR</b> • <b>Customer Khata &amp; WhatsApp</b> • <b>Batch &amp; 15-Day Expiry</b> • <b>GST + Double-Entry Ledger</b> • <b>Cashier RBAC</b> • <b>8-Agent HITL AI</b>
</p>

[Live Application](https://easy-biz-ai-ashy.vercel.app) · [1-Click Demo Store](#isolated-1-click-demo-store) · [Core Modules](#core-modules--features) · [Multi-Agent AI](#8-agent-langgraph-orchestration) · [RBAC & Security](#security-multi-tenant-rbac--observability) · [Local Setup](#local-development-setup) · [API Overview](#api-endpoints-overview)

</div>

---

## Table of Contents

1. [Overview & Problem Solved](#overview--problem-solved)
2. [Isolated 1-Click Demo Store](#isolated-1-click-demo-store)
3. [Complete Tech Stack](#complete-tech-stack)
4. [Core Modules & Features](#core-modules--features)
5. [8-Agent LangGraph Orchestration](#8-agent-langgraph-orchestration)
6. [System Architecture](#system-architecture)
7. [Database Schema & Migrations](#database-schema--migrations)
8. [Security, Multi-Tenant RBAC & Observability](#security-multi-tenant-rbac--observability)
9. [Project Folder Structure](#project-folder-structure)
10. [Local Development Setup](#local-development-setup)
11. [Testing & Verification](#testing--verification)
12. [Production & Cloud Deployment](#production--cloud-deployment)
13. [Environment Variables Reference](#environment-variables-reference)
14. [API Endpoints Overview](#api-endpoints-overview)

---

## Overview & Problem Solved

**EasyBiz AI** is an India-first, multi-tenant SaaS Business Operating System engineered for kirana, grocery, FMCG, and retail SMBs. Shop owners frequently juggle paper udhaar registers, unlinked GST calculators, expired shelf stock, and guesswork supplier orders—leading to ledger drift, tax mismatches, and lost revenue.

EasyBiz AI unifies **counter POS speed**, **deterministic Indian accounting**, and **human-supervised AI operations**:
- **Counter-Ready Quick POS:** Keyboard-driven billing (`F2` / `/` search + `Enter` barcode/SKU add), `Cash`, dynamic `UPI QR` (`upi://pay?pa=...`), and `Credit (Udhaar)` modes, plus 80mm thermal receipt printing and 1-click WhatsApp itemized bill sharing.
- **Customer Khata & Collections:** Automatic `Udhaar` balance tracking, partial/full payment recording (`Cash` / `UPI` / `Bank Transfer`), double-entry receivables posting, and 1-click WhatsApp payment reminders.
- **Batch, Expiry & Returns Control:** Tracks batch numbers and 15-day expiry alerts (`Expired`, `Expires in Xd`, `Fresh`) with 1-click 20% clearance discounts, damaged/expired stock write-offs, and itemized sales returns / GST Credit Notes.
- **Counter Staff Isolation (`CASHIER` Mode):** Owners can create Cashier or Manager staff accounts (Password or 4+ digit PIN) with strict server-side `403` enforcement and a stripped-down `Counter Mode (Cashier)` interface.
- **Human-in-the-Loop (HITL) 8-Agent AI:** A LangGraph system routes natural-language questions and operational workflows across 18 allowlisted tools—drafting Purchase Orders and retention offers for explicit `owner` / `manager` approval while automatically falling back to offline-safe deterministic summaries if LLM providers are unreachable.

---

## Isolated 1-Click Demo Store

Visitors can evaluate the full platform immediately from `/login` via **Try Live Demo Store (1-Click)** (`POST /api/v1/auth/demo-login`):
- **Store Name:** `Sharma Kirana & General Store` (`West Bengal (19)`, GSTIN `19AABCS1429B1Z5`, UPI `sharma.kirana@okaxis`)
- **Credentials:** `demo@easybiz.in` / `EasyBizDemo123!`
- **Pre-Seeded Data:** Sample GST products (including low-stock SKUs and expiring batches like `OIL_1L` and `ATTA_5KG`), suppliers, customers with Khata history (`Anita Das`, etc.), past bills/invoices, weekly sales, and a pending Purchase Order AI approval draft.
- **Strict Tenant & Write Protection:** The demo workspace is strictly isolated via `X-Business-ID`, never shares or exposes real users' data, and keeps core Store Settings & Staff mutations read-only (`403` on demo identity edits).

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
      <td>React 18.3, TypeScript 5.7, Vite 6, Tailwind CSS, Zustand 5, Axios, Lucide Icons, <code>qrcode.react</code></td>
      <td>Route-lazy SPA with vendor chunk splitting, <code>ModalPortal</code> overlays, 0ms instant search + 250ms debounce, 15s tab cache TTL, UPI QR generator &amp; thermal print CSS</td>
    </tr>
    <tr>
      <td><b>Backend API</b></td>
      <td>Python 3.12+, FastAPI, Pydantic v2, Uvicorn / Gunicorn, GZipMiddleware</td>
      <td>Async REST API, dependency-injected RBAC &amp; tenant isolation, GZip response compression, structured JSON logs &amp; OpenAPI docs</td>
    </tr>
    <tr>
      <td><b>ORM &amp; Migrations</b></td>
      <td>SQLAlchemy 2.0 (Async), Alembic, Psycopg 3</td>
      <td>Pooled multi-tenant relational modeling, <code>NUMERIC(12,2)</code> currency / <code>NUMERIC(12,3)</code> qty precision &amp; 9 sequential migrations</td>
    </tr>
    <tr>
      <td><b>Database &amp; Cache</b></td>
      <td>PostgreSQL 16 (Docker / Neon.tech), Redis 7 (Optional)</td>
      <td>ACID transactional storage + Redis Lua rate limiting (with automatic in-memory sliding-window fallback)</td>
    </tr>
    <tr>
      <td><b>AI &amp; Agents</b></td>
      <td>LangGraph, LangChain Core, Google Gemini (<code>google-genai</code>), OpenAI fallback</td>
      <td>8 seeded agents, 18 allowlisted service tools, Workflows A–D, bounded LLM timeouts (9s/call, 22s graph) &amp; deterministic offline-safe fallback</td>
    </tr>
    <tr>
      <td><b>Billing PDFs</b></td>
      <td>ReportLab</td>
      <td>Server-side GST tax invoice PDF generation</td>
    </tr>
    <tr>
      <td><b>Security &amp; Auth</b></td>
      <td>JWT (Access + Refresh Tokens via PyJWT), Argon2id (<code>argon2-cffi</code>)</td>
      <td><code>X-Business-ID</code> workspace isolation, 4-role RBAC (<code>owner</code>, <code>manager</code>, <code>cashier</code>, <code>accountant</code>), security headers &amp; secret redaction</td>
    </tr>
    <tr>
      <td><b>DevOps &amp; Cloud</b></td>
      <td>Docker, Docker Compose, Nginx 1.27, Vercel, Render, Neon.tech</td>
      <td>Non-root backend image, Nginx SPA + <code>/api/</code> proxy, cold-start <code>/api/health</code> warmup, split health probes &amp; Render Blueprint</td>
    </tr>
    <tr>
      <td><b>Testing</b></td>
      <td>Pytest, pytest-asyncio, HTTPX</td>
      <td>19 automated integration &amp; security tests (demo store isolation, RBAC, Khata, returns/write-offs, batch/expiry, GST/ledger, HITL idempotency &amp; 429 rate limits)</td>
    </tr>
  </tbody>
</table>

---

## Core Modules & Features

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>Quick POS, UPI QR &amp; Receipts</h3>
      <ul>
        <li><b>Fast Counter Checkout:</b> Press <code>F2</code> or <code>/</code> to focus barcode/SKU/name search; press <code>Enter</code> on a unique match to add immediately.</li>
        <li><b>3 Payment Modes:</b> <code>Cash</code>, live scannable <code>UPI QR</code> (<code>upi://pay?pa=&lt;upiId&gt;...</code>), and <code>Credit (Udhaar)</code> linked to a customer.</li>
        <li><b>Print &amp; WhatsApp Share:</b> 80mm thermal <code>@media print</code> receipt modal and 1-click <code>wa.me</code> itemized bill sharing.</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>Customer Khata &amp; Receivables</h3>
      <ul>
        <li><b>Udhaar Ledger Drawer:</b> Tracks total credit given, total paid, current outstanding balance, and chronological bills/payments.</li>
        <li><b>Partial &amp; Full Settlements:</b> Record <code>Cash</code>, <code>UPI</code>, or <code>Bank Transfer</code> receipts atomically into the double-entry general ledger.</li>
        <li><b>1-Click WhatsApp Reminders:</b> Pre-filled Indian business payment reminder with store name, pending ₹ amount, and UPI ID.</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>Smart Inventory, Batches &amp; Expiry</h3>
      <ul>
        <li><b>Real-Time Stock Ledger:</b> Tracks <code>opening_stock</code>, <code>purchase_in</code>, <code>sale_out</code>, adjustments, returns, and refunds with row-level locks.</li>
        <li><b>15-Day Expiry Alerts:</b> Tracks <code>batch_number</code> &amp; <code>expiry_date</code> with <code>Expired Xd ago</code>, <code>Expires in Xd</code>, and <code>Fresh</code> badges, an <b>Expiring Soon (≤ 15 days)</b> filter pill, and Dashboard clearance shortcuts (20% discount / write-off).</li>
        <li><b>Damaged / Expired Write-Offs:</b> Deducts unsellable stock and posts balanced <i>Inventory Loss</i> expenses automatically.</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>GST Billing, Returns &amp; Ledger</h3>
      <ul>
        <li><b>Indian GST Engine:</b> Auto-computes intra-state (<b>CGST + SGST</b>) vs. inter-state (<b>IGST</b>) splits, GSTIN validation, and PDF downloads.</li>
        <li><b>Sales Returns &amp; Credit Notes:</b> Itemized returns restock sellable items only for <code>customer_returned</code> (never <code>damaged</code> or <code>expired</code>), reverse CGST/SGST, adjust Khata dues, and keep the Trial Balance balanced.</li>
        <li><b>Suppliers, POs &amp; Staff:</b> Vendor price comparisons, PO receiving, and Owner-only Counter Staff (<code>CASHIER</code> / <code>MANAGER</code>) creation &amp; revocation.</li>
      </ul>
    </td>
  </tr>
</table>

---

## 8-Agent LangGraph Orchestration

EasyBiz AI routes natural-language questions and one-click workflows through an **Executive Agent** (`executive_agent`) supervising **7 domain specialists** across **18 allowlisted service tools**:

### Seeded Agents & Tools

| Agent Slug | Allowed Roles | Allowlisted Tools |
|---|---|---|
| `executive_agent` | `owner`, `manager`, `cashier`, `accountant` | Intent routing &amp; ₹ INR executive synthesis |
| `inventory_agent` | `owner`, `manager`, `cashier` | `get_low_stock_products`, `get_expiring_products`, `get_stock_summary`, `get_recent_stock_movements` |
| `finance_agent` | `owner`, `manager`, `accountant` | `get_financial_summary`, `get_outstanding_receivables`, `get_gst_tax_summary`, `get_recent_expenses` |
| `sales_agent` | `owner`, `manager`, `cashier`, `accountant` | `get_sales_overview`, `get_top_selling_products` |
| `supplier_agent` | `owner`, `manager` | `get_suppliers_for_product`, `compare_supplier_prices`, `propose_purchase_order` |
| `customer_agent` | `owner`, `manager`, `cashier`, `accountant` | `get_inactive_customers`, `get_customer_purchase_profile` |
| `marketing_agent` | `owner`, `manager` | `propose_retention_campaign` |
| `bi_agent` | `owner`, `manager`, `accountant` | `compare_period_performance`, `analyze_profit_drivers` |

### Prebuilt Multi-Agent Workflows

| Workflow | Endpoint | Agents Invoked | Human-in-the-Loop Behavior |
|---|---|---|---|
| **A: Low-Stock Purchasing** | `POST /api/v1/ai/workflows/low-stock-purchasing` | `inventory_agent` -> `supplier_agent` | Calculates reorder gaps, compares supplier quotes, writes `'pending'` `create_purchase_order` approval (with supplier, items, unit cost, GST &amp; line totals; creates PO only after approval). |
| **B: Daily Financial Report** | `POST /api/v1/ai/workflows/daily-report` | `sales_agent` -> `finance_agent` -> `bi_agent` | Synthesizes daily sales, expenses, receivables, GST totals, and period comparisons. |
| **C: Customer Retention** | `POST /api/v1/ai/workflows/customer-retention` | `customer_agent` -> `marketing_agent` | Identifies dormant customers and drafts `'pending'` `send_marketing_campaign` approval (logs `whatsapp_simulated` notification upon approval). |
| **D: Profit Decline Analysis** | `POST /api/v1/ai/workflows/profit-decline` | `finance_agent` -> `sales_agent` -> `bi_agent` | Correlates revenue shifts, expense spikes, discounts, and stock-outs across comparison periods. |

---

## System Architecture

```mermaid
flowchart LR
    U["React 18 + TypeScript SPA<br/>(Vercel or Nginx · Route-Lazy + Tab Cache)"] -->|HTTPS + Bearer JWT + X-Business-ID| API["FastAPI Backend<br/>(Uvicorn / Gunicorn + GZip)"]
    API -->|Rate Limit| R["Redis 7<br/>(Optional In-Memory Fallback)"]
    API -->|SQLAlchemy 2.0 Async + Pooled psycopg3| DB["PostgreSQL 16<br/>(Docker or Neon.tech)"]
    API -->|LangGraph Graph + 22s Guard| AI["8-Agent Orchestrator<br/>(18 Role-Scoped Tools)"]
    AI -->|Primary + Fallback / Deterministic Safe Mode| LLM["Gemini API / OpenAI API"]
    AI -->|Pending Proposals| HITL["Approval Engine<br/>(Owner/Manager + Idempotency)"]
    HITL -->|Deterministic Execution| DB
```

---

## Database Schema & Migrations

All schema changes are versioned in `backend/migrations/versions/`:

| Migration | Scope | Tables, Columns &amp; Seed Data |
|---|---|---|
| `0001_phase1_foundation` | **Phase 1** | `users`, `businesses`, `branches`, `memberships`, `audit_logs` |
| `0002_phase2_core_operations` | **Phase 2** | `categories`, `units`, `products`, `warehouses`, `stock_balances`, `stock_movements`, `customers`, `suppliers`, `sales`, `sale_items`, `refunds` |
| `0003_phase3_billing_and_finance` | **Phase 3** | `invoices`, `invoice_items`, `payments`, `credit_notes`, `expenses`, `accounts`, `journal_entries`, `journal_lines` |
| `0004_phase4_ai_foundation` | **Phase 4** | `agent_definitions` (4 core agents seeded), `agent_runs`, `agent_tasks`, `agent_tool_calls`, `agent_memory`, `ai_usage` |
| `0005_phase5_approvals_procurement` | **Phase 5** | `supplier_products`, `supplier_quotations`, `purchase_orders`, `purchase_order_items`, `agent_approvals`, `idempotency_records`, `notification_events` + 4 Phase 5 agents seeded |
| `0006_business_upi_id` | **UPI Checkout** | Adds `businesses.upi_id` for dynamic POS UPI QR generation &amp; WhatsApp reminders |
| `0007_customer_khata_payments` | **Customer Khata** | Adds `customers.outstanding_balance` and `customer_payments` ledger table |
| `0008_returns_and_writeoffs` | **Returns &amp; Loss** | Adds itemized sales return &amp; stock write-off tracking fields |
| `0009_product_batch_expiry` | **Batch &amp; Expiry** | Adds `products.batch_number` and indexed `products.expiry_date` |

---

## Security, Multi-Tenant RBAC & Observability

- **Strict Tenant Context (`get_tenant_context`):** Every business-scoped endpoint extracts `X-Business-ID`, validates active `Membership` and active `Business`, and injects `TenantContext(user_id, business_id, role)` down to repositories and AI tools.
- **Role-Based Access Control (`require_roles` + Counter Mode UI):**
  - `owner`: Full store access including Store Settings (`PATCH /businesses/{id}`), Counter Staff creation/revocation (`GET/POST /businesses/{id}/staff`, `DELETE /businesses/{id}/staff/{membership_id}`), GSTIN/UPI updates, Finance, Approvals, and Operations.
  - `manager`: Permitted for inventory management, supplier &amp; PO workflows, invoice finalization, credit notes, returns/write-offs, approvals, and finance reports (cannot alter store settings or manage staff).
  - `accountant`: Permitted for finance, ledger, expenses, invoices, and BI analysis.
  - `cashier`: Scoped to **Counter Mode (Cashier)** — allowed for Quick POS (`POST /sales`), Customer profiles &amp; Khata payments, and read-only Inventory lookup; **strictly blocked (`403 Forbidden`)** from Finance &amp; Ledger (`reports/summary`, `accounts`, `journal-entries`, `expenses`, `payments`), Store Settings &amp; Staff management, Suppliers &amp; POs, Approvals, Stock adjustments/write-offs/returns, and deleting products or invoices. Direct navigation to restricted dashboard URLs redirects cleanly back to Quick POS (`/dashboard/sales`).
- **Rate Limiting (`backend/app/core/rate_limit.py`):**
  - Auth endpoints (`/auth/login`, `/register`, `/refresh`): `10` requests/minute per client IP (`429` + `Retry-After`).
  - AI endpoints (`/ai/chat`, `/ai/workflows/*`): `20` requests/minute per `(business_id, user_id)`.
- **Secret Hygiene & Health Probes:** `APP_ENV=production` fails fast if `JWT_SECRET` / `APP_SECRET_KEY` is missing, under 32 characters, or uses a placeholder; logs and audit entries redact secrets/tokens; `/health/live`, `/health/ready`, and `/api/health` support readiness/cold-start warmup checks.

---

## Project Folder Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── agents/          # LangGraph state/graph/orchestrator, Gemini/OpenAI LLM adapter, prompts, 18 tools
│   │   ├── api/v1/          # Versioned routers (auth, businesses, catalog, inventory, parties, sales, billing, finance, ai, approvals, procurement)
│   │   ├── config/          # Settings (Neon URL normalization, prod secret check) & Argon2id/JWT security
│   │   ├── core/            # TenantContext, RBAC permissions, RateLimiter, middleware, JSON logger, exception handlers
│   │   ├── database/        # Pooled async SQLAlchemy engine & base mixins
│   │   ├── models/          # SQLAlchemy 2.0 ORM models
│   │   ├── repositories/    # Tenant-scoped data access & sanitized audit log repository
│   │   ├── schemas/         # Pydantic v2 schemas
│   │   └── services/        # Business, Auth, Demo Seed, Catalog, Inventory, Parties, Sales, Billing, PDF, Finance, Ledger, Tax, Approvals & Procurement services
│   ├── migrations/          # Alembic async env & 9 sequential migrations
│   ├── tests/               # 19 Pytest integration & security tests across demo store, Phases 1–6 & Cashier RBAC
│   ├── Dockerfile           # Multi-stage non-root Python 3.12 production container
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/common/  # ModalPortal (document.body), ProcessReturnModal, WorkspaceSwitcher
│   │   ├── layouts/         # Sticky DashboardLayout with Counter Mode badge & pending approvals badge
│   │   ├── pages/           # Landing, Auth, Onboarding, Overview, Inventory, Sales (+ BillReceiptModal), Billing, Finance, Customers (+ KhataDrawer), Suppliers, Approvals, AI Assistant (+ AgentTraceDrawer), Store Settings
│   │   ├── services/        # Axios client with Bearer JWT, X-Business-ID, refresh interceptors & response normalization
│   │   ├── stores/          # Zustand authStore & dashboardCacheStore (with 15s freshness TTL)
│   │   ├── types/           # TypeScript API contracts
│   │   └── utils/           # catalogCache, format (INR/IST), warmup, whatsapp helpers
│   ├── Dockerfile           # Multi-stage Node 20 -> Nginx 1.27 SPA + /api/ reverse proxy
│   ├── nginx.conf
│   └── vite.config.ts       # Vendor chunk splitting (vendor-react, vendor-utils)
├── docker-compose.yml       # Local PostgreSQL 16 + Redis 7
├── docker-compose.prod.yml  # Full production stack (postgres, redis, backend, frontend)
├── render.yaml              # Render web service blueprint (backend + Alembic migrate)
├── DEPLOYMENT.md            # Production Docker, migrations, backups & security checklist
└── .env.example             # Root environment template
```

---

## Local Development Setup

### 1. Environment Variables
```bash
cp .env.example .env
```
*(Set `GEMINI_API_KEY` in `.env` for live Gemini responses, or leave blank to use offline-safe deterministic fallback mode.)*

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
Verifies **19 automated tests** across `test_auth.py`, `test_businesses_isolation.py`, `test_demo_store.py`, `test_phase2_operations.py`, `test_phase3_billing_finance.py`, `test_phase4_ai.py`, `test_phase5_workflows_approvals.py`, and `test_security_phase6.py`.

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
| `RATE_LIMIT_ENABLED` | Backend | Enable/disable auth &amp; AI rate limiting (`true` default) |
| `AI_PROVIDER` | Backend | `gemini` (default) or `openai` |
| `GEMINI_API_KEY` | Backend | Google Gemini API key |
| `GEMINI_MODEL` | Backend | Primary Gemini model slug (`gemini-3.5-flash-lite` default) |
| `VITE_API_BASE_URL` | Frontend | Backend API base URL (e.g., `http://localhost:8000/api/v1` or `/api/v1` behind Nginx) |

---

## API Endpoints Overview

| Domain | Endpoints |
|---|---|
| **Health Probes** | `GET /health`, `GET /api/health`, `GET /api/v1/health`, `GET /health/live`, `GET /health/ready` |
| **Auth &amp; Demo** | `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/demo-login`, `POST /api/v1/auth/refresh`, `GET /api/v1/auth/me` |
| **Businesses &amp; Staff** | `GET/POST /api/v1/businesses`, `GET/PATCH /api/v1/businesses/{id}`, `GET/POST /api/v1/businesses/{id}/staff`, `DELETE /api/v1/businesses/{id}/staff/{membership_id}` |
| **Catalog &amp; Inventory** | `GET/POST /api/v1/categories`, `GET/POST /api/v1/units`, `GET/POST /api/v1/inventory/products` (`?search=`, `?low_stock=true`, `?expiring_soon=true`), `PATCH/DELETE /api/v1/inventory/products/{id}`, `GET /api/v1/inventory/warehouses`, `GET /api/v1/inventory/stock`, `POST /api/v1/inventory/movements`, `POST /api/v1/inventory/write-off` |
| **Customers &amp; Khata** | `GET/POST /api/v1/customers`, `GET/PATCH /api/v1/customers/{id}`, `POST /api/v1/customers/{id}/payments` |
| **Suppliers &amp; Procurement** | `GET/POST /api/v1/suppliers`, `GET/PATCH /api/v1/suppliers/{id}`, `GET/POST /api/v1/suppliers/{id}/products`, `GET/POST /api/v1/purchase-orders`, `POST /api/v1/purchase-orders/{id}/receive` |
| **POS Sales &amp; Returns** | `GET/POST /api/v1/sales`, `GET /api/v1/sales/{id}`, `POST /api/v1/sales/{id}/refund`, `POST /api/v1/sales/{id}/return` |
| **Billing &amp; Finance** | `GET/POST /api/v1/invoices`, `GET/PATCH/DELETE /api/v1/invoices/{id}`, `POST /api/v1/invoices/{id}/finalize`, `GET /api/v1/invoices/{id}/pdf`, `POST /api/v1/invoices/{id}/credit-notes`, `GET/POST /api/v1/payments`, `GET/POST /api/v1/expenses`, `GET/POST /api/v1/finance/accounts`, `GET /api/v1/finance/journal-entries`, `GET /api/v1/finance/reports/summary` |
| **AI &amp; Agents** | `GET /api/v1/ai/status`, `POST /api/v1/ai/chat`, `GET /api/v1/ai/conversations/{id}`, `GET /api/v1/agents`, `GET /api/v1/agents/runs`, `GET /api/v1/agents/runs/{id}`, `POST /api/v1/ai/workflows/{low-stock-purchasing \| daily-report \| customer-retention \| profit-decline}` |
| **Approvals** | `GET /api/v1/approvals`, `GET /api/v1/approvals/notifications`, `POST /api/v1/approvals/{id}/approve`, `POST /api/v1/approvals/{id}/reject` |
