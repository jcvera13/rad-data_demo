import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .delivery import receive, seal, status, transfer
from .model import stamp
from .sources import FIXTURES, parse_xml, radcapture, radfetch

KEY = bytes(range(32))


class OfflineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.local, self.server, self.folder = root/"edge", root/"receiver", root/"handoff"
        self.events = radfetch(FIXTURES/"fluency.csv","demo",KEY)

    def send(self):
        batch = seal(self.local,"station",self.events)
        transfer(self.local,self.folder)
        return self.folder/(batch+".manifest")

    def test_restart_lost_ack_and_replay(self):
        manifest = self.send()
        with patch("edge.delivery.publish",side_effect=OSError):
            with self.assertRaises(OSError):
                receive(self.server,self.folder)
        self.assertEqual(status(self.local)["pending"],1)
        self.assertEqual(status(self.server)["procedure_keys"],2)
        receive(self.server,self.folder)
        transfer(self.local,self.folder)
        self.assertEqual(manifest.with_suffix(".ack").read_bytes(),manifest.read_bytes())
        self.assertEqual(status(self.local)["pending"],0)
        self.assertIsNone(seal(self.local,"station",radfetch(FIXTURES/"fluency.csv","demo",KEY)))
        seal(self.local.parent/"rebuilt","station",self.events)
        transfer(self.local.parent/"rebuilt",self.folder)
        receive(self.server,self.folder)
        self.assertEqual(status(self.server)["coverage"][0][1],4)
        self.assertEqual(status(self.server)["provisional_accessions"],1)

    def test_activity_privacy_and_login(self):
        activity = radcapture("activity","demo",KEY)
        self.assertEqual(activity[0]["accession_token"],self.events[0]["accession_token"])
        self.assertNotEqual(radcapture("activity","other",KEY)[0]["accession_token"],activity[0]["accession_token"])
        self.assertIsNone(activity[0]["reader"])
        self.assertEqual(radcapture("login","demo",KEY),[])
        with self.assertRaises(ValueError):
            radcapture("/live/path","demo",KEY)
        with self.assertRaises(ValueError):
            parse_xml(b'<!DOCTYPE event><Event/>',"demo",KEY)
        with self.assertRaises(Exception):
            parse_xml(b"<Event>","demo",KEY)
        seal(self.local,"station",activity+radfetch(FIXTURES/"completed.html","demo",KEY))
        self.assertEqual(status(self.local)["provisional_accessions"],0)

    def test_conflicts_are_uncredited(self):
        from .model import observation
        other = observation("fluency","first_final_date","0001","demo",KEY,"2026-12-04","A01",reader="other")
        seal(self.local,"station",self.events+[other])
        self.assertEqual(status(self.local)["unresolved_accessions"],1)
        self.assertEqual(status(self.local)["provisional_accessions"],0)

    def test_atomic_rejection(self):
        with self.assertRaises(ValueError):
            seal(self.local,"station",self.events+[dict(self.events[0], MRN="synthetic")])
        self.assertEqual(status(self.local)["coverage"],[])
        manifest = self.send()
        manifest.with_suffix(".jsonl").write_bytes(b"incomplete")
        with self.assertRaises(ValueError):
            receive(self.server,self.folder)
        self.assertEqual(status(self.server)["coverage"],[])
        self.assertFalse(manifest.with_suffix(".ack").exists())

    def test_batch_identity_conflict(self):
        manifest = self.send()
        receive(self.server,self.folder)
        import hashlib
        payload = manifest.with_suffix(".jsonl")
        line = payload.read_bytes().splitlines()[0]+b"\n"
        payload.write_bytes(line)
        m = json.loads(manifest.read_bytes())
        m.update(rows=1,sha256=hashlib.sha256(line).hexdigest())
        manifest.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError,"conflicting batch"):
            receive(self.server,self.folder)

    def test_timestamps(self):
        self.assertEqual(stamp("2026-11-29","fluency","ReportDate")[1],None)
        self.assertEqual(stamp("2026-11-30T00:01:00Z","fluency","ObservationDateTime")[2],"2026-11-29")
        self.assertEqual(stamp("2026-11-29T17:01","royal_fixed_report","timestamp")[1],"2026-11-30T00:01:00+00:00")
        for raw,quality in [("2026-11-01T01:30","ambiguous"),("2026-03-08T02:30","nonexistent")]:
            self.assertEqual(stamp(raw,"royal_interface","timestamp")[3],quality)
        self.assertNotEqual(stamp("2026-11-01T01:30-07:00","amicas","TimeGenerated")[1],
                            stamp("2026-11-01T01:30-08:00","amicas","TimeGenerated")[1])
