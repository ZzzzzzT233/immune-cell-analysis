"""Entry point for the hosted dashboard (Streamlit Community Cloud).

The host only runs `streamlit run`; it never runs `make pipeline`. So if the
database is missing, build it here with the same loader the pipeline uses,
then show the dashboard. Locally, `make dashboard` runs dashboard.py directly.
"""

import runpy
import threading
import uuid
from pathlib import Path

import streamlit as st

import analysis
import load_data


@st.cache_resource(show_spinner=False)
def build_lock():
    """One lock shared by every visitor of this server."""
    return threading.Lock()


def ensure_database():
    """Build the database once, even when several visitors arrive together."""
    with build_lock():
        if analysis.DB_PATH.exists():
            return
        # Build under a unique temporary name and rename, so nobody ever
        # opens a half-written database.
        temporary = analysis.DB_PATH.with_name(f"{uuid.uuid4().hex}.building")
        try:
            load_data.build_database(db_path=temporary)
            temporary.replace(analysis.DB_PATH)
        finally:
            temporary.unlink(missing_ok=True)


ensure_database()
runpy.run_path(str(Path(__file__).with_name("dashboard.py")), run_name="__main__")
