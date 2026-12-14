"""Validate a saved PHP daily report before deriving provisional completions."""
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import re

from bs4 import BeautifulSoup

from .model import identifier, observation
from .sources import _rows

DETAIL = {"ReportDate", "ObservationDateTime", "Radiologist", "Accession",
          "ExamCode", "ExamDescription", "Modality", "ExamAmt", "ExamValue"}
SUMMARY = {"ReportDate", "Radiologist", "Total (AMT)"}
DAILY_TITLE = "Fluency Volume - RMG - Daily"
NO_RESULTS = "There were no results that matched your search."
COMPARE = ("ReportDate", "Radiologist", "Modality", "ExamAmount", "ExamValue", "ObservationDateTime")


def report_day(value):
    if "/" in value:
        return datetime.strptime(value, "%m/%d/%Y").date()
    return date.fromisoformat(value)


def amount(value):
    try:
        quantity = Decimal(value)
    except InvalidOperation:
        raise ValueError("invalid AMT") from None
    if not quantity.is_finite() or quantity < 0 or quantity != quantity.to_integral_value():
        raise ValueError("invalid AMT")
    return int(quantity)


def table_rows(tables, required, day):
    matches = [rows for rows in tables if rows and required <= set(rows[0])]
    if len(matches) != 1:
        raise ValueError("expected one table for each daily report section")
    headers, *body = matches[0]
    if not body or len(headers) != len(set(headers)) or any(len(row) != len(headers) for row in body):
        raise ValueError("empty or malformed daily report table")
    records = [dict(zip(headers, row)) for row in body]
    for row in records:
        if report_day(row["ReportDate"]) != day:
            raise ValueError("daily report date mismatch")
        identifier(row["Radiologist"])
    return records


def verify_empty(page, body, day, request_context):
    forms = page.select('form:has(input[name="DateFilterString"])')
    headings = [h.get_text(" ", strip=True) for h in page.find_all("h1")]
    if (headings != [DAILY_TITLE] or len(forms) != 1
            or forms[0].get("method", "").lower() != "post"
            or list(page.stripped_strings).count(NO_RESULTS) != 2
            or any(table.find_parent("form") is not forms[0] for table in page.find_all("table"))):
        raise ValueError("unrecognized empty daily report")
    context = request_context or {}
    submitted_date = context.get("date_filter_string", "")
    if (context.get("method") != "POST" or context.get("status") != 200
            or context.get("redirected") is not False
            or context.get("body_sha256") != sha256(body).hexdigest()
            or not re.fullmatch(r"[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}", submitted_date)
            or report_day(submitted_date) != day):
        raise ValueError("empty report requires the matching direct date POST")


def read_daily(path, day, issuer, key, *, request_context=None):
    body = path.read_bytes()
    page = BeautifulSoup(body, "html.parser")
    tables = [_rows(table) for table in page.find_all("table")]
    if NO_RESULTS in page.stripped_strings:
        verify_empty(page, body, day, request_context)
        return [], dict(report_date=day.isoformat(), response="confirmed_empty", summary_amt=0,
                        detail_amt_before=0, detail_rows_before=0, detail_rows_after_deduplication=0,
                        identical_duplicates_removed=0, eligible_procedure_rows=0,
                        distinct_accessions_before=0, withheld_accessions=0, eligible_accessions=0,
                        provisional_by_reader={}, review=[])
    summary = table_rows(tables, SUMMARY, day)
    detail = table_rows(tables, DETAIL, day)
    modalities = {header.removesuffix(" (AMT)") for header in summary[0]
                  if header.endswith(" (AMT)") and header != "Total (AMT)"}
    if not modalities:
        raise ValueError("missing Summary modality amounts")
    expected, actual, seen_readers = Counter(), Counter(), set()
    for row in summary:
        reader = row["Radiologist"]
        if reader in seen_readers:
            raise ValueError("duplicate Summary reader")
        seen_readers.add(reader)
        amounts = {modality: amount(row[f"{modality} (AMT)"]) for modality in modalities}
        if sum(amounts.values()) != amount(row["Total (AMT)"]):
            raise ValueError("Summary reader total differs from its modality amounts")
        expected.update({(reader, modality): value for modality, value in amounts.items()})
    for row in detail:
        reader, modality = row["Radiologist"], row["Modality"]
        if (reader, modality) not in expected:
            raise ValueError("Detail reader or modality missing from Summary")
        row["ExamAmount"] = amount(row["ExamAmt"])
        if row["ExamAmount"] not in (1, 2):
            raise ValueError("invalid Detail exam amount")
        actual[reader, modality] += row["ExamAmount"]
    if actual != expected:
        raise ValueError("Summary AMT differs from raw Detail ExamAmt")

    groups = defaultdict(list)
    for index, row in enumerate(detail, start=1):
        row["ReportDate"] = day.isoformat()
        event = observation("php_completed", "reported_state", row["Accession"], issuer, key,
                            row["ReportDate"], row["ExamCode"])
        if not event["procedure"]:
            raise ValueError("missing Detail procedure code")
        groups[event["accession_token"], event["procedure"]].append((index, row, event))

    review, unique, blocked, identical = [], [], set(), 0
    for (token, procedure), records in groups.items():
        distinct = {tuple(row[field] for field in COMPARE) for _, row, _ in records}
        identical += len(records) - len(distinct)
        fields = [field for field in COMPARE if len({row[field] for _, row, _ in records}) > 1]
        if fields:
            blocked.add(token)
            review.append(dict(accession_token=token, procedure=procedure, differing_fields=fields,
                               detail_rows=[index for index, _, _ in records]))
        else:
            unique.append(records[0])

    reader_groups = defaultdict(list)
    for record in unique:
        reader_groups[record[2]["accession_token"]].append(record)
    for token, records in reader_groups.items():
        if token not in blocked and len({row["Radiologist"] for _, row, _ in records}) > 1:
            blocked.add(token)
            review.append(dict(accession_token=token, differing_fields=["Radiologist"],
                               detail_rows=[index for index, _, _ in records]))

    eligible = [(row, event) for _, row, event in unique if event["accession_token"] not in blocked]
    counts = Counter(reader for reader, _ in {(row["Radiologist"], event["accession_token"])
                                              for row, event in eligible})
    return [event for _, event in eligible], dict(
        report_date=day.isoformat(), summary_amt=sum(expected.values()), detail_amt_before=sum(actual.values()),
        detail_rows_before=len(detail), detail_rows_after_deduplication=len(detail)-identical,
        identical_duplicates_removed=identical, eligible_procedure_rows=len(eligible),
        distinct_accessions_before=len({token for token, _ in groups}), withheld_accessions=len(blocked),
        eligible_accessions=sum(counts.values()), provisional_by_reader=dict(sorted(counts.items())),
        review=review,
    )
