# Local-first architecture

The [offline edge implementation](EDGE.md) runs independently of Streamlit. The diagram and logical model below describe the intended reporting integration. The offline receiver stages observations in its own SQLite database.

    Local XML -> RadCapture (proposed adapter) --+
    Saved HTML / PHP -> RadFetch adapter -------+--> validation -> SQLite -> existing UI
    Historical CSV -> existing importer --------+          |
                                                    reconciliation

## Data model (logical names)
- `completed_detail`: preserve existing schema/API where possible; unique canonical exam credit, read_date, reader, mapping version, verification status and provenance. Do not destructively migrate.
- `completed_summary`: derive from eligible detail or preserve compatibility via views. Separate verified/provisional totals.
- `exam_events`: immutable observations with source, event type, source event identity if available, exam key, actor, raw timestamp, normalized instant, capture timestamp and quality flag. Dedup replay by reliable source identity or scoped canonical event fingerprint; avoid collapsing distinct legitimate events solely because content matches.
- `web_snapshots`: source/query scope, capture time, exam key, normalized state and completeness indicator. Preserve changes, not redundant payloads. No inference from partial results.
- `manifest`, `meta`: reuse existing import tracking and settings.
- `ingestion_runs`: start/end, source, success/partial/failure, row counts, rejected counts, last good capture, safe error code.
- `reconciliation`: source discrepancies, resolution, audit history; no silent overwrite.
- `procedure_lookup`: approved versioned references; reuse existing matching logic.

Indexes: unique validated exam credit key; events by (exam_key, event_timestamp_utc), (actor_id, captured_at_utc); completed detail by (reader_id, read_date); snapshot by (source, exam_key, captured_at_utc). Adapt to existing schema and test query plans. Store timestamps in a consistent sortable UTC format, dates ISO YYYY-MM-DD. Use parameterized SQL, transactions, migrations with backup, bounded busy timeout and single-writer coordination. SQLite is a local prototype store, not an enterprise security boundary.

## Collectors
XML: offline parser first; approved watcher later. Do not move, delete, modify, lock exclusively or consume interface files. Skip login before persistence, parse securely with size limits and no external entities, retry partial writes, handle rename/overwrite and restart. Watchers cannot guarantee capture of rapidly overwritten files; report gaps and compare with independent source. No raw payload logging or archives by default.

RadFetch: reuse authorized authentication; config-driven endpoint/filter/pagination/column mapping; default offline; live mode opt-in after approval. Bounded timeout/retries/backoff, no concurrent aggressive polling, stop on auth failures, validate schema and completeness before promotion. Store minimum allowed fields only. Never bypass authorization or collect beyond approved scope.

## Presentation
Existing My Data and Admin access controls apply. Default personal view: daily verified/provisional exams and mapped WU, missing mappings, latest sync, source coverage, searchable pseudonymous exam table. Historical filters and exports follow original privacy rules. Activity counts separate. No new UI framework. No claims of real-time completeness until measured.

