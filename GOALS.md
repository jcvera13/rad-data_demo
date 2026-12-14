# Rad-Data — Goals

Updated 2026-12-13. Owner: jcvera. Development takes place on a separate workstation. The clinical Windows PACS workstation supports per-user Python 3.13 and has access to the internal PHP tables and XML interface.

## Primary outcome
A persistent, accession-indexed daily exam read log and historical counter, using historical Fluency exports, authorized PHP reporting views and optional XML activity. Reporting must remain available when XML or remote connectivity is unavailable. Show completed exams and mapped WU/PPC by reader and Pacific read date, with explicit source coverage and verification status.

## Release gates
| Milestone | Acceptance criteria |
|---|---|
| M0 — inventory | Existing modules, schema, endpoints and fixtures inventoried; source coverage and unknowns recorded; no live calls needed. |
| M1 — offline ingestion | XML and saved HTML/CSV fixtures parse to canonical records; replay is idempotent; login payloads discarded; malformed inputs safely rejected. |
| M2 — historical log | Eligible first-finalized accessions counted once; original dates retained after addenda; known and missing WU reported separately; regression tests pass. |
| M3 — daily counter | Personal provisional/verified totals and activity log in existing Streamlit UI; stale or incomplete source banner; no raw accession displayed. |
| M4 — approved live pilot | Read-only local watcher and RadFetch retrieval enabled only after approval; coverage measured against an independent daily export; no unexplained mismatches in agreed pilot scope. |
| M5 — optional workload | Timestamped assignment snapshots and remaining WU if authorized endpoint and semantics are validated. |

## Status on dev

| Milestone | Current evidence and remaining work |
|---|---|
| M0 | Source definitions and architecture are documented. A consolidated inventory of reusable import, lookup, schema, UI and test components remains open. |
| M1 | The synthetic offline gate passes. RadFetch parses saved CSV and PHP tables. RadCapture accepts packaged XML fixtures only. The SQLite outbox and separate receiver support replay and reject malformed batches. |
| M2 | The read-only history command groups provisional first-final accessions by day and reader. It reports recorded WU, reference-matched WU, and missing or conflicting procedure values separately. Independent first-final evidence and reader reconciliation are pending. |
| M3 | Daily history and source capture times are available to the offline operator. Personal Streamlit history, verified counts and stale-feed indicators remain open. |
| M4 | Live access remains disabled. Pilot acceptance requires producer validation, independent reconciliation and Windows tests demonstrating that collection cannot interfere with clinical interface files. |
| M5 | Assignment snapshots remain deferred pending validation and authorization. |

The 12 synthetic edge tests pass on the current schema. The recovery drill restored coordinated sender and receiver backups both before receiver commit and after commit with acknowledgement interrupted. Replay preserved daily counts, WU and receipts. Older-schema upgrades and independently timed backups remain untested. See the [edge runbook](docs/EDGE.md) for reproduction commands.

## Out of scope for MVP
Enterprise-wide agents, direct SQL Server integration, production hosting deployment, new authentication stacks, clinical write-back, comprehensive reading-time estimation, and QGenda integration. Preserve future compatibility with approved infrastructure.


Approved remote hosting options for evaluation are Snowflake, Google Cloud Run with persistent storage, and a self-hosted server. The ingestion protocol remains independent of that choice.
