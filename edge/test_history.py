import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from xml.etree.ElementTree import ParseError

from .delivery import receive, seal, transfer
from .history import history
from .model import observation
from .sources import FIXTURES, parse_html, radcapture, radfetch

KEY = bytes(range(32))


class HistoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root / "receiver.sqlite"

    def deliver(self, events):
        local = self.root / "edge.sqlite"
        folder = self.root / "handoff"
        seal(local, "fixture", events)
        transfer(local, folder)
        receive(self.db, folder)

    def test_sources_and_history(self):
        events = []
        for name in ("activity", "study_close", "reported", "login", "repeated_open"):
            events.extend(radcapture(name, "demo", KEY))
        self.assertEqual([r["event"] for r in events], ["StudyOpen", "StudyClose", "Reported", "StudyOpen"])
        self.assertEqual(events[0]["event_id"], events[-1]["event_id"])
        with self.assertRaises(ParseError):
            radcapture("malformed", "demo", KEY)
        for name in ("order.html", "distribution.html", "completed.html", "fluency.csv"):
            events.extend(radfetch(FIXTURES/name, "demo", KEY))
        self.deliver(events)
        self.deliver(events)
        report = history(self.db, catalog=FIXTURES/"procedures.csv", reference=FIXTURES/"wu_reference.csv")
        self.assertEqual(len(report["daily"]), 1)
        day = report["daily"][0]
        self.assertEqual((day["day"],day["reader"],day["provisional_accessions"]), ("2026-11-29","demo_reader",1))
        self.assertIsNone(day["verified_accessions"])
        self.assertIsNone(day["recorded_wu"])
        self.assertEqual(day["reference_wu"], Decimal("3.75"))
        self.assertEqual(day["unmapped_procedures"],0)
        self.assertEqual(set(report["last_capture_utc"]),{"amicas","php_order","php_distribution","php_completed","fluency"})
        self.assertEqual(history(self.db, start=date(2026,12,3))["daily"],[])
        self.assertEqual(history(self.db)["daily"][0]["unmapped_procedures"],2)

    def test_conflicts_across_dates_and_unknown_reader(self):
        def first(accession,day,reader,wu=None,issuer="one"):
            return observation("fluency","first_final_date",accession,issuer,KEY,day,"A01",reader=reader,wu=wu)
        d = "2026-11-29"
        self.deliver([first("01",d,"r"),first("01","2026-12-01","r"),first("02",d,None),
                      first("03",d,"r",0),first("03",d,"r",3),first("03",d,"r",0,issuer="two")])
        report = history(self.db,end=date(2026,11,29))
        self.assertEqual(report["unresolved_accessions_all_dates"],2)
        day = report["daily"][0]
        self.assertEqual(day["provisional_accessions"],2)
        self.assertEqual(day["conflicting_wu_procedures"],1)
        self.assertEqual(day["recorded_wu"],0)

    def test_saved_table_boundaries(self):
        order = (FIXTURES/"order.html").read_bytes()
        rows = parse_html(order, "demo", KEY)
        self.assertEqual([r["event"] for r in rows],["acquisition_started","acquisition_completed","latest_result"])
        self.assertTrue(all(r["time"][3]=="zone_unverified" and r["reader"] is None for r in rows))
        for bad in (order+order,order.replace(b"<td>A01</td>",b""),order.replace(b"DateStarted",b"Unknown")):
            with self.assertRaises(ValueError):
                parse_html(bad,"demo",KEY)

    def test_ambiguous_reference_rejected(self):
        self.deliver(radfetch(FIXTURES/"fluency.csv","demo",KEY))
        ref = self.root/"ref.csv"
        ref.write_text("exam,WorkUnits\nSynthetic chest,3\nsynthetic chest,4\n")
        with self.assertRaisesRegex(ValueError,"duplicate"):
            history(self.db,catalog=FIXTURES/"procedures.csv",reference=ref)
