<div align="center">

<!-- HERO BANNER -->
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0F172A,50:064E3B,100:10B981&height=220&section=header&text=EasyBiz%20AI&fontSize=54&fontColor=FFFFFF&fontAlignY=38&desc=Autonomous%20Multi-Agent%20Business%20OS%20for%20Indian%20Retail%20%26%20Grocery&descSize=17&descAlignY=62&animation=fadeIn" width="100%" alt="EasyBiz AI Hero Banner" />

<br/>

[![Live Demo](https://img.shields.io/badge/LIVE_DEMO-easy--biz--ai--ashy.vercel.app-10B981?style=for-the-badge&logo=vercel&logoColor=white)](https://easy-biz-ai-ashy.vercel.app)
[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.x-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Redis-7-DC382D?style=for-the-badge&logo=redis&logoColor=white)](https://redis.io/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-1C3C3C?style=for-the-badge)](https://langchain-ai.github.io/langgraph/)
[![Gemini](https://img.shields.io/badge/Google_Gemini-AI_Engine-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)](https://ai.google.dev/)

<p align="center">
  <b>Multi-Tenant SaaS</b> • <b>POS & SKU Inventory</b> • <b>Indian GST (CGST/SGST/IGST)</b> • <b>Double-Entry Ledger</b> • <b>7-Agent AI + HITL Approvals</b>
</p>

[Live Application](https://easy-biz-ai-ashy.vercel.app) · [Tech Stack](#-complete-tech-stack) · [Architecture](#-system-architecture) · [Multi-Agent AI](#-7-agent-langgraph-orchestration) · [Local Setup](#-local-development-setup) · [Deploy Guide](#-how-to-deploy-production)

</div>

---

## Table of Contents

1. [Overview & Problem Solved](#-overview--problem-solved)
2. [Product Preview](#-product-preview)
3. [Complete Tech Stack](#-complete-tech-stack)
4. [Core Modules & Features](#-core-modules--features)
5. [7-Agent LangGraph Orchestration](#-7-agent-langgraph-orchestration)
6. [System Architecture](#-system-architecture)
7. [Security & Multi-Tenant RBAC](#-security--multi-tenant-rbac)
8. [Project Folder Structure](#-project-folder-structure)
9. [Local Development Setup](#-local-development-setup)
10. [How to Deploy (Production)](#-how-to-deploy-production)
11. [Environment Variables Reference](#-environment-variables-reference)
12. [API Endpoints Overview](#-api-endpoints-overview)
13. [Roadmap](#-roadmap)
14. [Author](#-author)

---

## Overview & Problem Solved

**EasyBiz AI** is an India-first, multi-tenant SaaS Business Operating System engineered for retail and grocery SMBs. Store owners typically rely on disconnected spreadsheets, manual billing registers, and guesswork for supplier restocking—causing tax mismatches, unrecorded ledger entries, and frequent stockouts.

EasyBiz AI unifies **deterministic financial accounting** with **safe autonomous AI workflows**:
- **Real-Time Store Operations:** Instant POS checkout, live SKU stock movements, supplier catalog pricing, and automated Indian GST invoicing (`CGST + SGST` vs `IGST`).
- **Atomic Double-Entry Bookkeeping:** Every finalized invoice, payment, expense, and refund automatically posts balanced debit/credit entries to the general ledger.
- **Human-in-the-Loop (HITL) AI Agents:** A 7-agent LangGraph supervisor analyzes live store telemetry, drafts reorder Purchase Orders or financial briefs, and queues high-impact actions for explicit Manager/Owner approval before mutating store state.
- **Offline-Safe Fallback:** Built-in deterministic fallbacks keep workflows operational even if external LLM APIs hit rate limits or network timeouts.

---

## Product Preview

> Save screenshots inside `docs/screenshots/` (`dashboard.png`, `ai-assistant.png`, `pos-billing.png`, `approvals.png`) to display the live preview grid below.

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/dashboard.png" alt="Executive Dashboard" width="100%" />
      <br/>
      <sub><b>Executive Dashboard</b> — Live revenue KPIs, low-stock alerts & ledger summary</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/ai-assistant.png" alt="AI Business Assistant" width="100%" />
      <br/>
      <sub><b>Multi-Agent AI Assistant</b> — Autonomous workflows & agent execution traces</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/pos-billing.png" alt="POS & GST Billing" width="100%" />
      <br/>
      <sub><b>POS Checkout & GST Billing</b> — CGST/SGST/IGST splits & instant stock updates</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/approvals.png" alt="Approval Center" width="100%" />
      <br/>
      <sub><b>Human-in-the-Loop Approvals</b> — Manager sign-off before executing AI draft POs</sub>
    </td>
  </tr>
</table>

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
      <td>React 19, TypeScript, Vite, Tailwind CSS, Lucide Icons</td>
      <td>Responsive multi-tenant dashboard, POS terminal, GST invoice builder, ledger viewer & AI chat console</td>
    </tr>
    <tr>
      <td><b>Backend API</b></td>
      <td>Python 3.12, FastAPI, Pydantic v2, Uvicorn</td>
      <td>High-performance async/sync REST API, dependency-injected RBAC, request validation & OpenAPI docs</td>
    </tr>
    <tr>
      <td><b>ORM & Migrations</b></td>
      <td>SQLAlchemy 2.0, Alembic, Psycopg 3</td>
      <td>Multi-tenant relational data modeling, atomic financial transactions & versioned schema migrations</td>
    </tr>
    <tr>
      <td><b>Database & Cache</b></td>
      <td>PostgreSQL 16 (Neon.tech), Redis 7 (Upstash)</td>
      <td>ACID-compliant transactional storage + sliding-window rate limiting (with automatic in-memory fallback)</td>
    </tr>
    <tr>
      <td><b>AI & Agents</b></td>
      <td>LangGraph, LangChain Core, Google Gemini (<code>google-genai</code>)</td>
      <td>7-agent supervisor graph, deterministic DB tool-calling, workflow orchestration & offline-safe fallback</td>
    </tr>
    <tr>
      <td><b>Security & Auth</b></td>
      <td>JWT (Access + Refresh Tokens), Bcrypt, Tenant Middleware</td>
      <td><code>X-Business-ID</code> workspace isolation, role enforcement (Owner/Manager/Cashier) & secret log redaction</td>
    </tr>
    <tr>
      <td><b>DevOps & Cloud</b></td>
      <td>Docker, Docker Compose, Nginx, Vercel, Render</td>
      <td>Production containerization, health probes (<code>/health/live</code>, <code>/health/ready</code>) & CI/CD cloud hosting</td>
    </tr>
    <tr>
      <td><b>Testing</b></td>
      <td>Pytest, HTTPX</td>
      <td>Automated regression suites for multi-tenant isolation, RBAC, GST math, double-entry balance & rate limits</td>
    </tr>
  </tbody>
</table>

---

## Core Modules & Features

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>POS & Smart Inventory</h3>
      <ul>
        <li><b>Real-Time Stock Ledger:</b> Tracks every inward purchase, POS sale, adjustment, and return with an immutable audit trail.</li>
        <li><b>Reorder Threshold Alerts:</b> Flags low-stock SKUs automatically and computes exact restock gaps.</li>
        <li><b>Supplier Catalog Linking:</b> Maps products to preferred vendors with unit cost prices and lead times.</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>GST Billing & Double-Entry Ledger</h3>
      <ul>
        <li><b>Indian GST Engine:</b> Auto-computes intra-state (<b>CGST + SGST</b>) vs. inter-state (<b>IGST</b>) tax splits using state codes & HSN rates.</li>
        <li><b>Atomic Accounting:</b> Finalizing invoices, payments, or expenses automatically creates balanced debit/credit journal vouchers.</li>
        <li><b>Credit Notes & Refunds:</b> Reverses stock and tax liabilities cleanly without altering closed entries.</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>Multi-Tenant Workspaces</h3>
      <ul>
        <li><b>Strict Tenant Isolation:</b> Manage multiple branches under isolated workspace boundaries (<code>X-Business-ID</code>).</li>
        <li><b>Granular RBAC:</b> Enforces <code>Owner</code>, <code>Manager</code>, and <code>Cashier</code> permissions across every endpoint.</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>Observability & Hardening</h3>
      <ul>
        <li><b>Split Health Probes:</b> <code>/health/live</code> and <code>/health/ready</code> verifying PostgreSQL & Redis status.</li>
        <li><b>Request Tracing:</b> Attaches <code>X-Request-ID</code> headers and security headers (<code>nosniff</code>, <code>DENY</code>) to all responses.</li>
      </ul>
    </td>
  </tr>
</table>

---

## 7-Agent LangGraph Orchestration

EasyBiz AI routes natural-language prompts and one-click workflows through an **Executive Supervisor** backed by **6 domain specialists**:

```text
                        ┌──────────────────────────┐
                        │   User Prompt / Trigger  │
                        │ ("Draft Low-Stock PO")   │
                        └────────────┬─────────────┘
                                     ▼
                        ┌──────────────────────────┐
                        │   Executive Supervisor   │
                        │ (Intent & Graph Router)  │
                        └────────────┬─────────────┘
         ┌───────────────────────────┼───────────────────────────┐
         ▼                           ▼                           ▼
┌─────────────────┐         ┌─────────────────┐         ┌─────────────────┐
│ Inventory Agent │         │   Sales Agent   │         │  Finance Agent  │
│ • Low-stock gap │         │ • 7d/30d trends │         │ • Margins & GST │
└────────┬────────┘         └────────┬────────┘         └────────┬────────┘
         │                           │                           │
         ▼                           ▼                           ▼
┌─────────────────┐         ┌─────────────────┐         ┌─────────────────┐
│ Supplier Agent  │         │ Customer Agent  │         │   BI Analytics  │
│ • Drafts POs    │         │ • Credit/repeat │         │ • KPI synthesis │
└────────┬────────┘         └─────────────────┘         └─────────────────┘
         │
         ▼
┌──────────────────────────────────────────────────────────┐
│            Human-in-the-Loop Approval Queue              │
│   Manager/Owner Reviews Draft PO ──▶ Approve / Reject    │
└──────────────────────────────────────────────────────────┘
