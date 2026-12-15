# Rad-Data — Goals

Updated 2026-12-14. Owner: jcvera. Development takes place on a separate workstation. The clinical Windows PACS workstation supports per-user Python 3.13 and has access to the internal PHP tables and XML interface.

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
| M0 | Source definitions and architecture are documented. The [offline inventory and synthetic reconciliation](docs/OFFLINE_CHECK.md) cover reusable import, lookup, schema, UI and test components. |
| M1 | The synthetic offline gate passes. RadFetch parses saved CSV and PHP tables. RadCapture accepts packaged XML fixtures only. The SQLite outbox and separate receiver support replay and reject malformed batches. |
| M2 | The read-only history command groups provisional first-final accessions by day and reader. It reports recorded WU, reference-matched WU, and missing or conflicting procedure values separately. All three eligible synthetic accessions match the independent answer sheets by reader, date and WU. One disputed accession remains excluded. Independent producer first-final evidence and clinical reader reconciliation are pending. |
| M3 | The optional synthetic My Data panel shows personal provisional counts, observed dates and last eligible capture. A Streamlit test switches between two members on the actual My Data page with the workers stopped and confirms that a bad WU reference leaves the legacy reports available. The offline counter now publishes validated PHP snapshots to My Data with reader-scoped counts and freshness indicators. Verified counts remain open. Personal activity logging remains open. |
| M4 | Live access remains disabled. The report-fed pilot requires approved read-only PHP access, validated clinical sign-in and reader mapping, and reconciliation with an independent first-final export. Optional live XML capture separately requires Windows tests demonstrating that collection cannot interfere with clinical interface files. |
| M5 | Both saved Assigned pages reconciled Summary counts and WU to Detail. Pacific timestamp meanings are documented. Synthetic adapters, snapshot history, and remaining-WU views remain pending, along with authorization for live access. |

The 19 synthetic edge tests pass on the current schema. The recovery drill restored coordinated sender and receiver backups both before receiver commit and after commit with acknowledgement interrupted. Replay preserved daily counts, WU and receipts. Older-schema upgrades and independently timed backups remain untested. See the [edge runbook](docs/EDGE.md) for reproduction commands.

### RadFetch daily PHP validation

- Duplicate replay passed. Summary AMT and raw Detail ExamAmt both totaled 8. Six Detail rows became five after removing one identical duplicate. RadFetch flagged one accession with conflicting reader and ExamValue fields and withheld it. The two remaining eligible procedure rows counted as one provisional accession. A partial response preserved the prior batch.
- Zero-result replay passed. The same HTML yielded zero eligible accessions and no batch with a direct HTTP 200 POST for 11/8/2026 and was rejected with initial GET metadata. Wrong or invalid dates, redirects, failed HTTP status, missing context and a body digest mismatch were also rejected.
- December 3, 2026 passed PHP-to-RadFetch reconciliation. The saved PHP report and RadFetch CSV each contained 782 detail rows. Removing five identical duplicates yielded **777 provisional completed accessions**. All 10 reader counts matched, with zero missing or extra rows by accession, exam code, reader, and report date, and zero accessions withheld for conflicts. PHP Summary and Detail both totaled 791 amount units, with all 100 reader-by-modality cells matching. Recorded WU matched row for row, with a deduplicated subtotal of 2,753.24 WU and 14 rows missing WU.
- Independent Fluency first-final verification for December 3 remains pending. The scheduled independent export currently covers dates through September 2026. Live retrieval remains pending.

### Daily counter acceptance checks, December 14, 2026

- Owner demo, reader switching. For the December 3 fixture, My Data showed 1 provisional accession for demo_rad01, 0 for demo_rad03, and 1 again after switching back.
- Owner demo, missing date. December 4 displayed the waiting message. Returning to December 3 restored the saved count of 1.
- Automated recovery, disposable synthetic database. Running `python -m unittest -v edge.test_counter` passed (1 test). A partial refresh retained 1 with a warning, a later confirmed empty POST published 0, and replaying the older snapshot retained 0.

## Next report-fed milestone

The [offline daily counter](docs/README_OFFLINE_COUNTER.md) retains the latest validated PHP result per day, including confirmed zeroes, and preserves it across rejected refreshes. Next, reconcile representative clinical days by accession, reader, date and WU after access approval. The optional Assigned workflow can proceed independently.

The local demo reference now uses 10.32 WU for MRBRBDIWWO. The wider WU reference review is pending, including unresolved and changed entries. Clinical first-final validation is a separate release gate.

## Out of scope for MVP
Enterprise-wide agents, direct SQL Server integration, production hosting deployment, new authentication stacks, clinical write-back, comprehensive reading-time estimation, and QGenda integration. Preserve future compatibility with approved infrastructure.


Approved remote hosting options for evaluation are Snowflake, Google Cloud Run with persistent storage, and a self-hosted server. The ingestion protocol remains independent of that choice.
