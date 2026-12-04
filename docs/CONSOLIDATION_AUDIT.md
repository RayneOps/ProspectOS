# ProspectOS Consolidation Audit & Capability Map

**Date:** 2026-11-29  
**Author:** OpenCode engineering agent  
**Scope:** Independent audit of VenturePilot, current ProspectOS architecture specs, RayneOps-Web marketing site, and Explee product references.

---

## 1. Executive Summary & Repository Topology

This audit establishes the definitive consolidation strategy for the RayneOps Go-To-Market Operating System (**ProspectOS**) by reconciling the reference codebases (**VenturePilot** and **RayneOps-Web**) against the authoritative design specifications in `docs/engineering/`.

### Repository Resolution (Three-Repository Target)
Reconciling Prompt 0 (two-repo design) and Prompt 1 (three-repo target), the production architecture comprises three distinct, decoupled repositories:
1. **`prospectos` (Canonical Platform):** The core FastAPI + Next.js application containing the five GTM workstreams, AI agent registry, NVIDIA NIM provider integration, Celery background workers, and PostgreSQL database.
2. **`prospectos-marketing` (ProspectOS Marketing & Growth):** Standalone landing pages, product configurators, and interactive demos for ProspectOS ("Your Autonomous GTM Team").
3. **`rayneops-website` (RayneOps Corporate Website):** The existing RayneOps corporate marketing site (`RayneOps-Web`), maintained independently with its Brevo enquiry pipeline and design system.

---

## 2. Nine-Foundation Capability Map & Reuse Matrix

| Foundation | VenturePilot Implementation Status | ProspectOS Target Architecture | Reuse & Consolidation Decision |
|---|---|---|---|
| **1. Monorepo & Structure** | Monorepo (`apps/api`, `apps/web`, `workers/celery`, `packages`) with inconsistent lockfiles. | Modular monolith (`apps/api`, `apps/web`, `packages/shared-contracts`). | **Adopt ProspectOS structure.** Clean up duplicate lockfiles and missing service scaffolds. |
| **2. Backend & Framework** | FastAPI + Uvicorn, Python 3.14/3.12, SQLAlchemy 2 synchronous sessions. | FastAPI + Uvicorn, Python 3.12/3.13, SQLAlchemy 2 sync DB + Celery async workers. | **Reuse VenturePilot API patterns** (routers, idempotency middleware, error handling) while aligning models with ProspectOS specifications. |
| **3. Database & Migrations** | PostgreSQL + Supabase schema, pgvector, pg_trgm, migration 002 (idempotency). | PostgreSQL 16, complete entity catalog across identity, intelligence, prospecting, outreach, pipeline, ops. | **Adopt ProspectOS entity design.** Port VenturePilot's idempotency and RLS migration patterns into initial Alembic migrations. |
| **4. Auth & Authorization** | Supabase Auth (JWT in headers, cookie session) + custom API membership checks (`_require_org_access`). | Custom FastAPI auth (Argon2id hashing, access JWT + HttpOnly rotating refresh token) + RBAC (`requires_permission`). | **Adopt ProspectOS auth design.** Replace external Supabase Auth dependency with self-contained FastAPI auth and Fernet credential encryption. |
| **5. AI Provider & Orchestration** | Hardcoded NVIDIA model slugs (`meta/llama-3.2-11b-vision-instruct`) in `base_agent.py`; LangGraph single-node stub. | `AIProvider` protocol abstracting NVIDIA NIM (chat, embeddings, reranking) with config-driven model profiles. | **Adopt ProspectOS AI architecture.** Discard VenturePilot's hardcoded literals and stub graph; implement real NVIDIA NIM provider. |
| **6. Agentic Team & Tools** | 12 specialist agent definitions with UI representations; stub execution (no tools, no budget enforcement, no actual delegation). | 11 specialist agents + Chief of Staff, strict tool permissions, token budgets, approval gates, and execution audit trails. | **Reuse VenturePilot agent UI and catalog definitions.** Rewrite backend execution engine to support real multi-step agent graphs and tool execution. |
| **7. Background Processing** | Custom database task queue with `SKIP LOCKED`, fencing, heartbeat, and retries; Celery configuration present. | Celery 5 + Redis broker/backend with 9 dedicated queues (`research`, `prospecting`, `ai`, `campaigns`, etc.). | **Adopt ProspectOS Celery + Redis architecture.** Combine VenturePilot's durable database queue guarantees with Celery workers. |
| **8. Frontend Shell & Workstreams** | Next.js 15, React 19, Tailwind CSS 3/4, Radix UI, TanStack Query, Axios, Lucide icons, full dashboard shell. | Next.js 16, React 19, Tailwind CSS 4, strict client-side data fetching via shared API client. | **Reuse VenturePilot frontend codebase (`apps/web`)**. Refactor nonfunctional buttons (meetings join/schedule), fix `channel_type` bug, and connect to real backend endpoints. |
| **9. Safety, Governance & Compliance** | Campaign approval UI, basic idempotency keys, unconfigured data provider notices, no live sending by default. | `OUTREACH_LIVE_SENDING` kill switch, suppression lists, bounce/unsubscribe handling, audit logging, request tracing. | **Adopt ProspectOS safety rules.** Enforce strict campaign gating, suppression validation, and audit logging on all consequential actions. |

---

## 3. VenturePilot Architectural Gaps & Technical Debt

1. **Illusion of Autonomous Execution:** VenturePilot's `base_agent.py` and `specialists.py` implement a single LangGraph node that performs a direct LLM call. The `AgentState` schema defines fields for `tool_calls_made`, `budget_used_usd`, `delegation_depth`, `citations`, and `checkpoint`, but **none of these are populated or evaluated during execution**. Tools are never invoked.
2. **Hardcoded AI Provider Literals:** `base_agent.py` hardcodes `NVIDIA_BASE_URL` and specific model slugs (`meta/llama-3.2-11b-vision-instruct`), directly violating AGENTS.md rules requiring all model IDs to come from environment configuration.
3. **Database Constraints & Schema Deficiencies:** Many foreign keys in VenturePilot omit explicit cascades or indexes; several UUID columns lack constraints. ProspectOS's database design (`DATABASE_DESIGN.md`) provides a rigorous multi-tenant ownership model (`account_id`, `workspace_id`) that resolves these gaps.
4. **Nonfunctional UI States:** VenturePilot's frontend includes several placeholders:
   - The Meetings page features non-operational "Join", "View Summary", and "Schedule" buttons.
   - The Settings page contains static, hardcoded integration statuses that do not persist changes.
   - Chat polling is implemented via REST (`refetchInterval: 5_000`), but agents never auto-reply.
   - Document upload successfully stores files in Supabase storage but never enqueues processing (`_process_document` in the worker is a stub that returns `chunk_count=0`).

---

## 4. Consolidation & Remediation Action Plan (Phase 2 & Beyond)

1. **Backend Scaffolding (`apps/api`):** Implement `app/core/settings.py`, logging, security, and permissions based on ProspectOS specifications.
2. **Database & Alembic:** Create SQLAlchemy models matching `DATABASE_DESIGN.md` (fixing model defects in `ops.py`) and generate the initial Alembic migration.
3. **AI & Agent Engine:** Build the `AIProvider` protocol for NVIDIA NIM and implement multi-step agent execution with real tool registries and budget enforcement.
4. **Frontend Integration:** Port VenturePilot's UI components into ProspectOS `apps/web`, wiring up real endpoints and replacing placeholder handlers with functioning workflows.
5. **Verification & Testing:** Execute end-to-end integration tests and security scans during Phase 4 verification.
