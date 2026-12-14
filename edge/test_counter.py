import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from hashlib import sha256
from pathlib import Path

from streamlit.testing.v1 import AppTest
from access import User
from .counter import personal
from .sources import FIXTURES


class DailyCounterTests(unittest.TestCase):
    def test_replay_isolation_failure_and_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            counter = root / "counts.sqlite"
            page = root / "report.html"
            day = "2026-12-03"
            user = User("member", "member", "demo_rad01")

            def fetch(hour, *extra):
                return subprocess.run(
                    [sys.executable, "-m", "edge", "--db", str(root/"edge.sqlite"), "radfetch",
                     str(page), "--issuer", "demo", "--sender", "station", "--report-date", day,
                     "--counter-db", str(counter), "--observed-at", f"{day}T{hour}:00:00-08:00", *extra],
                    env={**os.environ, "RAD_EDGE_KEY_HEX": bytes(range(32)).hex()},
                    capture_output=True, text=True)

            self.assertIsNone(personal(counter, day, user, True))
            page.write_bytes((FIXTURES/"daily_counter.html").read_bytes())
            self.assertEqual(fetch("10").returncode, 0)
            self.assertEqual(fetch("10").returncode, 0)
            self.assertEqual(personal(counter, day, user, True)[2], 1)
            self.assertEqual(personal(counter, day, User("other","member","demo_rad03"), True)[2], 0)
            self.assertIsNone(personal(counter, day, User("unknown","none","demo_rad01"), True))
            self.assertIsNone(personal(counter, day, user, False))

            page.write_text("<html>partial</html>")
            self.assertNotEqual(fetch("11").returncode, 0)
            attempted, valid, count = personal(counter, day, user, True)
            self.assertGreater(attempted, valid)
            self.assertEqual(count, 1)

            app = AppTest.from_string("""
import streamlit as st
from access import User
from edge.personal import show_counter
show_counter(User("user", "member", "demo_rad01"), st.session_state["cfg"])
""")
            app.session_state["cfg"] = {"daily_counter":str(counter), "demo":True}
            app.run()
            app.date_input[0].set_value(date.fromisoformat(day)).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[0].value, "1")
            self.assertIn("previous complete snapshot", app.warning[0].value)

            message = "There were no results that matched your search."
            page.write_text(f'<h1>Fluency Volume - RMG - Daily</h1><form method="post">'
                            f'<input name="DateFilterString"></form>{message}<br>{message}')
            context = root/"context.json"
            context.write_text(json.dumps(dict(method="POST", status=200, redirected=False,
                                               date_filter_string="12/3/2026",
                                               body_sha256=sha256(page.read_bytes()).hexdigest())))
            self.assertEqual(fetch("12", "--request-context", str(context)).returncode, 0)
            page.write_bytes((FIXTURES/"daily_counter.html").read_bytes())
            self.assertEqual(fetch("10").returncode, 0)
            self.assertEqual(personal(counter, day, user, True)[2], 0)
            app.run()
            self.assertEqual(app.metric[0].value, "0")
            self.assertFalse(app.warning)
            self.assertIsNone(personal(counter, "2026-12-04", user, True))
