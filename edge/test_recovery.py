"""Reproduce recovery from coordinated, current-schema SQLite backups."""
import sqlite3
import tempfile
import unittest
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from .delivery import receive, seal, status, transfer
from .history import history
from .model import observation
from .sources import FIXTURES, radfetch


def snapshot(source, destination):
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
        with closing(sqlite3.connect(destination)) as dest:
            src.backup(dest)
            if dest.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("invalid recovery copy")


class RecoveryTests(unittest.TestCase):
    def exercise(self, commit_before_backup):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            edge, receiver = root / "edge", root / "receiver"
            first_spool, pending_spool = root / "first", root / "pending"
            key = bytes(range(32))
            first = seal(edge, "station", radfetch(FIXTURES / "fluency.csv", "demo", key))
            transfer(edge, first_spool)
            receive(receiver, first_spool)
            transfer(edge, first_spool)

            second = seal(edge, "station", [observation(
                "fluency", "first_final_date", "0002", "demo", key, "2026-11-29",
                procedure="A01", reader="demo_reader", wu=2.25)])
            transfer(edge, pending_spool)
            if commit_before_backup:
                with patch("edge.delivery.publish", side_effect=OSError("simulated receipt outage")):
                    with self.assertRaises(OSError):
                        receive(receiver, pending_spool)
            self.assertFalse((pending_spool / (second + ".ack")).exists())
            self.assertEqual(status(edge)["pending"], 1)
            options = dict(catalog=FIXTURES / "procedures.csv", reference=FIXTURES / "wu_reference.csv")
            before = history(receiver, **options)
            self.assertEqual(before["daily"][0]["provisional_accessions"], 2 if commit_before_backup else 1)

            # Workers are stopped for both snapshots. Resume the originals as a control.
            for path in (edge, receiver):
                snapshot(path, path.with_suffix(".backup"))
            receive(receiver, pending_spool)
            transfer(edge, pending_spool)
            expected = history(receiver, **options)

            restored_edge, restored_receiver = root / "restored_edge", root / "restored_receiver"
            snapshot(edge.with_suffix(".backup"), restored_edge)
            snapshot(receiver.with_suffix(".backup"), restored_receiver)
            self.assertEqual(history(restored_receiver, **options), before)
            self.assertEqual(status(restored_edge)["pending"], 1)
            fresh_spool = root / "empty_handoff"
            transfer(restored_edge, fresh_spool)
            receive(restored_receiver, fresh_spool)
            receive(restored_receiver, fresh_spool)
            transfer(restored_edge, fresh_spool)
            self.assertEqual(status(restored_edge)["pending"], 0)
            self.assertEqual(history(restored_receiver, **options), expected)
            day, = expected["daily"]
            self.assertEqual((day["provisional_accessions"], day["recorded_wu"], day["reference_wu"]),
                             (2, Decimal("2.25"), Decimal("3.75")))
            with closing(sqlite3.connect(restored_receiver)) as db:
                receipts = dict(db.execute("SELECT id,manifest FROM receipt"))
                self.assertEqual(db.execute("SELECT count(*) FROM observation").fetchone()[0], 5)
            self.assertEqual(receipts, {first: (first_spool / (first + ".ack")).read_bytes(),
                                        second: (pending_spool / (second + ".ack")).read_bytes()})
            self.assertEqual((fresh_spool / (second + ".ack")).read_bytes(), receipts[second])

    def test_restore_before_receiver_commit(self):
        self.exercise(False)

    def test_restore_after_commit_before_ack(self):
        self.exercise(True)
