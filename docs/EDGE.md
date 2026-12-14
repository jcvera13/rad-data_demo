# Offline edge collection and delivery

Development and Codex run on a separate workstation. The Windows PACS workstation supports per-user Python 3.13 and has access to internal PHP reports and production interface XML. Approved files can leave that workstation. The first implementation exercises the boundary entirely with synthetic saved files. Streamlit continues to use its existing reporting database even when the collectors and transport are stopped.

## Interface integrity

Live XML collection is disabled. The capture command accepts only the names of bundled synthetic fixtures. It has no watch directory or live switch. Production interface files must never be modified, moved, deleted, exclusively locked, or otherwise disturbed. A future Windows adapter requires owner approval and a Windows concurrency test demonstrating read-only opens with FILE_SHARE_READ, FILE_SHARE_WRITE and FILE_SHARE_DELETE, prompt closure, skipped inaccessible or partial files, and continued writer rename and replacement. A missing observation is a coverage gap.

## Run the synthetic slice

Use a fresh per-user virtual environment with Python 3.13. Install edge/requirements.txt for HTML parsing and the Windows timezone database. Use a private temporary working directory outside the checkout for databases and the handoff. The example assumes the repository is importable and paths to fixtures resolve from the checkout. Set RAD_EDGE_KEY_HEX to 32 fresh random bytes encoded as hex. Keep the same test key across invocations.

    python -m edge --db /tmp/rad-demo/edge.sqlite radfetch edge/fixtures/fluency.csv --issuer demo --sender synthetic
    python -m edge --db /tmp/rad-demo/edge.sqlite radfetch edge/fixtures/completed.html --issuer demo --sender synthetic
    python -m edge --db /tmp/rad-demo/edge.sqlite radcapture activity --issuer demo --sender synthetic
    python -m edge --db /tmp/rad-demo/edge.sqlite transfer /tmp/rad-demo/handoff
    python -m edge --db /tmp/rad-demo/server.sqlite receive /tmp/rad-demo/handoff
    python -m edge --db /tmp/rad-demo/edge.sqlite transfer /tmp/rad-demo/handoff
    python -m edge --db /tmp/rad-demo/server.sqlite status

On Windows substitute private per-user paths. Use separate sender and receiver databases. Each transfer makes one attempt per pending batch. Rerun after interruption. Preserve the sender database for replay until receipt. Use SQLite's backup API for consistent offline backups. Treat all databases and handoff files as sensitive. A keyed accession token is a pseudonym.

## Version 1 contract

The executable observation allowlist is in edge/model.py. The source, event, source field, original timestamp and normalized time tuple travel together. The tuple contains precision, nullable UTC instant, Pacific calendar date and conversion policy or quality flag. Captured time is independent of clinical time. The accession token includes the issuer and preserves leading zeroes. The event digest excludes capture time for repeat delivery. Identical synthetic events without upstream IDs collapse; verifying real event identity is a collection prerequisite. Fluency WU and wRVU remain separate nullable values. PHP ExamValue is unmapped. Activity and latest updates cannot contribute first-sign credit.

Status reports source observation counts, minimum and maximum known dates and last capture UTC. These dates represent observed coverage only. Distinct procedure codes remain available within each accession. Consistent historical first-final dates with one named reader yield provisional accessions. Conflicting dates or readers and missing readers remain unresolved. Independent validation of signer identity and source completeness precedes verified credit.

The manifest carries version, sender, opaque batch ID, observation count and SHA-256 over exact UTF-8 JSONL bytes. The worker publishes payload then manifest using same-directory replacement. The receiver validates the complete batch, commits deduplicated events and its receipt together, then publishes a canonical manifest copy as acknowledgement. Replaying a committed batch regenerates its receipt. A conflicting digest under the same sender and batch fails. Version 1 limits a batch to 8 MiB. Use small synthetic inputs for this slice. The local spool assumes trusted private filesystem access. A checksum provides integrity checking only; remote sender and receipt authentication remain release gates.

Snowflake, Cloud Run backed by persistent storage, and a self-hosted server can implement the same protocol. The receiver writes exclusively to staging. Promotion to an authorized reporting database, verified credits, durable transport, alerting, retention and access controls require separate acceptance.

## Daily history on the offline receiver

Use the reporting workstation's application requirements (including pandas) and the edge requirements. The history command opens an existing SQLite database read-only. It is an operator command for synthetic staging data. The optional synthetic My Data panel reads only the mapped reader’s history; see [the reconciliation check](OFFLINE_CHECK.md).

    python -m edge --db /tmp/rad-demo/server.sqlite history --start 2026-11-01 --end 2026-11-30 --catalog edge/fixtures/procedures.csv --reference edge/fixtures/wu_reference.csv
    python -m unittest discover -v -s edge -t .

Ranges are inclusive first-final calendar dates. Each consistent accession contributes once on its Fluency date and reader. Each distinct procedure on that accession contributes at most once to WU. Unknown readers and conflicting attribution are withheld before date filtering. The unresolved count and source capture times cover the whole database. Verified counts are null pending independent first-final evidence. Source freshness is the capture time of the latest stored observation; replay of unchanged data does not establish a new coverage date.

Recorded WU takes precedence, including zero. When it is absent, an optional versioned pair of local files maps procedure code to a controlled description and then matches that description through ExamAudit's exact/prefix matcher. The reference must explicitly supply WorkUnits. The command returns separate recorded and reference subtotals as decimal strings, null when unavailable, plus counts of unmapped procedures and conflicting WU. Preserve both input files with their returned SHA-256 digests to reproduce a calculation. The bundled files contain synthetic values only.

Saved order and distribution tables use candidate headers from synthetic fixtures. Order milestones and delivery times are activity evidence. Naive timestamps from these layouts have an unverified zone. Confirm deployed headers, timezone and scope before any live adapter.

## Current-schema backup and restore drill

Run `python -m unittest -v edge.test_recovery` with the reporting dependencies installed. The drill creates disposable synthetic sender and receiver databases and first acknowledges a baseline batch. A second batch is pending when all writers stop. The drill takes a coordinated pair of SQLite backups, checks integrity, and restores each into a fresh database. One case stops before receiver commit; the other interrupts acknowledgement publication immediately after commit.

Resume transfer into an empty handoff, run the receiver, then run transfer again to collect the acknowledgement. Compare the restored daily report, source freshness, receipt contents and pending count with an uninterrupted control. Keep the same procedure catalog and WU reference files for the comparison. Coordinating the two backups and starting with an empty handoff matters: an acknowledgement from a newer receiver state could otherwise mark missing data as delivered. Independently timed backups, post-backup data loss, live-host recovery and upgrades from older schemas are outside this drill.

## Saved PHP daily report duplicate check

Pass `--report-date YYYY-MM-DD` to `radfetch` with the saved daily HTML. The command checks both tables and the requested date. It compares Summary AMT with the original Detail ExamAmt by reader and modality before collapsing repeated reporting rows. A successful run prints JSON with raw and deduplicated row counts, provisional accession counts by reader, and conflicts. Conflict entries identify the accession by HMAC token and give one-based positions among Detail body rows, plus the differing field names. If a row for one procedure conflicts, the entire accession is held from this run's output. Keep the saved input in approved storage for review. PHP amounts and conflict details stay in the local report output; the outbox receives eligible activity observations.

A failed validation writes no batch. Header-only responses fail validation. Explicit empty responses require the request evidence below. The command reports on one saved snapshot per run. The append-only outbox retains prior observations and does not revise earlier run results. Reproduce using `python -m unittest -v edge.test_php_daily`.

### Verify a saved zero-result response

Save the response body and a JSON sidecar from the same exchange. The sidecar contains the method, decoded DateFilterString form value, HTTP status, whether the request redirected, and the SHA-256 digest of the exact saved response bytes. Use the captured request and response metadata as the source for these values.

    {
      "method": "POST",
      "date_filter_string": "11/8/2026",
      "status": 200,
      "redirected": false,
      "body_sha256": "<SHA-256 of the saved HTML bytes>"
    }

    python -m edge radfetch empty.html --report-date 2026-11-08 --request-context empty-request.json --issuer demo --sender synthetic

RadFetch accepts the expected report heading and date form with two explicit no-results messages and no result tables only with a matching direct date POST. It prints `response: confirmed_empty` with zero counts and creates no delivery batch. The same HTML with GET context fails. The digest pairs the sidecar with the saved body. The sidecar relies on trusted capture metadata.
