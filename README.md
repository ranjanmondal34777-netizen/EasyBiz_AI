<div align="center">

# EasyBiz AI
### Autonomous Multi-Agent Business Operating System for Indian Retail & Grocery SMBs

[![Live Demo](https://img.shields.io/badge/Live_Demo-easy--biz--ai--ashy.vercel.app-10B981?style=for-the-badge&logo=vercel&logoColor=white)](https://easy-biz-ai-ashy.vercel.app)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-1C3C3C?style=for-the-badge)](https://langchain-ai.github.io/langgraph/)
[![Gemini AI](https://img.shields.io/badge/Google_Gemini-AI_Powered-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)](https://ai.google.dev/)

**Live Application:** [https://easy-biz-ai-ashy.vercel.app](https://easy-biz-ai-ashy.vercel.app)

</div>

---

## Overview

**EasyBiz AI** is an India-first, multi-tenant SaaS Business Operating System engineered for retail and grocery stores. It unifies **POS checkout, real-time SKU inventory tracking, Indian GST tax invoicing (CGST/SGST & IGST), and double-entry accounting** with a **7-agent LangGraph orchestration engine** powered by Google Gemini.

Instead of letting AI mutate critical financial or inventory records unchecked, EasyBiz AI enforces a strict **Human-in-the-Loop (HITL) Approval Queue**—autonomous agents analyze live store telemetry, draft reorder Purchase Orders or financial briefs, and wait for an Owner or Manager to approve before executing state changes.

---

## Key Features

### 1. Multi-Tenant Workspace & Role-Based Security (RBAC)
* **Strict Tenant Isolation:** Every business-scoped API request validates `X-Business-ID` against verified workspace memberships so tenants can never read or mutate another store's records.
* **Granular RBAC:** Enforces `Owner`, `Manager`, and `Cashier` permissions across sensitive actions (e.g., cashiers can process POS sales, while only owners/managers can finalize tax invoices, post manual stock adjustments, or approve AI actions).
* **Production Hardening:** Sliding-window rate limiting (Redis-backed with automatic in-memory fallback), HTTP security headers, `X-Request-ID` tracing, and sanitized audit logging.

### 2. Indian GST Billing & Atomic Double-Entry Ledger
* **Automated Tax Engine:** Computes intra-state (**CGST + SGST**) vs. inter-state (**IGST**) tax splits automatically based on business and customer state codes, supporting HSN codes, discounts, and credit notes/refunds.
* **Double-Entry Accounting:** Finalizing an invoice, payment, refund, or expense atomically posts balanced debit and credit entries to the Chart of Accounts (`Cash/Bank`, `Accounts Receivable`, `Sales Revenue`, `GST Payable`, `COGS`, `Inventory`).

### 3. POS Checkout & Supplier-Linked Inventory
* **Real-Time Stock & Reorder Thresholds:** Tracks SKU stock movements (`sale`, `purchase`, `adjustment`, `return`) and flags items falling below reorder levels.
* **Supplier Catalog Mapping:** Links SKUs to preferred suppliers with negotiated unit cost prices and lead times for automated replenishment.

### 4. 7-Agent LangGraph Orchestration + Human-in-the-Loop
Powered by **Google Gemini** (`google-genai` SDK) with deterministic database tools and an **offline-safe deterministic fallback** if external LLM quotas or network calls fail:

| Agent | Responsibility |
| :--- | :--- |
| **Executive Supervisor** | Routes user intent and multi-step business workflows across specialist agents |
| **Inventory Agent** | Audits low-stock SKUs, calculates reorder gaps, and estimates stockout risks |
| **Supplier Agent** | Matches low-stock items to preferred suppliers and drafts Purchase Order proposals |
| **Sales Agent** | Analyzes daily/30-day revenue velocity, top-moving SKUs, and POS trends |
| **Finance Agent** | Evaluates gross margins, expenses, tax liabilities, and generates daily financial briefs |
| **Customer Agent** | Identifies repeat buyers, credit balances, and retention opportunities |
| **BI Analytics Agent** | Synthesizes cross-domain KPIs with verifiable database snapshots |

---

## System Architecture

```text
┌──────────────────────────┐        HTTPS / REST        ┌──────────────────────────────────────┐
│   React + TypeScript     │ ─────────────────────────▶ │          FastAPI Backend             │
│   Tailwind CSS (Vercel)  │   Bearer JWT + X-Business  │   RBAC • Rate Limit • Audit Logs     │
└──────────────────────────┘                            └──────────────────┬───────────────────┘
                                                                           │
                       ┌───────────────────────────────────────────────────┼───────────────────┐
                       ▼                                                   ▼                   ▼
        ┌─────────────────────────────┐                     ┌────────────────────────┐  ┌──────────────┐
        │   LangGraph Agent Engine    │                     │   PostgreSQL (Neon)    │  │    Redis     │
        │  7 Agents + HITL Approvals  │                     │  SQLAlchemy + Alembic  │  │  (Upstash)   │
        └──────────────┬──────────────┘                     └────────────────────────┘  └──────────────┘
                       │
                       ▼
        ┌─────────────────────────────┐
        │      Google Gemini API      │
        │  (with Offline-Safe Mode)   │
        └─────────────────────────────┘