"""Personal view of synthetic first-final evidence in the offline receiver."""
import sqlite3
import streamlit as st

from access import own_history


def show_history(user, cfg):
    try:
        result = own_history(user, cfg)
    except (OSError, ValueError, sqlite3.Error):
        st.info("Offline history is unavailable. Your other reports are still available.")
        return
    if result is None:
        return
    st.subheader("My offline history")
    rows, captured = result
    if not rows:
        st.info("No eligible first-final records for your reader ID.")
        return
    st.caption(f"Observed first-final dates {rows[0]['day']} to {rows[-1]['day']}. "
               f"Latest capture of eligible evidence (UTC) {captured}. Independent verification pending.")
    labels = {"day":"First-final date", "provisional_accessions":"Provisional accessions",
              "recorded_wu":"Recorded WU", "reference_wu":"Reference WU",
              "unmapped_procedures":"Procedures without WU", "conflicting_wu_procedures":"Procedures with conflicting WU"}
    st.dataframe([{label: row[key] for key,label in labels.items()} for row in rows], hide_index=True)


def show_counter(user, cfg):
    from datetime import datetime, timedelta, timezone
    from pathlib import Path
    from .counter import personal
    from .model import PACIFIC

    st.subheader("My daily completed exams")
    day = st.date_input("Pacific report date", value=datetime.now(PACIFIC).date(), key="php_counter_day")
    try:
        snapshot = personal(Path(cfg["daily_counter"]), day.isoformat(), user, cfg["demo"])
        stale_after = timedelta(minutes=float(cfg.get("counter_stale_minutes", 60)))
    except (ValueError, OSError, sqlite3.Error):
        st.info("Daily counter unavailable.")
        return
    if snapshot is None or snapshot[1] is None:
        st.info("Waiting for a validated report for this date.")
        if snapshot:
            st.warning("The latest refresh failed validation.")
        return
    attempted, validated, count = snapshot
    st.metric("Provisional completed accessions", count)
    through = datetime.fromisoformat(validated)
    st.caption(f"Last validated snapshot captured {through.astimezone(PACIFIC):%Y-%m-%d %H:%M %Z}.")
    if attempted > validated:
        st.warning("The latest refresh failed validation. Showing the previous complete snapshot.")
    elif datetime.now(timezone.utc) - through > stale_after:
        st.info("Historical or stale snapshot. Check the capture time before using this count.")
