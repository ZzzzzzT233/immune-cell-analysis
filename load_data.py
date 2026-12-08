"""Part 1: build the SQLite database from cell-count.csv.

Usage:
    python load_data.py

Creates cell_count.db next to this script. Running it again rebuilds the
database from scratch, so it never contains duplicated rows.

Schema (one fact stored once):

    subjects ──< samples ──< cell_counts

    subjects     one row per patient: attributes that never change between
                 samples (project, condition, age, sex, treatment, response)
    samples      one row per biological sample: whose it is, how it was
                 processed (sample_type) and when it was taken
    cell_counts  one row per (sample, population): the measured count
"""

import csv
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "cell-count.csv"
DB_PATH = ROOT / "cell_count.db"

# Columns of the CSV that describe the subject or the sample. Every other
# column is treated as a cell population, so a new population column in the
# CSV is loaded without changing this script or the schema.
SUBJECT_COLUMNS = [
    "project",
    "subject",
    "condition",
    "age",
    "sex",
    "treatment",
    "response",
]
SAMPLE_COLUMNS = ["sample", "sample_type", "time_from_treatment_start"]

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE subjects (
    subject_id TEXT PRIMARY KEY,
    project    TEXT NOT NULL,
    condition  TEXT NOT NULL,
    age        INTEGER CHECK (age >= 0),
    sex        TEXT CHECK (sex IN ('M', 'F')),
    treatment  TEXT NOT NULL,
    -- NULL for subjects with no recorded response (e.g. untreated healthy controls)
    response   TEXT CHECK (response IN ('yes', 'no'))
);

CREATE TABLE samples (
    sample_id                 TEXT PRIMARY KEY,
    subject_id                TEXT NOT NULL REFERENCES subjects (subject_id),
    sample_type               TEXT NOT NULL,
    time_from_treatment_start INTEGER NOT NULL
);

CREATE TABLE cell_counts (
    sample_id  TEXT NOT NULL REFERENCES samples (sample_id),
    population TEXT NOT NULL,
    count      INTEGER NOT NULL CHECK (count >= 0),
    PRIMARY KEY (sample_id, population)
) WITHOUT ROWID;

-- Indexes for the joins and filters used by the analysis queries.
CREATE INDEX idx_subjects_project ON subjects (project);
CREATE INDEX idx_subjects_condition_treatment ON subjects (condition, treatment);
CREATE INDEX idx_samples_subject ON samples (subject_id);
CREATE INDEX idx_samples_type_time ON samples (sample_type, time_from_treatment_start);
CREATE INDEX idx_cell_counts_population ON cell_counts (population);
"""


def read_csv(path):
    """Return (rows, population_names) from the CSV."""
    with open(path, newline="") as handle:
        reader = csv.DictReader(handle)
        known = set(SUBJECT_COLUMNS + SAMPLE_COLUMNS)
        missing = known - set(reader.fieldnames)
        if missing:
            raise ValueError(f"{path.name} is missing columns: {sorted(missing)}")
        populations = [name for name in reader.fieldnames if name not in known]
        if not populations:
            raise ValueError(f"{path.name} has no cell population columns")
        return list(reader), populations


def build_tables(rows, populations):
    """Split the flat CSV rows into one list of tuples per table."""
    subjects = {}
    samples = []
    cell_counts = []

    for line_number, row in enumerate(rows, start=2):
        subject = (
            row["subject"],
            row["project"],
            row["condition"],
            int(row["age"]) if row["age"] else None,
            row["sex"] or None,
            row["treatment"],
            row["response"] or None,
        )
        # A subject appears on several rows (one per sample). Its attributes
        # must agree on all of them, otherwise the source data is ambiguous.
        previous = subjects.setdefault(row["subject"], subject)
        if previous != subject:
            raise ValueError(
                f"line {line_number}: subject {row['subject']} has conflicting "
                f"attributes: {previous} vs {subject}"
            )

        samples.append(
            (
                row["sample"],
                row["subject"],
                row["sample_type"],
                int(row["time_from_treatment_start"]),
            )
        )
        for population in populations:
            cell_counts.append((row["sample"], population, int(row[population])))

    return {
        "subjects": list(subjects.values()),
        "samples": samples,
        "cell_counts": cell_counts,
    }


def load(tables, db_path):
    """Create a fresh database at db_path and insert every table."""
    db_path.unlink(missing_ok=True)
    connection = sqlite3.connect(db_path)
    try:
        connection.executescript(SCHEMA)
        with connection:  # one transaction: all rows load or none do
            # Parents before children so foreign keys are satisfied.
            for name in ["subjects", "samples", "cell_counts"]:
                rows = tables[name]
                placeholders = ", ".join("?" * len(rows[0]))
                connection.executemany(
                    f"INSERT INTO {name} VALUES ({placeholders})", rows
                )
    finally:
        connection.close()


def verify(db_path, n_rows, n_populations):
    """Check that every CSV row made it into the database."""
    connection = sqlite3.connect(db_path)
    try:
        counts = {
            name: connection.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            for name in ["subjects", "samples", "cell_counts"]
        }
        broken = connection.execute("PRAGMA foreign_key_check").fetchall()
    finally:
        connection.close()

    if counts["samples"] != n_rows:
        raise RuntimeError(f"expected {n_rows} samples, loaded {counts['samples']}")
    if counts["cell_counts"] != n_rows * n_populations:
        raise RuntimeError(
            f"expected {n_rows * n_populations} cell counts, loaded {counts['cell_counts']}"
        )
    if broken:
        raise RuntimeError(f"{len(broken)} foreign key violations")
    return counts


def build_database(csv_path=CSV_PATH, db_path=DB_PATH):
    """Build the database from the CSV. Returns (n_csv_rows, rows per table)."""
    rows, populations = read_csv(csv_path)
    tables = build_tables(rows, populations)
    load(tables, db_path)
    counts = verify(db_path, len(rows), len(populations))
    return len(rows), counts


def main():
    n_rows, counts = build_database()

    print(f"Loaded {n_rows} rows from {CSV_PATH.name} into {DB_PATH.name}")
    for name, count in counts.items():
        print(f"  {name:<12}{count:>7} rows")


if __name__ == "__main__":
    main()
