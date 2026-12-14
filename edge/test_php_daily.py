import json
import os
import subprocess
import sys
import tempfile
import unittest
from hashlib import sha256
from datetime import date
from pathlib import Path

from .delivery import status
from .php_daily import read_daily

DAY = date(2026, 12, 3)
KEY = bytes(range(32))


def html_table(headers, rows):
    return ("<table><tr>" + "".join(f"<th>{v}</th>" for v in headers)
            + "</tr>" + "".join("<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in rows)
            + "</table>")


def daily_page(*, missing_detail=False):
    summary = html_table(("ReportDate", "Radiologist", "CT (AMT)", "Total (AMT)"),
                         [("12/3/2026", "reader_a", 7, 7), ("12/3/2026", "reader_b", 1, 1)])
    headers = ("ReportDate", "Radiologist", "Accession", "ExamCode", "ExamDescription",
               "Modality", "ExamAmt", "ExamValue", "ObservationDateTime", "MRN")
    rows = [
        ("reader_a", "private-key-01", "71275 CAP", 2, ""),
        ("reader_a", "private-key-01", "71275 CAP", 2, ""),
        ("reader_a", "private-key-01", "X02", 1, "4"),
        ("reader_a", "private-key-02", "X03", 1, "3"),
        ("reader_b", "private-key-02", "X03", 1, "8"),
        ("reader_a", "private-key-02", "X04", 1, "3"),
    ]
    if missing_detail:
        rows.pop(1)
    detail = html_table(headers, [
        ("12/3/2026", reader, accession, code, "Synthetic description", "CT", amt, value,
         "2026-12-03 16:00:00.00 -08:00", "private-mrn")
        for reader, accession, code, amt, value in rows
    ])
    return summary + detail


class DailyPHPTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "source.html"
        self.db = self.path.with_name("edge.sqlite")

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "edge", "--db", str(self.db), "radfetch",
                               str(self.path), "--issuer", "demo", "--sender", "station", *args],
                              env={**os.environ, "RAD_EDGE_KEY_HEX": KEY.hex()}, capture_output=True, text=True)

    def test_cli_reconciles_raw_amounts_before_deduplication_and_holds_conflicts(self):
        self.path.write_text(daily_page())
        first = self.cli("--report-date", str(DAY))
        self.assertEqual(first.returncode, 0, first.stderr)
        result = json.loads(first.stdout)
        print("Synthetic RadFetch replay:", {
            key: value for key, value in result.items() if key not in ("review", "batch")
        })
        self.assertEqual((result["summary_amt"], result["detail_amt_before"]), (8, 8))
        self.assertEqual((result["detail_rows_before"], result["detail_rows_after_deduplication"],
                          result["identical_duplicates_removed"]), (6, 5, 1))
        self.assertEqual((result["distinct_accessions_before"], result["withheld_accessions"],
                          result["eligible_procedure_rows"], result["eligible_accessions"]), (2, 1, 2, 1))
        self.assertEqual(result["provisional_by_reader"], {"reader_a": 1})
        review, = result["review"]
        self.assertEqual(review["differing_fields"], ["Radiologist", "ExamValue"])
        self.assertEqual(review["detail_rows"], [4, 5])
        self.assertNotIn("private-", first.stdout)
        self.assertEqual(status(self.db)["coverage"][0][1], 2)
        second = self.cli("--report-date", str(DAY))
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIsNone(json.loads(second.stdout)["batch"])
        self.path.write_text(daily_page(missing_detail=True))
        self.assertNotEqual(self.cli("--report-date", str(DAY)).returncode, 0)
        self.assertEqual(status(self.db)["coverage"][0][1], 2)

    def test_identical_empty_html_requires_matching_successful_post(self):
        message = "There were no results that matched your search."
        body = (
            "<h1>Fluency Volume - RMG - Daily</h1>"
            '<form method="post"><table><tr><td><input name="DateFilterString">'
            "</td></tr></table></form>"
            f"{message}<br><br>{message}<br>"
        ).encode()
        self.path.write_bytes(body)
        context_path = self.path.with_name("context.json")
        post = dict(method="POST", date_filter_string="11/8/2026", status=200,
                    redirected=False, body_sha256=sha256(body).hexdigest())
        args = ("--report-date", "2026-11-08")
        for change in ({}, {"method": "GET", "date_filter_string": ""}, {"status": 500},
                       {"redirected": True}, {"date_filter_string": "11/9/2026"},
                       {"date_filter_string": "1797206399999"}, {"body_sha256": "wrong"}):
            context_path.write_text(json.dumps({**post, **change}))
            result = self.cli(*args, "--request-context", str(context_path))
            if change:
                self.assertNotEqual(result.returncode, 0, str(change))
                self.assertEqual(result.stdout, "")
            else:
                self.assertEqual(result.returncode, 0, result.stderr)
                parsed = json.loads(result.stdout)
                self.assertEqual(parsed["response"], "confirmed_empty")
                self.assertEqual(parsed["report_date"], "2026-11-08")
                self.assertEqual(parsed["eligible_accessions"], 0)
                self.assertIsNone(parsed["batch"])
        self.assertNotEqual(self.cli(*args).returncode, 0)
        self.assertFalse(self.db.exists())

    def test_partial_and_wrong_date_are_rejected(self):
        self.path.write_text(daily_page(missing_detail=True))
        with self.assertRaisesRegex(ValueError, "differs from raw"):
            read_daily(self.path, DAY, "demo", KEY)
        self.path.write_text(daily_page())
        with self.assertRaisesRegex(ValueError, "date mismatch"):
            read_daily(self.path, date(2026, 12, 4), "demo", KEY)
        self.assertNotEqual(self.cli().returncode, 0)
        # The same grand total by itself cannot prove completeness by reader.
        shifted = daily_page().replace("<td>7</td><td>7</td>", "<td>6</td><td>6</td>")
        shifted = shifted.replace("<td>1</td><td>1</td>", "<td>2</td><td>2</td>")
        self.path.write_text(shifted)
        with self.assertRaisesRegex(ValueError, "differs from raw"):
            read_daily(self.path, DAY, "demo", KEY)
        self.assertFalse(self.db.exists())
