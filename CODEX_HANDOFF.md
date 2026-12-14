# Codex handoff — Rad-Data

## Start here
Read AGENTS.md, Goals.md and all docs in this bundle. Inspect actual repository tree, Git status, existing tests, configuration, localdb.py, examcalc.py, access.py, app.py and any RadFetch integration. Names may differ; report actual paths. Do not assume a dedicated completed-read local log exists. Do not rewrite working application.

## First task: offline vertical slice
1. Inventory current import and lookup functions, DB schemas, UI and test harness. Identify reusable adapters and propose a minimal additive plan. Record discrepancies and explicit assumptions.
2. Add synthetic XML fixtures for StudyOpen/StudyClose/Reported/Login, including malformed and repeated events. Add saved synthetic HTML/CSV fixtures representing Order Search, distribution and historical Fluency. No real clinical files or live endpoints in Codex.
3. Implement allowlisted pure parsers and source-specific normalization; no live watcher/network yet. Reported must stay activity-only unless fixture rules represent validated first-sign evidence. Implement timestamp policy tests from docs/COUNTING_RULES.md.
4. Add idempotent local persistence or adapt current importer. Preserve prior records and privacy boundaries. Test migration against synthetic copy, rollback, restart and duplicate input. Use existing WU matching functions.
5. Deliver a minimal daily/history query and tests that show verified vs provisional counts, unmapped WU, source freshness and no duplicate credit. Reuse Streamlit UI only once data layer passes. Do not change auth rules.

## Follow-on tasks (separate changes)
- Approved local watcher: test partial writes, rapid overwrite, duplicate notifications, restart; report limitations.
- Approved RadFetch live adapter: test pagination, filtered scope, schema drift, outages and auth failure using mocks before enabling. No hardcoded internal addresses or credentials.
- Reconciliation: compare distinct eligible accession keys against independently supplied first-final export by day/reader; quantify missing and extra keys, WU differences and date shifts. Owner reviews discrepancies before production claims.
- Optional assignment snapshots and workload views only after endpoint validation.

## Definition of done
Each change is bounded and reviewable; tests executed and results reported; synthetic demo reproducible; no production data/secrets in Git; no clinical system writes; documented limitations and rollback. Report files changed, test commands/results, unresolved assumptions, next task. Request approval before architecture/security/business-rule changes or live access; continue safe offline work where possible. Do not push or deploy without explicit authorization.

## Paste into Codex
Read AGENTS.md, Goals.md, docs/DATA_SOURCES.md, docs/COUNTING_RULES.md, docs/ARCHITECTURE.md and CODEX_HANDOFF.md. Inspect the existing repository first, then implement only the first offline vertical slice using synthetic fixtures and minimal additive changes. Preserve existing authorization, localdb.py and examcalc.py behavior. Run tests and report actual results, risks and the next bounded task. Do not access production data or endpoints, deploy, or push changes. If an architectural or security decision is needed, present the plan for approval and continue safe independent offline work.

