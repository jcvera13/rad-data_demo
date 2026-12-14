"""Run one offline edge operation."""
from datetime import date
import argparse
import json
import os
from pathlib import Path

from .delivery import receive, seal, status, transfer
from .sources import radcapture, radfetch


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, help="SQLite path; defaults to a separate per-user database for each role")
    subs = parser.add_subparsers(dest="command", required=True)
    for name in ("radfetch","radcapture"):
        p = subs.add_parser(name)
        p.add_argument("input", type=Path if name=="radfetch" else str)
        p.add_argument("--issuer", required=True)
        p.add_argument("--sender", required=True)
        if name == "radfetch":
            p.add_argument("--report-date", type=date.fromisoformat,
                           help="Validate Summary and Detail for a saved daily PHP report")
            p.add_argument("--counter-db", type=Path, help="Publish validated personal totals here")
            p.add_argument("--observed-at", help="Snapshot capture time with UTC offset")
            p.add_argument("--request-context", type=Path,
                           help="Sanitized JSON request and response metadata for an empty daily report")
    for name in ("transfer","receive"):
        subs.add_parser(name).add_argument("handoff", type=Path)
    subs.add_parser("status")
    report = subs.add_parser("history")
    report.add_argument("--start", type=date.fromisoformat)
    report.add_argument("--end", type=date.fromisoformat)
    report.add_argument("--catalog", type=Path)
    report.add_argument("--reference", type=Path)
    args = parser.parse_args()
    if args.command == "radfetch" and args.request_context and not args.report_date:
        parser.error("--request-context requires --report-date")
    if args.command == "radfetch" and (args.counter_db or args.observed_at):
        if not (args.counter_db and args.observed_at and args.report_date):
            parser.error("counter publishing requires --counter-db, --observed-at and --report-date")
        from .counter import instant, record
        instant(args.observed_at)
    if args.db is None:
        base = Path(os.getenv("LOCALAPPDATA", Path.home()/".local"/"share"))/"RadData"
        args.db = base/("receiver.sqlite" if args.command in ("receive", "history") else "edge.sqlite")
    args.db.parent.mkdir(parents=True, exist_ok=True)
    if args.command in ("transfer","receive"):
        (transfer if args.command=="transfer" else receive)(args.db,args.handoff)
    elif args.command == "history":
        from .history import history
        print(json.dumps(history(args.db, catalog=args.catalog, reference=args.reference,
                                 start=args.start, end=args.end), default=str))
    elif args.command == "status":
        print(json.dumps(status(args.db)))
    else:
        key = bytes.fromhex(os.environ["RAD_EDGE_KEY_HEX"])
        if args.command == "radfetch" and args.report_date:
            from .php_daily import read_daily
            try:
                context = json.loads(args.request_context.read_text()) if args.request_context else None
                rows, counts = read_daily(args.input, args.report_date, args.issuer, key, request_context=context)
            except (ValueError, OSError, TypeError, AttributeError):
                if args.counter_db:
                    record(args.counter_db, args.issuer, args.sender, args.report_date.isoformat(), args.observed_at, None)
                raise
            counts["batch"] = seal(args.db, args.sender, rows) if rows else None
            if args.counter_db:
                record(args.counter_db, args.issuer, args.sender, counts["report_date"],
                       args.observed_at, counts["provisional_by_reader"])
            print(json.dumps(counts))
            return
        rows = (radfetch if args.command=="radfetch" else radcapture)(args.input,args.issuer,key)
        print(seal(args.db,args.sender,rows) or "no new observations")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit(f"Offline operation rejected ({type(exc).__name__}); check source schema, batch and paths.") from None
