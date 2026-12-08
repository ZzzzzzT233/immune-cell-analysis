"""Part 2: the frequency table."""

import numpy as np
import pandas as pd
import pytest
from conftest import REAL_CSV

import analysis
import load_data

COLUMNS = ["sample", "total_count", "population", "count", "percentage"]


def test_columns_match_the_specification(small_db):
    assert list(analysis.frequency_table(small_db).columns) == COLUMNS


def test_one_row_per_sample_and_population(small_db):
    table = analysis.frequency_table(small_db)
    assert len(table) == 3 * 5
    assert not table.duplicated(["sample", "population"]).any()


def test_values_match_hand_calculation(small_db):
    table = analysis.frequency_table(small_db).set_index(["sample", "population"])

    # s1: counts 10, 20, 30, 25, 15 -> total 100
    assert table.loc[("s1", "b_cell"), "total_count"] == 100
    assert table.loc[("s1", "b_cell"), "percentage"] == pytest.approx(10.0)
    assert table.loc[("s1", "cd8_t_cell"), "percentage"] == pytest.approx(20.0)
    assert table.loc[("s1", "cd4_t_cell"), "percentage"] == pytest.approx(30.0)
    assert table.loc[("s1", "nk_cell"), "percentage"] == pytest.approx(25.0)
    assert table.loc[("s1", "monocyte"), "percentage"] == pytest.approx(15.0)

    # s2: counts 1, 1, 1, 1, 4 -> total 8. Not a whole number of percent,
    # so this fails if the query does integer division.
    assert table.loc[("s2", "b_cell"), "total_count"] == 8
    assert table.loc[("s2", "b_cell"), "percentage"] == pytest.approx(12.5)
    assert table.loc[("s2", "monocyte"), "percentage"] == pytest.approx(50.0)

    # s3: only monocytes
    assert table.loc[("s3", "b_cell"), "percentage"] == pytest.approx(0.0)
    assert table.loc[("s3", "monocyte"), "percentage"] == pytest.approx(100.0)


def test_percentages_sum_to_100_per_sample(small_db):
    sums = analysis.frequency_table(small_db).groupby("sample")["percentage"].sum()
    assert sums.to_numpy() == pytest.approx(100.0)


def test_sample_with_no_cells_has_undefined_percentage(write_csv, tmp_path):
    db_path = tmp_path / "empty.db"
    rows = ["prj1,sbjA,melanoma,60,F,miraclib,yes,s1,PBMC,0,0,0,0,0,0"]
    load_data.build_database(write_csv(rows), db_path)

    table = analysis.frequency_table(db_path)
    assert (table["total_count"] == 0).all()
    assert table["percentage"].isna().all()


def test_missing_database_gives_a_helpful_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="load_data.py"):
        analysis.frequency_table(tmp_path / "does_not_exist.db")


def test_real_data_matches_independent_pandas_calculation(real_db):
    """Recompute the table straight from the CSV, without the database or SQL."""
    table = analysis.frequency_table(real_db)

    raw = pd.read_csv(REAL_CSV)
    populations = ["b_cell", "cd8_t_cell", "cd4_t_cell", "nk_cell", "monocyte"]
    expected = raw.melt(
        id_vars="sample",
        value_vars=populations,
        var_name="population",
        value_name="count",
    )
    expected["total_count"] = expected.groupby("sample")["count"].transform("sum")
    expected["percentage"] = 100 * expected["count"] / expected["total_count"]

    merged = table.merge(
        expected, on=["sample", "population"], suffixes=("", "_expected")
    )
    assert len(table) == len(expected) == len(merged) == len(raw) * len(populations)
    assert (merged["count"] == merged["count_expected"]).all()
    assert (merged["total_count"] == merged["total_count_expected"]).all()
    assert np.allclose(merged["percentage"], merged["percentage_expected"])


def test_real_data_percentages_sum_to_100(real_db):
    table = analysis.frequency_table(real_db)
    sums = table.groupby("sample")["percentage"].sum()
    assert np.allclose(sums, 100.0)
    assert not table.isna().any().any()
