# Codex Instructions

Read and follow `AGENT_POLICY.md`. It is the shared source of truth for this
repository.

Codex-specific commit attribution:

```text
Co-authored-by: Codex <codex@openai.com>
Agent-Session: [session-id]
```
## Audit & Token Governance Rules
- **NO SUBAGENT SWARMS:** Do not spawn parallel subagents or background workers unless explicitly instructed in the prompt. Execute all file reads, tests, and static checks sequentially in the primary thread.
- **NO SPECULATIVE FULL-REPO DUMPS:** Never `cat` or read entire directories blindly. Use `rg` (ripgrep) and targeted file reads (`sed -n` or line ranges) to inspect specific routes, services, and components.
- **CHECKPOINT AFTER EVERY SLICE:** Update `codebase-analysis-progress.md` at the end of each module audit with: `[Status]`, `[Verified Bugs]`, `[UI/Backend Contract Mismatches]`, and `[Recommended Fix]`.
- **READ-ONLY BY DEFAULT:** Do not modify application source files or open PRs during an audit pass unless explicitly told to enter `FIX MODE`.
## FilaOps Architecture & Stack Guardrails
- **Backend (`backend/app/`):** FastAPI + SQLAlchemy 2.0 + Pydantic + Alembic on PostgreSQL 16+.
  - Keep all business logic, MRP netting, BOM rollups, and GL journal postings inside `backend/app/services/`, never inside `api/v1/endpoints/`.
  - All financial, cost, and filament weight calculations must preserve exact precision (`Decimal` / explicit rounding rules)—flag any `float` math on currency or inventory quantities.
  - Auth uses `httpOnly` cookie JWTs with `admin` and `operator` roles; every mutating endpoint must explicitly enforce role checks.
- **Frontend (`frontend/src/`):** React 19 + Vite + Tailwind CSS.
  - Reuse shared hooks (`useApi`, `useCRUD`) and shared components in `frontend/src/components/` instead of duplicating fetch/modal/table state in page views.
  - Always handle loading, empty, and FastAPI `422`/`400` error states explicitly so UI actions never fail silently.

## Verification & Command Budget
- **Targeted Tests Only:** Run single-file test commands during investigation (`pytest backend/tests/test_<module>.py -v` or `npm test -- <ComponentName>`). Only run the full suite (`pytest backend/tests/` and `npm test`) once at the end of a `FIX MODE` sprint.
- **Skip Generated/Static Files:** Do not read `package-lock.json`, `docs/`, `mkdocs.yml`, or historical `alembic/versions/` files unless auditing a specific migration conflict.
