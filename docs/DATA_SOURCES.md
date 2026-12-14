# Data sources and field index

Status labels: **confirmed** = owner definition or supplied workflow diagram; **observed** = sample evidence only; **candidate** = validate before use. Paths are logical interface locations; configure real directories outside Git.

| Source | Available evidence | Intended role |
|---|---|---|
| AMICAS `output.xml` | Accessible; diagram shows Login, StudyOpen, StudyClose | PACS activity only; skip Login entirely |
| AMICAS `IN/MRS/*.xml` | Diagram shows Reported on Fluency sign | Candidate signature feed; inspect synthetic/de-identified sample and verify modality coverage, first-sign vs amendment and retention |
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
