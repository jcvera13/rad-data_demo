"""Per-day validated PHP snapshot totals for a private offline demo."""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from .model import identifier


def instant(value):
    dt = datetime.fromisoformat(value)
    if dt.utcoffset() is None:
        raise ValueError("capture time requires an explicit offset")
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")


def record(path, issuer, sender, day, observed, counts):
    """None records a rejected attempt. An empty dict publishes a validated zero."""
    identifier(issuer)
    identifier(sender)
    observed = instant(observed)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS source(id INTEGER PRIMARY KEY CHECK(id=1), issuer TEXT, sender TEXT);
            CREATE TABLE IF NOT EXISTS daily(day TEXT PRIMARY KEY, attempted TEXT, validated TEXT);
            CREATE TABLE IF NOT EXISTS personal(day TEXT, reader TEXT COLLATE NOCASE, exams INTEGER,
                                               PRIMARY KEY(day,reader));
        """)
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT OR IGNORE INTO source VALUES(1,?,?)", (issuer,sender))
        if db.execute("SELECT issuer,sender FROM source").fetchone() != (issuer,sender):
            raise ValueError("counter belongs to a different source")
        db.execute("INSERT OR IGNORE INTO daily(day) VALUES(?)", (day,))
        attempted, validated = db.execute("SELECT attempted,validated FROM daily WHERE day=?", (day,)).fetchone()
        if attempted is None or observed > attempted:
            db.execute("UPDATE daily SET attempted=? WHERE day=?", (observed,day))
        if counts is None or (validated is not None and observed <= validated):
            return
        db.execute("DELETE FROM personal WHERE day=?", (day,))
        normalized = {}
        for reader, exams in counts.items():
            reader = identifier(reader).lower()
            if reader in normalized:
                raise ValueError("ambiguous reader identity")
            normalized[reader] = exams
        db.executemany("INSERT INTO personal VALUES(?,?,?)",
                       [(day, reader, exams) for reader, exams in normalized.items()])
        db.execute("UPDATE daily SET validated=? WHERE day=?", (observed,day))


def personal(path, day, user, demo):
    if demo is not True or user.role not in ("member","admin") or not user.reader:
        return None
    if not path.exists():
        return None
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        row = db.execute("""
            SELECT attempted, validated, CASE WHEN validated IS NOT NULL THEN coalesce(exams,0) END
            FROM daily LEFT JOIN personal ON personal.day=daily.day AND reader=?
            WHERE daily.day=?
        """, (user.reader, day)).fetchone()
    return row
