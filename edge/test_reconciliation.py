import csv
import hashlib
import hmac
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import streamlit as st
import make_demo_db

from streamlit.testing.v1 import AppTest

from access import User, own_history
from .delivery import receive, seal, transfer
from .history import ELIGIBLE, FIRST_FINALS, history
from .sources import FIXTURES, radcapture, radfetch


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.receiver = root / "receiver.sqlite"
        self.key = bytes(range(32))
        rows = radfetch(FIXTURES / "reconciliation.csv", "demo", self.key)
        for name in ("activity", "repeated_open", "reported"):
            rows.extend(radcapture(name, "demo", self.key))
        seal(root / "sender.sqlite", "station", rows)
        transfer(root / "sender.sqlite", root / "handoff")
        receive(self.receiver, root / "handoff")
        self.cfg = dict(demo=True, edge_receiver=str(self.receiver), edge_catalog=str(FIXTURES/"procedures.csv"),
                        edge_reference=str(FIXTURES/"wu_reference.csv"))

    def test_expected_keys_and_daily_totals(self):
        with (FIXTURES/"expected_accessions.csv").open() as f:
            expected = set()
            for row in csv.DictReader(f):
                message = json.dumps(["demo", row["accession"]], separators=(",", ":")).encode()
                token = hmac.new(self.key, message, hashlib.sha256).hexdigest()
                expected.add((token, row["day"], row["reader"]))
        with closing(sqlite3.connect(self.receiver)) as db:
            actual = set(db.execute(f"WITH finals AS ({FIRST_FINALS}) {ELIGIBLE}"))
        self.assertEqual(expected, actual)
        report = history(self.receiver, catalog=FIXTURES/"procedures.csv", reference=FIXTURES/"wu_reference.csv")
        self.assertEqual(report["unresolved_accessions_all_dates"], 1)
        with (FIXTURES/"expected_daily.csv").open() as f:
            expected_days = list(csv.DictReader(f))
        self.assertEqual(len(report["daily"]), len(expected_days))
        for actual_day, expected_day in zip(report["daily"], expected_days):
            for key, value in expected_day.items():
                if key in ("recorded_wu", "reference_wu"):
                    value = Decimal(value) if value else None
                elif key in ("provisional_accessions","unmapped_procedures"):
                    value = int(value)
                self.assertEqual(actual_day[key], value, key)
            self.assertIsNone(actual_day["verified_accessions"])
            self.assertEqual(actual_day["conflicting_wu_procedures"], 0)

    def test_personal_view_after_workers_stop(self):
        root = self.receiver.parent
        config = root / "rad_data.json"
        demo_db = root / "rad_data_demo.db"
        with patch.object(make_demo_db, "OUT", root):
            make_demo_db.main()
        self.cfg.update(
            database=str(demo_db), audit_log=str(root / "audit.csv"), auth_mode="dev",
            users={name: {"role": "member", "reader": name}
                   for name in ("demo_rad01", "demo_rad03", "unused")},
        )
        config.write_text(json.dumps(self.cfg))
        app = AppTest.from_file(str(FIXTURES.parents[1] / "app.py"))
        navigation = st.navigation
        # Select the real callable My Data page in Streamlit's test runner.
        with patch.dict(os.environ, {"RAD_DATA_CONFIG": str(config)}), patch.object(
            st, "navigation", side_effect=lambda pages: navigation([pages[1]])
        ):
            app.run()
            for reader, day, count in (("demo_rad01", "2026-11-29", 2), ("demo_rad03", "2026-11-30", 1)):
                app.selectbox(key="dev_user").set_value(reader).run()
                self.assertFalse(app.exception)
                table = app.dataframe[0].value
                self.assertEqual(table["First-final date"].tolist(), [day])
                self.assertEqual(table["Provisional accessions"].tolist(), [count])
                self.assertTrue(any("Latest capture" in item.value for item in app.caption))
                self.assertNotIn("accession_token", table.columns)
            app.selectbox(key="dev_user").set_value("unused").run()
            self.assertFalse(app.dataframe)
            self.assertTrue(any("No eligible first-final" in item.value for item in app.info))

            # A bad optional WU mapping must leave My Data's regular tables usable.
            app.selectbox(key="dev_user").set_value("demo_rad01").run()
            broken = root / "broken_reference.csv"
            broken.write_text("exam,WorkUnits\nSynthetic chest,invalid\n")
            config.write_text(json.dumps({**self.cfg, "edge_reference": str(broken)}))
            app.run()
            self.assertFalse(app.exception)
            self.assertTrue(any("Offline history is unavailable" in item.value for item in app.info))
            self.assertTrue(app.dataframe)

        self.assertIsNone(own_history(User("unknown", "none", "demo_rad01"), self.cfg))
        self.assertIsNone(own_history(User("admin", "admin", None), self.cfg))
        self.assertIsNone(own_history(User("demo_rad01", "member", "demo_rad01"), {**self.cfg, "demo": False}))
