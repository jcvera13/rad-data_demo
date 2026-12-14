"""Replay synthetic completed-detail snapshots and reconcile to Fluency."""
import csv
import tempfile
import unittest
from collections import Counter
from html import escape
from pathlib import Path

from .sources import radfetch

DAY = "2026-11-29"
ISSUER = "synthetic-shift"
KEY = bytes(range(32))


def write_snapshot(path, rows):
    headers = ("Accession", "ExamCode", "ReportDate", "ObservationDateTime", "ExamValue", "Radiologist")
    header = "".join(f"<th>{name}</th>" for name in headers)
    body = []
    for accession, procedure, reader, updated in rows:
        cells = (accession, procedure, DAY, updated, "1", reader)
        body.append("<tr>" + "".join(f"<td>{escape(value)}</td>" for value in cells) + "</tr>")
    path.write_text(f"<table><tr>{header}</tr>{''.join(body)}</table>", encoding="utf-8")


def count_accessions(procedures):
    credited = {(token, day, reader) for (token, _), (day, reader) in procedures.items()}
    return Counter(reader for _, _, reader in credited)


class RadFetchShiftReplay(unittest.TestCase):
    def test_shift_replay_and_fluency_reconciliation(self):
        initial = [
            ("0001", "A01", "reader_a", f"{DAY}T08:10:00-08:00"),
            ("0001", "A02", "reader_a", f"{DAY}T08:10:00-08:00"),
            ("0002", "B01", "reader_a", f"{DAY}T08:20:00-08:00"),
        ]
        updated = [
            (accession, procedure, reader, f"{DAY}T10:40:00-08:00" if accession == "0001" else timestamp)
            for accession, procedure, reader, timestamp in initial
        ]
        later = updated + [("0003", "C01", "reader_b", f"{DAY}T11:30:00-08:00")]
        snapshots = [
            ("initial", initial, 3),
            ("repeat", initial, 3),
            ("addendum", updated, 3),
            ("new completion", later, 4),
            ("partial", later[:1], 4),
        ]
        published = {}
        stages = []
        last_complete = events_before_update = events_after_update = None
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for stage, rows, declared_total in snapshots:
                path = root / f"{stage}.html"
                write_snapshot(path, rows)
                events = radfetch(path, ISSUER, KEY)
                # The fixture supplies independent completeness metadata and candidate readers.
                # The current saved-PHP adapter does not emit either.
                if len(events) == declared_total:
                    published = {
                        (event["accession_token"], event["procedure"]): (event["raw"], row[2])
                        for event, row in zip(events, rows, strict=True)
                    }
                    last_complete = stage
                if stage == "initial":
                    events_before_update = [event["event_id"] for event in events]
                if stage == "addendum":
                    events_after_update = [event["event_id"] for event in events]
                counts = count_accessions(published)
                stages.append((stage, len(events), len(published), dict(counts), last_complete))

            export = root / "fluency.csv"
            with export.open("w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(("AccessionNumber", "ExamCode", "ReportDate", "ObservationDateTime", "Radiologist"))
                writer.writerows([
                    ("0001", "A01", DAY, "", "reader_a"),
                    ("0001", "A02", DAY, "", "reader_a"),
                    ("0002", "B01", DAY, "", "reader_b"),
                    ("0004", "D01", DAY, "", "reader_a"),
                ])
            fluency = {
                (row["accession_token"], row["procedure"]): (row["raw"], row["reader"])
                for row in radfetch(export, ISSUER, KEY) if row["event"] == "first_final_date"
            }

        self.assertEqual(events_before_update, events_after_update)
        self.assertEqual(stages, [
            ("initial", 3, 3, {"reader_a": 2}, "initial"),
            ("repeat", 3, 3, {"reader_a": 2}, "repeat"),
            ("addendum", 3, 3, {"reader_a": 2}, "addendum"),
            ("new completion", 4, 4, {"reader_a": 2, "reader_b": 1}, "new completion"),
            ("partial", 1, 4, {"reader_a": 2, "reader_b": 1}, "new completion"),
        ])
        shared = published.keys() & fluency.keys()
        reader_mismatches = [(code, published[token, code][1], fluency[token, code][1])
                             for token, code in shared if published[token, code][1] != fluency[token, code][1]]
        date_mismatches = [code for token, code in shared if published[token, code][0] != fluency[token, code][0]]
        php_only = [code for _, code in published.keys() - fluency.keys()]
        fluency_only = [code for _, code in fluency.keys() - published.keys()]
        fluency_counts = count_accessions(fluency)
        self.assertEqual(fluency_counts, {"reader_a": 2, "reader_b": 1})
        self.assertEqual(len(shared), 3)
        self.assertEqual(reader_mismatches, [("B01", "reader_a", "reader_b")])
        self.assertEqual(date_mismatches, [])
        self.assertEqual(php_only, ["C01"])
        self.assertEqual(fluency_only, ["D01"])
        print("Replay (stage, parsed rows, retained procedure rows, counts by reader, latest complete):")
        for result in stages:
            print(result)
        print(f"Fluency counts: {dict(fluency_counts)}")
        print(f"Shared procedures: {len(shared)}, reader mismatches: {reader_mismatches}, date mismatches: {date_mismatches}")
        print(f"PHP only: {php_only}, Fluency only: {fluency_only}")
