"""Offline adapters. XML input is limited to packaged synthetic fixtures."""
import csv
import xml.etree.ElementTree as ET
from pathlib import Path

from .model import FIELDS, observation

FIXTURES = Path(__file__).parent / "fixtures"


def radfetch(path, issuer, key):
    if path.suffix.lower() == ".html":
        return parse_html(path.read_bytes(), issuer, key)
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        required = {"AccessionNumber","ExamCode","ReportDate","ObservationDateTime","Radiologist"}
        if not required <= set(reader.fieldnames or []) or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError("invalid Fluency header")
        events = []
        for r in reader:
            if None in r or None in r.values():
                raise ValueError("incomplete Fluency row")
            for event, field in (("first_final_date","ReportDate"), ("asset_update","ObservationDateTime")):
                if not r[field] and event == "asset_update":
                    continue
                events.append(observation("fluency", event, r["AccessionNumber"], issuer, key, r[field], r["ExamCode"],
                                          reader=(r["Radiologist"] or None) if event == "first_final_date" else None,
                                          wu=float(r["WorkUnits"]) if event == "first_final_date" and r.get("WorkUnits") else None,
                                          wrvu=float(r["WorkRVU"]) if event == "first_final_date" and r.get("WorkRVU") else None))
        return events


def parse_html(data, issuer, key):
    from bs4 import BeautifulSoup
    # Signatures describe saved fixture formats. Deployment-specific headers need validation.
    signatures = {
        "php_completed": {"ReportDate", "Accession", "ExamCode", "ObservationDateTime", "ExamValue"},
        "php_order": {"Accession", "ExamCode", "DateStarted", "DateCompleted", "DateResulted"},
        "php_distribution": {"Accession", "ExamCode", "DistributedAt"},
    }
    matches = []
    for table in BeautifulSoup(data, "html.parser").find_all("table"):
        rows = _rows(table)
        for source, required in signatures.items():
            if rows and required <= set(rows[0]):
                matches.append((source, rows))
    if len(matches) != 1:
        raise ValueError("expected one recognized source table")
    source, (headers, *rows) = matches[0]
    if source == "php_completed" and {"ExamAmt", "Radiologist", "Modality"} <= set(headers):
        raise ValueError("daily completed detail requires an explicit report date")
    if len(set(headers)) != len(headers) or any(len(cells) != len(headers) for cells in rows):
        raise ValueError("malformed source table")
    events = []
    for cells in rows:
        row = dict(zip(headers, cells))
        populated = [(event, row[field]) for event, field in FIELDS[source].items() if row[field]]
        if not populated:
            raise ValueError("source row missing event time")
        for event, raw in populated:
            events.append(observation(source, event, row["Accession"], issuer, key, raw, row["ExamCode"]))
    return events


def radcapture(fixture, issuer, key):
    if fixture not in {"activity", "login", "study_close", "reported", "repeated_open", "malformed"}:
        raise ValueError("only packaged synthetic XML is supported")
    return parse_xml((FIXTURES / (fixture + ".xml")).read_bytes(), issuer, key)


def parse_xml(data, issuer, key):
    if len(data) > 65536 or b"\x00" in data or b"<!" in data or b"<?" in data:
        raise ValueError("unsupported XML")
    root = ET.fromstring(data.decode("utf-8"))
    event = root.findtext("Event")
    if event == "Login":
        return []
    if event not in ("StudyOpen","StudyClose","Reported"):
        raise ValueError("unsupported activity")
    return [observation("amicas", event, root.findtext("Accession") or "", issuer, key,
                        root.findtext("TimeGenerated") or "", actor=root.findtext("UserId"))]


# Saved-table cell extraction reused from main's RadFetch.
def _rows(table) -> list[list[str]]:
    out = []
    for tr in table.find_all("tr"):
        if tr.find_parent("table") is not table:
            continue  # belongs to a nested table
        row = []
        for c in tr.find_all(["td", "th"], recursive=False):
            row.append(" ".join(c.get_text(" ", strip=True).split()))
            try:
                span = int(c.get("colspan", 1) or 1)
            except ValueError:
                span = 1
            if span < 1 or span > 128:
                raise ValueError("unsupported table span")
            row.extend([""] * (span - 1))
        out.append(row)
    return out
