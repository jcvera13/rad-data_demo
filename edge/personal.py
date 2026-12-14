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
