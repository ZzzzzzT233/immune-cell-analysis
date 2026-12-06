"""Analysis of the cell-count database built by load_data.py.

Usage:
    python load_data.py     # once, to build cell_count.db
    python analysis.py      # print the results and save them to outputs/

The functions return pandas DataFrames so the dashboard can reuse them.
"""

import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "cell_count.db"
OUTPUT_DIR = ROOT / "outputs"


def connect(db_path=DB_PATH):
    """Open the database, with a clear error if it has not been built yet."""
    if not Path(db_path).exists():
        raise FileNotFoundError(f"{db_path} not found. Run `python load_data.py` first.")
    return sqlite3.connect(db_path)


# ---------------------------------------------------------------------------
# Part 2: relative frequency of each cell population in each sample
# ---------------------------------------------------------------------------

# One row per (sample, population). The window function sums the counts of
# all populations of the same sample, so the total and the percentage are
# computed by the database in a single pass.
FREQUENCY_QUERY = """
SELECT
    sample_id                                               AS sample,
    SUM(count) OVER (PARTITION BY sample_id)                AS total_count,
    population,
    count,
    100.0 * count / SUM(count) OVER (PARTITION BY sample_id) AS percentage
FROM cell_counts
ORDER BY sample_id, population
"""


def frequency_table(db_path=DB_PATH):
    """Return the summary table: sample, total_count, population, count, percentage.

    percentage is the population's share of the sample's total cell count,
    in percent (0-100). It is kept at full precision so later statistics are
    not affected by rounding; round only for display.
    """
    with closing(connect(db_path)) as connection:
        return pd.read_sql_query(FREQUENCY_QUERY, connection)


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    frequencies = frequency_table()
    path = OUTPUT_DIR / "frequency_table.csv"
    frequencies.to_csv(path, index=False)

    print("Part 2: relative frequency of each cell population per sample")
    print(frequencies.head(10).round({"percentage": 2}).to_string(index=False))
    print(
        f"... {len(frequencies)} rows "
        f"({frequencies['sample'].nunique()} samples x "
        f"{frequencies['population'].nunique()} populations), "
        f"saved to {path.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    main()
