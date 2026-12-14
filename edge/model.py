"""Version 1 observation contract. Only named fields cross the edge boundary."""
import hashlib
import hmac
import json
import math
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")
FIELDS = {
    "fluency": {"first_final_date": "ReportDate", "asset_update": "ObservationDateTime"},
    "php_completed": {"reported_state": "ReportDate"},
    "php_order": {"acquisition_started": "DateStarted", "acquisition_completed": "DateCompleted",
                  "latest_result": "DateResulted"},
    "php_distribution": {"delivery": "DistributedAt"},
    "amicas": dict.fromkeys(("StudyOpen", "StudyClose", "Reported"), "TimeGenerated"),
}


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def stamp(raw, source, field):
    if field == "ReportDate":
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
            raise ValueError("expected ISO calendar date")
        return ["day", None, date.fromisoformat(raw).isoformat(), "source_date"]
    if not re.fullmatch(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|[+-]\d\d:\d\d)?", raw):
        raise ValueError("invalid timestamp")
    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    precision = "fraction" if "." in raw else "second" if len(raw) > 16 and raw[16] == ":" else "minute"
    rule = "explicit_offset"
    if dt.tzinfo is None:
        policies = {("royal_raw", "timestamp"): timezone.utc,
                    ("royal_fixed_report", "timestamp"): timezone(timedelta(hours=-7)),
                    ("royal_interface", "timestamp"): PACIFIC}
        zone = policies.get((source, field))
        if zone is None:
            return [precision, None, None, "zone_unverified"]
        candidates = {instant for fold in (0, 1)
                      if (instant := dt.replace(tzinfo=zone, fold=fold).astimezone(timezone.utc))
                      .astimezone(zone).replace(tzinfo=None) == dt}
        if len(candidates) != 1:
            return [precision, None, None, "ambiguous" if candidates else "nonexistent"]
        dt = candidates.pop()
        rule = source
    return [precision, dt.astimezone(timezone.utc).isoformat(), dt.astimezone(PACIFIC).date().isoformat(), rule]


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.@-]{1,100}", value):
        raise ValueError("invalid controlled identifier")
    return value


def observation(source, event, accession, issuer, secret, raw, procedure=None, actor=None, reader=None, wu=None, wrvu=None):
    if not accession.strip() or len(secret) < 32:
        raise ValueError("missing accession or insufficient key")
    token = hmac.new(secret, encode([identifier(issuer), accession.strip()]), hashlib.sha256).hexdigest()
    field = FIELDS[source][event]
    row = dict(version=1, source=source, event=event, accession_token=token, procedure=procedure,
               actor=actor, reader=reader, wu=wu, wrvu=wrvu, field=field, raw=raw, time=stamp(raw, source, field))
    row["event_id"] = hashlib.sha256(encode(row)).hexdigest()
    row["captured_at"] = datetime.now(timezone.utc).isoformat()
    validate(row)
    return row


def validate(row):
    keys = {"version","source","event","accession_token","procedure","actor","reader","wu","wrvu","field","raw","time","event_id","captured_at"}
    if set(row) != keys or row["version"] != 1 or FIELDS.get(row["source"], {}).get(row["event"]) != row["field"]:
        raise ValueError("unknown observation schema")
    if row["event"] not in FIELDS[row["source"]] or not re.fullmatch("[0-9a-f]{64}", row["accession_token"]):
        raise ValueError("invalid event")
    for key in ("actor", "reader"):
        if row[key] is not None:
            identifier(row[key])
    procedure = row["procedure"]
    if procedure is not None and not (
        isinstance(procedure, str) and re.fullmatch(r"[A-Za-z0-9_.@-]+(?: [A-Za-z0-9_.@-]+)*", procedure)
        and len(procedure) <= 100
    ):
        raise ValueError("invalid procedure code")
    for metric in ("wu", "wrvu"):
        value = row[metric]
        if value is not None and (row["event"] != "first_final_date" or type(value) not in (int, float) or not math.isfinite(value)):
            raise ValueError("invalid reported metric")
    if row["actor"] and row["source"] != "amicas" or row["reader"] and row["event"] != "first_final_date":
        raise ValueError("invalid attribution")
    if row["time"] != stamp(row["raw"], row["source"], row["field"]) or datetime.fromisoformat(row["captured_at"]).utcoffset() is None:
        raise ValueError("invalid time metadata")
    identity = {k:v for k,v in row.items() if k not in ("captured_at","event_id")}
    if hashlib.sha256(encode(identity)).hexdigest() != row["event_id"]:
        raise ValueError("invalid event digest")
