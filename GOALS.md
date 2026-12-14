# Rad-Data — Goals

Updated 2026-12-11. Owner-led, local-first MVP; IT bandwidth is limited.

## Primary outcome
A persistent, accession-indexed daily exam read log and historical counter, using accessible local XML and authorized PHP reporting views. Show completed exams and mapped WU/PPC by reader and Pacific read date, with explicit source coverage and verification status.

## Release gates
| Milestone | Acceptance criteria |
|---|---|
| M0 — inventory | Existing modules, schema, endpoints and fixtures inventoried; source coverage and unknowns recorded; no live calls needed. |
| M1 — offline ingestion | XML and saved HTML/CSV fixtures parse to canonical records; replay is idempotent; login payloads discarded; malformed inputs safely rejected. |
| M2 — historical log | Eligible first-finalized accessions counted once; original dates retained after addenda; known and missing WU reported separately; regression tests pass. |
| M3 — daily counter | Personal provisional/verified totals and activity log in existing Streamlit UI; stale or incomplete source banner; no raw accession displayed. |
| M4 — approved live pilot | Read-only local watcher and RadFetch retrieval enabled only after approval; coverage measured against an independent daily export; no unexplained mismatches in agreed pilot scope. |
| M5 — optional workload | Timestamped assignment snapshots and remaining WU if authorized endpoint and semantics are validated. |

Target a first offline vertical slice in a few focused development sessions; validate live sources over several reading days. Estimates are planning goals, not guarantees. A complete personal live counter is conditional on reliable first-sign evidence. Historical coverage depends on export availability.

## Out of scope for MVP
Enterprise-wide agents, direct SQL Server integration, cloud hosting, new authentication stacks, clinical write-back, comprehensive reading-time estimation, and QGenda integration. Preserve future compatibility with approved infrastructure.

