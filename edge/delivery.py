"""Offline v1 transport. SQLite transactions define sealing and receipt boundaries."""
import hashlib
import json
import os
import sqlite3
import tempfile
import uuid
from contextlib import closing
from pathlib import Path

from .model import encode, identifier, validate

LIMIT = 8 * 1024 * 1024


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS observation(id TEXT PRIMARY KEY, body BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS outbox(id TEXT PRIMARY KEY, manifest BLOB, payload BLOB, delivered INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS receipt(sender TEXT, id TEXT, manifest BLOB, PRIMARY KEY(sender,id));
    """)


def seal(path, sender, events):
    identifier(sender)
    with closing(sqlite3.connect(path)) as db, db:
        initialize(db)
        lines = []
        for row in events:
            validate(row)
            body = encode(row)
            if db.execute("INSERT OR IGNORE INTO observation VALUES (?,?)", (row["event_id"], body)).rowcount:
                lines.append(body)
        if not lines:
            return None
        payload = b"\n".join(lines) + b"\n"
        if len(payload) > LIMIT:
            raise ValueError("batch exceeds offline size limit")
        batch = uuid.uuid4().hex
        manifest = dict(version=1, sender=sender, batch=batch, rows=len(lines), sha256=hashlib.sha256(payload).hexdigest())
        db.execute("INSERT INTO outbox(id,manifest,payload) VALUES (?,?,?)", (batch, encode(manifest), payload))
        return batch


def publish(path, data):
    """Atomic replacement on the same filesystem. Writer owns its handoff directory."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def transfer(path, folder):
    folder.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        initialize(db)
        for batch, manifest, payload in db.execute("SELECT id,manifest,payload FROM outbox WHERE delivered=0"):
            ack = folder / (batch + ".ack")
            if ack.exists():
                if ack.read_bytes() != manifest:
                    raise ValueError("receipt mismatch")
                db.execute("UPDATE outbox SET delivered=1 WHERE id=?", (batch,))
            else:
                publish(folder / (batch + ".jsonl"), payload)
                publish(folder / (batch + ".manifest"), manifest)


def receive(path, folder):
    with closing(sqlite3.connect(path)) as db:
        initialize(db)
        for item in sorted(folder.glob("*.manifest")):
            if item.stat().st_size > 2048:
                raise ValueError("oversized manifest")
            m = json.loads(item.read_bytes())
            if set(m) != {"version","sender","batch","rows","sha256"} or m["version"] != 1 or m["batch"] != item.stem:
                raise ValueError("invalid manifest")
            identifier(m["sender"])
            if uuid.UUID(hex=item.stem).hex != item.stem:
                raise ValueError("invalid batch id")
            with item.with_suffix(".jsonl").open("rb") as f:
                data = f.read(LIMIT + 1)
            lines = data.splitlines()
            if (len(data)>LIMIT or not data.endswith(b"\n") or not lines or len(lines)!=m["rows"]
                    or hashlib.sha256(data).hexdigest()!=m["sha256"]):
                raise ValueError("invalid batch content")
            manifest = encode(m)
            with db:
                db.execute("BEGIN IMMEDIATE")
                prior = db.execute("SELECT manifest FROM receipt WHERE sender=? AND id=?", (m["sender"],item.stem)).fetchone()
                if prior and prior[0] != manifest:
                    raise ValueError("conflicting batch identity")
                for line in lines:
                    row = json.loads(line)
                    validate(row)
                    db.execute("INSERT OR IGNORE INTO observation VALUES (?,?)", (row["event_id"],encode(row)))
                db.execute("INSERT OR IGNORE INTO receipt VALUES (?,?,?)", (m["sender"],item.stem,manifest))
            publish(item.with_suffix(".ack"), manifest)


def status(path):
    with closing(sqlite3.connect(path)) as db:
        initialize(db)
        coverage = db.execute("""SELECT json_extract(body,'$.source'),count(*),
            min(json_extract(body,'$.time[2]')),max(json_extract(body,'$.time[2]')),
            max(json_extract(body,'$.captured_at')) FROM observation GROUP BY 1""").fetchall()
        evidence = db.execute("""SELECT count(DISTINCT json_extract(body,'$.procedure')),
            count(DISTINCT json_extract(body,'$.raw')),count(DISTINCT json_extract(body,'$.reader')),
            count(*)-count(json_extract(body,'$.reader')) FROM observation
            WHERE json_extract(body,'$.event')='first_final_date' GROUP BY json_extract(body,'$.accession_token')""").fetchall()
        return dict(coverage=coverage, pending=db.execute("SELECT count(*) FROM outbox WHERE delivered=0").fetchone()[0],
                    provisional_accessions=sum(days==1 and readers==1 and missing==0 for _,days,readers,missing in evidence),
                    unresolved_accessions=sum(days!=1 or readers!=1 or missing>0 for _,days,readers,missing in evidence),
                    procedure_keys=sum(procedures for procedures,*_ in evidence))
