# Data sources and field index

Status labels: **confirmed** = owner definition or supplied workflow diagram; **observed** = sample evidence only; **candidate** = validate before use. Paths are logical interface locations; configure real directories outside Git.

| Source | Available evidence | Intended role |
|---|---|---|
| AMICAS `output.xml` | Accessible; diagram shows Login, StudyOpen, StudyClose | PACS activity only; skip Login entirely |
| AMICAS `IN/MRS/*.xml` | Diagram shows Reported on Fluency sign | Candidate signature feed; inspect synthetic/de-identified sample and verify modality coverage, first-sign vs amendment and retention |
| PHP completed detail | Owner confirmed that Radiologist identifies the original signing radiologist. Workbook examples cover a standard completion and an addendum cycle. | Candidate provisional daily counts. Validate report coverage, completeness signals, and first-final date behavior across representative cases. |
| PHP Order Search | Accessible SQL Server-backed web view | Exam metadata, acquisition and latest result state |
| PHP Report Distribution Search | Accessible web view | Delivery and status; not first-sign authority |
| PHP assignment/UnreadOnly | Candidate, access and completeness unverified | Optional workload snapshots |
| Fluency historical exports | Prior exports discussed; current cadence and availability vary | First-finalization date and historical reconciliation when available |
| Royal exports | Raw UTC per CDO; some reports fixed UTC−7 | Supplemental timing, reader and metadata; verify field mutability |
| Fluency capture logs / PACS HTML logs | Diagram lists these; not assumed accessible | Later investigation only |

## Canonical mapping (candidate paths; verify exact nesting and types against fixtures)
| Canonical field | Source field | Rule |
|---|---|---|
| exam_key | AccessionNumber / Accession | HMAC of normalized accession + validated issuer namespace; retain leading zeros; no raw accession in outputs |
| exam_id | ExamId | Secondary RIS identifier; verify uniqueness |
| study_key | StudyInstanceUID | Restricted pseudonymous linkage if necessary |
| event_type | Event | Allowlist StudyOpen, StudyClose, Reported; unknown types counted only as diagnostics |
| actor_id | AmicasUserProfile/UserId | PACS actor, not automatically signing reader |
| exam_description | StudyDescription / ExamDescription | Controlled procedure metadata only |
| procedure_code | OBR universal service identifier / ExamCode | Prefer approved code mapping; exact paths subject to fixture inspection |
| modality | Modality | Normalize via explicit dictionary |
| facility | Institution / FacilityName | Source-specific crosswalk |
| image_count / series_count | NumStudyImages / NumStudySeries | Optional complexity data |
| event_timestamp_raw | TimeGenerated | Zone unverified; capture timestamp separate |
| read_date | Fluency ReportDate | Confirmed first-finalization date |
| latest_asset_updated_at | Fluency ObservationDateTime | Confirmed latest asset update |
| first_signing_reader | historical Radiologist or validated signature field | Verify original vs amendment attribution |
| first_finalized_at | validated first signature source | Nullable until proven |
| exam_started_at / exam_completed_at | Order Search DateStarted / DateCompleted | Acquisition milestones, not reads |
| latest_resulted_at | Order Search DateResulted | Observed mutable after addendum |
| interface_updated_at | Order Search UpdatedDate | Latest interface update |
| result_status | OBR ResultStatus / web status | State, not new completion evidence |
| exam_value | ExamValue | Preserve source measure; verify WU equivalence and ExamAmt behavior |
| wu / ppc | approved procedure reference | Separate measures; version mapping |

Document exact source path, type, precision, nullable policy, validation status, timezone, refresh cadence, filter/pagination behavior, and ownership in a versioned registry. Never store PID, report text, OBX narrative, passwords, tokens or full XML by default. Metadata and pseudonyms remain sensitive.


The implemented offline adapters accept synthetic Fluency CSV, saved PHP completed-detail, Order Search, and distribution fixture tables, and packaged AMICAS activity XML. See [the offline protocol and source limitations](EDGE.md). Production XML and internal PHP access reside on the clinical Windows workstation. Development runs separately.

## PHP completed-detail evidence

The owner confirmed that `Radiologist` identifies the original signing radiologist. The standard completion example shows `ReportDate` and `ObservationDateTime` on the same calendar day. In the addendum example, `ReportDate` precedes `ObservationDateTime` by several days, and Order Search `DateResulted` falls on the later update day. This supports using the report calendar date provisionally and retaining update timestamps as activity evidence.

The owner confirmed that the date form returns all reported/final studies for the submitted `ReportDate` on one page, with a Summary table followed by a Detail table. The visible page shows Summary amount columns by reader and modality. Detail uses `ObservationDateTime, ReportDate, MRN, Accession, ExamCode, ExamDescription, Modality, ExamAmt, ExamValue, Radiologist, Assignment`. `ReportDate` appears as M/D/YYYY, and exam codes may contain spaces. MRN is outside the ingestion allowlist.

Validate both table schemas and verify that their dates match the requested date. If Summary AMT and Detail ExamAmt cover the same scope and measure, compare their sums per reader and modality to detect incomplete or inconsistent results. The legacy RadFetch on main has a candidate per-reader Total (AMT) reconciliation. Confirm the measure before treating the comparison as a live completeness gate. Retain the last complete snapshot when validation fails.

The owner confirmed that a date with zero reported exams renders neither result table. The captured response retains the `Fluency Volume - RMG - Daily` heading and the date form and displays “There were no results that matched your search.” twice. The date input appears blank. Use the heading and explicit messages to recognize the candidate empty layout. Before publishing a zero, verify that it came from a successful submission for the requested date and that the initial page or a rejected date cannot produce the same response. A response that fails these checks leaves the last complete snapshot in place.

### Expected Detail ExamAmt

The owner confirmed that the following description and code pairs each have ExamAmt 2. All other exams have ExamAmt 1.

| ExamDescription | ExamCode | ExamAmt |
|---|---|---:|
| CTA CHEST/ABDOMEN/PELVIS WITH IV CONTRAST | 71275 CAP | 2 |
| CT CHEST/ABDOMEN/PELVIS W/ CONTRAST | 71260 CAP | 2 |
| CT CHEST W/CONTRAST ABDOMEN W/WO CONTRAST PELVIS W/ CONTRAST | 71260 ABD PEL | 2 |
| CT CHEST/ABDOMEN/PELVIS W/O CONTRAST | 71250 CAP | 2 |

Use these values to validate Detail amounts. Each eligible accession still contributes one completion. A single exception row can contribute two amount units to the proposed Summary reconciliation.

The one-year query returned the following record counts and observed maximum amounts by code. RecordCount counts all records for the code in that query. MaxExamAmt is the largest amount observed for the code.

| ExamCode | RecordCount | MaxExamAmt |
|---|---:|---:|
| 71275 CAP | 48 | 2.0 |
| 71260 CAP | 987 | 2.0 |
| 71260 ABD PEL | 244 | 2.0 |
| 71250 CAP | 167 | 2.0 |

The saved December 3, 2026 page reconciled exactly. Summary Total (AMT) and the sum of Detail ExamAmt both reached 791. All 10 reader totals and 100 reader-by-modality amount cells matched, including zero cells. All Summary and Detail rows showed the requested ReportDate. Detail contained 782 rows and 777 distinct accession-and-code pairs. Five pairs appeared twice with identical row contents. Compare amounts on the original Detail rows before deduplicating for completion credit. This verifies the comparison on one saved report.

The saved November 8 zero-exam response and the saved initial page before the workday have identical visible text. Both show an empty DateFilterString field, two no-results messages, and neither result table. The owner confirmed entering 1797206399999 in the date field. That response displayed the form, no result tables, and no no-results messages. This establishes the observed behavior for that numeric input. The visible no-results messages alone cannot verify an empty result for a specific date. Validation still needs request and response evidence that the server accepted the submitted date.

The supplied network capture shows a form POST with DateFilterString for December 13, 2026. The server returned HTTP 200 without a redirect and included Summary and Detail rows for that date. The initial GET also returned HTTP 200 and showed both no-results messages. This confirms how a nonempty date submission is sent and why HTTP 200 alone cannot verify an empty result. The capture contains no zero-result POST.

A second capture contains the direct form POST for November 8, 2026 (DateFilterString = 11/8/2026). The endpoint responded HTTP 200 without a redirect, with both no-results messages and neither result table. The page did not echo the date, and its response body was byte-for-byte identical to the initial GET in the earlier capture. This confirms the empty layout as a response to a known valid submission. An automated fetch can associate that layout with the date through the request and its direct response. A standalone saved page cannot independently identify its date.

## PHP Assigned report timestamps

The owner confirmed Pacific time (America/Los_Angeles) for all three fields.

| Field | Source and meaning | Use in Rad-Data |
|---|---|---|
| StatusTime | Merge PACS Pacific calendar date when the exam status changed. | Preserve date-only precision. Use the separate snapshot capture timestamp for when RadFetch observed the queue. |
| SignedDateTime | Mutable RIS timestamp in Pacific time. The feed sets it at first imaging completion and updates it at first interpretation completion. | Retain each observed value with the exam state and capture time. Apply Pacific daylight-saving rules to offset-free values. Confirm which status identifies interpretation completion before using the timestamp for first-sign credit, shift boundaries, or turnaround. |
| ReportDate | In the supplied Assigned reports, it is the Pacific calendar date displayed by SignedDateTime. | Treat it as the Assigned report's date. A first-final reporting date requires confirmed interpretation evidence. |

All 328 Detail rows across the two saved Assigned pages agreed on the displayed SignedDateTime calendar date and ReportDate. This included 285 UR rows and 43 FI rows. Use the Fluency first-final evidence for completed-read reconciliation.
