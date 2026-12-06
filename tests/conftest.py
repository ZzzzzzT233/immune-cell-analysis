"""Shared fixtures: a tiny hand-written dataset and the real one."""

from pathlib import Path

import pytest

import load_data

REAL_CSV = Path(__file__).resolve().parent.parent / "cell-count.csv"

HEADER = (
    "project,subject,condition,age,sex,treatment,response,"
    "sample,sample_type,time_from_treatment_start,"
    "b_cell,cd8_t_cell,cd4_t_cell,nk_cell,monocyte"
)

# Two subjects, three samples. Totals are 100, 8 and 50 so the expected
# percentages are easy to work out by hand.
SMALL_ROWS = [
    "prj1,sbjA,melanoma,60,F,miraclib,yes,s1,PBMC,0,10,20,30,25,15",
    "prj1,sbjA,melanoma,60,F,miraclib,yes,s2,PBMC,7,1,1,1,1,4",
    "prj2,sbjB,healthy,55,M,none,,s3,WB,0,0,0,0,0,50",
]


@pytest.fixture
def write_csv(tmp_path):
    """Return a function that writes CSV lines to a temp file and returns its path."""

    def _write(rows, header=HEADER):
        path = tmp_path / "cells.csv"
        path.write_text("\n".join([header, *rows]) + "\n")
        return path

    return _write


@pytest.fixture
def small_db(write_csv, tmp_path):
    """Database built from the hand-written dataset."""
    db_path = tmp_path / "small.db"
    load_data.build_database(write_csv(SMALL_ROWS), db_path)
    return db_path


@pytest.fixture(scope="session")
def real_db(tmp_path_factory):
    """Database built from the real cell-count.csv, in a temp directory."""
    db_path = tmp_path_factory.mktemp("real") / "real.db"
    load_data.build_database(REAL_CSV, db_path)
    return db_path
