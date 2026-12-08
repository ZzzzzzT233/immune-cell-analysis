"""Entry point for the hosted dashboard (Streamlit Community Cloud).

The host only runs `streamlit run`; it never runs `make pipeline`. So if the
database is missing, build it here with the same loader the pipeline uses,
then show the dashboard. Locally, `make dashboard` runs dashboard.py directly.
"""

import runpy
from pathlib import Path

import analysis
import load_data

if not analysis.DB_PATH.exists():
    # Build under a temporary name and rename, so another visitor never
    # opens a half-written database.
    temporary = analysis.DB_PATH.with_suffix(".building")
    load_data.build_database(db_path=temporary)
    temporary.replace(analysis.DB_PATH)

runpy.run_path(str(Path(__file__).with_name("dashboard.py")), run_name="__main__")
