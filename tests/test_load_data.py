"""Part 1: the CSV is split into subjects, samples and cell_counts correctly."""

import csv
import sqlite3

import pytest
from conftest import HEADER, REAL_CSV, SMALL_ROWS

import load_data


def query(db_path, sql):
    connection = sqlite3.connect(db_path)
    try:
        return connection.execute(sql).fetchall()
    finally:
        connection.close()


def test_row_counts_per_table(small_db):
    assert query(small_db, "SELECT COUNT(*) FROM subjects") == [(2,)]
    assert query(small_db, "SELECT COUNT(*) FROM samples") == [(3,)]
    assert query(small_db, "SELECT COUNT(*) FROM cell_counts") == [(15,)]


def test_subject_is_stored_once_with_its_attributes(small_db):
    rows = query(small_db, "SELECT * FROM subjects WHERE subject_id = 'sbjA'")
    assert rows == [("sbjA", "prj1", "melanoma", 60, "F", "miraclib", "yes")]


def test_samples_point_to_their_subject(small_db):
    rows = query(small_db, "SELECT * FROM samples ORDER BY sample_id")
    assert rows == [
        ("s1", "sbjA", "PBMC", 0),
        ("s2", "sbjA", "PBMC", 7),
        ("s3", "sbjB", "WB", 0),
    ]


def test_counts_are_stored_one_row_per_population(small_db):
    rows = query(
        small_db,
        "SELECT population, count FROM cell_counts WHERE sample_id = 's1' ORDER BY population",
    )
    assert rows == [
        ("b_cell", 10),
        ("cd4_t_cell", 30),
        ("cd8_t_cell", 20),
        ("monocyte", 15),
        ("nk_cell", 25),
    ]


def test_empty_response_becomes_null(small_db):
    assert query(
        small_db, "SELECT response FROM subjects WHERE subject_id = 'sbjB'"
    ) == [(None,)]


def test_running_twice_does_not_duplicate_rows(write_csv, tmp_path):
    csv_path = write_csv(SMALL_ROWS)
    db_path = tmp_path / "twice.db"
    load_data.build_database(csv_path, db_path)
    load_data.build_database(csv_path, db_path)
    assert query(db_path, "SELECT COUNT(*) FROM samples") == [(3,)]


def test_new_population_column_is_loaded_without_code_changes(write_csv, tmp_path):
    rows = [row + ",7" for row in SMALL_ROWS]
    db_path = tmp_path / "extra.db"
    load_data.build_database(write_csv(rows, header=HEADER + ",treg"), db_path)
    assert (
        query(db_path, "SELECT count FROM cell_counts WHERE population = 'treg'")
        == [(7,)] * 3
    )


def test_conflicting_subject_attributes_are_rejected(write_csv, tmp_path):
    # Same subject, but the second row says a different response.
    rows = [SMALL_ROWS[0], SMALL_ROWS[1].replace(",yes,", ",no,")]
    with pytest.raises(ValueError, match="conflicting"):
        load_data.build_database(write_csv(rows), tmp_path / "bad.db")


def test_missing_column_is_rejected(write_csv, tmp_path):
    header = HEADER.replace("sample_type,", "")
    rows = [row.replace("PBMC,", "").replace("WB,", "") for row in SMALL_ROWS]
    with pytest.raises(ValueError, match="sample_type"):
        load_data.build_database(write_csv(rows, header=header), tmp_path / "bad.db")


def test_negative_count_is_rejected(write_csv, tmp_path):
    rows = ["prj1,sbjA,melanoma,60,F,miraclib,yes,s1,PBMC,0,-1,20,30,25,15"]
    with pytest.raises(sqlite3.IntegrityError):
        load_data.build_database(write_csv(rows), tmp_path / "bad.db")


def test_duplicate_sample_id_is_rejected(write_csv, tmp_path):
    with pytest.raises(sqlite3.IntegrityError):
        load_data.build_database(
            write_csv([SMALL_ROWS[0], SMALL_ROWS[0]]), tmp_path / "bad.db"
        )


def test_real_csv_loads_every_row(real_db):
    with open(REAL_CSV, newline="") as handle:
        rows = list(csv.DictReader(handle))
    n_subjects = len({row["subject"] for row in rows})

    assert query(real_db, "SELECT COUNT(*) FROM samples") == [(len(rows),)]
    assert query(real_db, "SELECT COUNT(*) FROM subjects") == [(n_subjects,)]
    assert query(real_db, "SELECT COUNT(*) FROM cell_counts") == [(len(rows) * 5,)]
