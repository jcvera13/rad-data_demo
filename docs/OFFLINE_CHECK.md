# Offline reader reconciliation

## Inventory on dev

| Responsibility | Implementation and boundary |
|---|---|
| Historical demo database | make_demo_db.py builds the synthetic exams table and reference file. localdb.py validates the exam columns, loads one row per exam, cleans dates, and records fallback provenance. |
| Source adapters | edge/sources.py reads saved Fluency CSV, saved PHP completed-detail, Order Search and distribution HTML, and packaged AMICAS XML fixtures. Source meanings and unconfirmed production layouts are in [Data sources](DATA_SOURCES.md). |
| Observation schema | edge/model.py defines the versioned allowlist, issuer-scoped accession HMAC, timestamp policy and stable event fingerprint. |
| SQLite staging | edge/delivery.py stores event ID and body in observation, sealed payload and manifest in outbox, and sender/batch manifests in receipt. Transfer and receive are independent commands in edge/__main__.py. |
| Lookup | examcalc.py implements exact and prefix matching. edge/history.py maps a procedure code to a controlled description, then reads only explicit WorkUnits for reference WU. |
| Daily totals | edge/history.py groups first-final evidence by accession before testing reader and date agreement. Procedures contribute WU once per distinct code. tiles.py and app.py continue to serve the existing exam-table reports. |
| Access and UI | access.resolve_user maps configured accounts. access.own_rows, all_rows and group_rows serve existing views. For the optional demo history panel, access.own_history passes the mapped reader into the SQLite query and returns personal aggregates and personal capture time. No shared Streamlit data cache is used for that query. |
| Checks | checks.py exercises legacy reporting and access against make_demo_db.py output. edge/test_offline.py, test_history.py, test_recovery.py and test_reconciliation.py exercise the offline pipeline, report, recovery and member panel. |

## Synthetic answer sheet and results

The hand-authored expected_accessions.csv and expected_daily.csv in edge/fixtures are separate from the importer. The fixture contains four synthetic accessions. Number 0001 has two procedures and a later update; it earns one accession credit. Number 0002 has an unmapped procedure. Number 0003 has an explicitly recorded zero WU. Number 0004 names two different readers and stays unresolved for both. Repeated PACS activity earns no credit.

| First-final day | Reader | Provisional accessions | Recorded WU | Reference WU | Unmapped procedures |
|---|---|---:|---:|---:|---:|
| 2026-11-29 | demo_rad01 | 2 | 4 | 2.50 | 1 |
| 2026-11-30 | demo_rad03 | 1 | 0 | unavailable | 0 |

The receiver matched both answer sheets: zero missing or extra eligible keys, zero reader or day differences, and zero WU differences. The disputed accession was the only unresolved key. No new credit appeared on December 3. These results exercise the synthetic rules. Production verification still needs an independent first-final export and confirmation of original signer attribution.

## Reproduce and view

Run `python -m unittest -v edge.test_reconciliation` from the checkout with the app and edge dependencies installed. To view the fixture interactively, follow [the edge runbook](EDGE.md) using edge/fixtures/reconciliation.csv as the Fluency input. In a local copy of rad_data.json, keep demo enabled and set edge_receiver to the receiver database path, edge_catalog to edge/fixtures/procedures.csv and edge_reference to edge/fixtures/wu_reference.csv. Paths resolve relative to the config file. Select it with RAD_DATA_CONFIG and open My data as demo_rad01 or demo_rad03. Each sees their own observed first-final dates and latest capture of eligible evidence. The view reads the saved receiver while collectors and transport are stopped. The Streamlit regression test switches between both member accounts on the My Data page and verifies that an invalid optional WU reference leaves the regular report available.
