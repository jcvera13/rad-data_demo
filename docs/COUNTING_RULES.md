# Timestamp and counting contract

## Timestamp policies
- Fluency ReportDate = first-finalization calendar date (owner confirmed); preserve date-only precision. Treat as Pacific reporting date subject to boundary verification.
- Fluency ObservationDateTime = last asset update after first sign, including addenda (owner confirmed). Explicit offsets observed to follow Pacific DST; parse supplied offset. Never infer initial signature datetime from it.
- AMICAS HL7 OBR ObservationDateTime is a separate field; its meaning is unverified. Sample coincided with scheduling fields; do not map to report sign.
- CDO: interface timestamps including P_RoyalRIS_IB_Ext are Pacific server time; raw Royal output is UTC; some Royal Report Distribution datasets have fixed −07:00 conversion without DST adjustment. Warehouse often retains both versions. Apply per-field policies, not per-vendor guesses.
- For known fixed UTC−7 wall time, first attach fixed −07:00 then convert to UTC and America/Los_Angeles. Never apply this reversal to DST-aware values or to date-only values.
- PHP Assigned StatusTime and ReportDate are Pacific calendar dates. The Pacific RIS SignedDateTime is set at first imaging completion and updates at first interpretation completion. Retain prior observed values with their state and capture time. Apply America/Los_Angeles rules to offset-free timestamps and confirm the interpretation status before using the timestamp for first-sign credit.
- AMICAS TimeGenerated has unverified zone; AccessTime appears to be epoch seconds but meaning unverified. Do not use AccessTime as current open time. Capture UTC separately; label observation time as such, not signature time.
- Store raw timestamp, source field, precision, UTC instant (nullable), Pacific datetime/date (nullable), conversion rule and quality flag. Explicit offset wins; quarantine ambiguous/nonexistent naive local DST times unless independently resolved. Never fabricate midnight for date-only values. Preserve old raw values when corrections occur.

## Credit rules
- One eligible first-finalized exam per validated exam key. Distinguish report count from accession count; support report-to-many-accession mapping only after validation.
- No credit for opens, closes, prior reviews, preliminary reports, canceled orders, delivery or repeated final snapshots. Reported is candidate evidence only; if first-finalization cannot be distinguished, show reported activity but not new reads.
- Use provisional credit only when validated rules support first finalization and reader; reconcile with authoritative historical exports. Pending or conflicting events remain visible separately. Retain original date and reader after addendum; corrections require audit trail.
- Do not assign authenticated PACS actor as signing physician without evidence. Unknown reader stays unknown.
- WU, wRVU, PPC and ExamValue are distinct until mappings verified. Missing WU stays null; display mapped subtotal and unmapped count. Do not multiply by ExamAmt until semantics verified. Version mappings and retain historical attribution.
- TAT requires trustworthy acquisition completion and initial precise signature time. No date-only, latest update or fallback timestamps as substitutes.
- Assignment snapshots measure observed state at fetch time; disappearance is not proof of completion or reassignment. Historical state before collection is unknown.

## Required synthetic examples
1. First signed Nov 29; addendum Dec 3: one credit Nov 29, zero new reads Dec 3.
2. UTC Nov 30 00:01 = Pacific Nov 29 16:01; fixed UTC−7 representation 17:01 corrects to 16:01 PST.
3. DST fall-back ambiguous local 01:30 without offset: flagged; explicit −07:00 and −08:00 represent different instants. Spring-forward nonexistent times flagged.
4. Repeated XML open/close and repeated final snapshots: no new read; replay of same final yields one credit.
5. Combined report, two valid accessions: two eligible exam credits only if linkage and eligibility proven; report count one.
6. Missing WU, unknown reader, conflicting dates, duplicate accession across issuers: flag; no silent merge or invented value.

