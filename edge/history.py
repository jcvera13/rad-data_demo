"""Read-only operator report for the synthetic receiver."""
import csv
import hashlib
import io
import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from decimal import Decimal, InvalidOperation
from itertools import groupby

import pandas as pd

from examcalc import Reference, norm


def load_mapping(catalog, reference):
    """Keep controlled descriptions local. Only an explicit WorkUnits column supplies WU."""
    catalog_bytes, ref_bytes = catalog.read_bytes(), reference.read_bytes()
    descriptions = {}
    catalog_rows = csv.DictReader(io.StringIO(catalog_bytes.decode("utf-8-sig")))
    if not {"ExamCode", "ExamDescription"} <= set(catalog_rows.fieldnames or ()):
        raise ValueError("missing procedure catalog columns")
    for row in catalog_rows:
        code = row["ExamCode"]
        if code in descriptions or not code or not norm(row["ExamDescription"]):
            raise ValueError("invalid or duplicate procedure mapping")
        descriptions[code] = row["ExamDescription"]
    frame = pd.read_csv(io.BytesIO(ref_bytes), dtype=str, keep_default_na=False)
    if not {"exam", "WorkUnits"} <= set(frame.columns):
        raise ValueError("missing WU reference columns")
    matcher = Reference(frame)
    if not matcher.duplicates().empty or frame["exam"].map(norm).eq("").any():
        raise ValueError("duplicate or blank reference description")
    values = {}
    for name, raw in zip(frame["exam"], frame["WorkUnits"]):
        try:
            value = Decimal(raw) if raw.strip() else None
        except InvalidOperation:
            raise ValueError("invalid reference WU") from None
        if value is not None and not value.is_finite():
            raise ValueError("invalid reference WU")
        values[name] = value
    mapped = {}
    if descriptions:
        matches = matcher.match(descriptions.values())
        mapped = dict(zip(descriptions, (values.get(name) for name in matches["matched_to"])))
    return mapped, {k: hashlib.sha256(v).hexdigest() for k,v in
                    (("catalog_sha256", catalog_bytes), ("reference_sha256", ref_bytes))}


# Group before applying reader scope so a disputed accession cannot leak into either account.
FIRST_FINALS = """
    SELECT json_extract(body,'$.accession_token') AS token,
           json_extract(body,'$.reader') AS signer,
           json_extract(body,'$.raw') AS day,
           nullif(json_extract(body,'$.procedure'), '') AS procedure, body
    FROM observation WHERE json_extract(body,'$.source')='fluency'
    AND json_extract(body,'$.event')='first_final_date'
"""
ELIGIBLE = """
    SELECT token, min(day) AS day, min(signer) AS reader FROM finals GROUP BY token
    HAVING count(DISTINCT day)=1 AND count(DISTINCT signer)=1
       AND count(signer)=count(*) AND count(procedure)=count(*)
"""


def history(path, *, catalog=None, reference=None, start=None, end=None, reader_scope=None):
    if (catalog is None) != (reference is None) or (start and end and start > end):
        raise ValueError("invalid history options")
    mapping, version = load_mapping(catalog, reference) if catalog is not None else ({}, None)
    groups = {}
    unresolved = 0
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        query = f"WITH finals AS ({FIRST_FINALS}), eligible AS ({ELIGIBLE}) "
        freshness = {}
        if reader_scope is None:
            freshness = dict(db.execute("""SELECT json_extract(body,'$.source'), max(json_extract(body,'$.captured_at'))
                                          FROM observation GROUP BY 1"""))
            unresolved = db.execute(query + "SELECT count(DISTINCT token)-(SELECT count(*) FROM eligible) FROM finals").fetchone()[0]
        records = db.execute(query + """
            SELECT eligible.token, finals.body FROM eligible JOIN finals USING(token)
            WHERE (? IS NULL OR eligible.reader=? COLLATE NOCASE) ORDER BY eligible.token
        """, (reader_scope, reader_scope))
        for _, rows in groupby(records, key=lambda r: r[0]):
            evidence = [json.loads(body) for _, body in rows]
            day, reader = evidence[0]["raw"], evidence[0]["reader"]
            if reader_scope is not None:
                freshness["fluency"] = max(freshness.get("fluency", ""), *(r["captured_at"] for r in evidence))
            if (start and day < start.isoformat()) or (end and day > end.isoformat()):
                continue
            totals = groups.setdefault((day, reader), dict(provisional_accessions=0, verified_accessions=None,
                recorded_wu=None, reference_wu=None, unmapped_procedures=0, conflicting_wu_procedures=0))
            totals["provisional_accessions"] += 1
            procedures = defaultdict(set)
            for r in evidence:
                procedures[r["procedure"]].add(r["wu"])
            for code, observed in procedures.items():
                if len(observed) > 1:
                    totals["conflicting_wu_procedures"] += 1
                    continue
                value = observed.pop()
                metric = "recorded_wu" if value is not None else "reference_wu"
                value = Decimal(str(value)) if value is not None else mapping.get(code)
                if value is None:
                    totals["unmapped_procedures"] += 1
                else:
                    totals[metric] = (totals[metric] or Decimal(0)) + value
    return dict(daily=[dict(day=day, reader=reader, **totals) for (day,reader),totals in sorted(groups.items())],
                unresolved_accessions_all_dates=unresolved, last_capture_utc=freshness, mapping=version)
