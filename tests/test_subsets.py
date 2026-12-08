"""Part 4: subsets of the data."""

import pandas as pd
import pytest
from conftest import REAL_CSV

import analysis
import load_data

# project, subject, condition, sex, treatment, response, sample, sample_type, time, b_cell
# The first four samples match the baseline subset. Subject "a" has two of them.
ROWS = [
    ("prj1", "a", "melanoma", "M", "miraclib", "yes", "s01", "PBMC", 0, 100),
    ("prj1", "a", "melanoma", "M", "miraclib", "yes", "s02", "PBMC", 0, 200),
    ("prj1", "b", "melanoma", "F", "miraclib", "no", "s03", "PBMC", 0, 300),
    ("prj3", "c", "melanoma", "M", "miraclib", "no", "s04", "PBMC", 0, 400),
    (
        "prj1",
        "a",
        "melanoma",
        "M",
        "miraclib",
        "yes",
        "s05",
        "PBMC",
        7,
        500,
    ),  # not baseline
    ("prj2", "d", "melanoma", "F", "miraclib", "yes", "s06", "WB", 0, 600),  # not PBMC
    (
        "prj1",
        "e",
        "carcinoma",
        "M",
        "miraclib",
        "yes",
        "s07",
        "PBMC",
        0,
        700,
    ),  # not melanoma
    (
        "prj1",
        "f",
        "melanoma",
        "M",
        "phauximab",
        "yes",
        "s08",
        "PBMC",
        0,
        800,
    ),  # not miraclib
    ("prj1", "g", "healthy", "F", "none", "", "s09", "PBMC", 0, 900),  # healthy control
]


@pytest.fixture
def subset_db(write_csv, tmp_path):
    rows = [
        f"{project},{subject},{condition},60,{sex},{treatment},{response},"
        f"{sample},{sample_type},{time},{b_cell},20,30,25,15"
        for (
            project, subject, condition, sex, treatment, response,
            sample, sample_type, time, b_cell,
        ) in ROWS
    ]  # fmt: skip
    db_path = tmp_path / "subset.db"
    load_data.build_database(write_csv(rows), db_path)
    return db_path


def test_baseline_subset_contains_only_matching_samples(subset_db):
    samples = analysis.select_samples(subset_db, **analysis.BASELINE)
    assert list(samples["sample"]) == ["s01", "s02", "s03", "s04"]
    assert (samples["condition"] == "melanoma").all()
    assert (samples["treatment"] == "miraclib").all()
    assert (samples["sample_type"] == "PBMC").all()
    assert (samples["time_from_treatment_start"] == 0).all()


def test_samples_per_project(subset_db):
    counts = analysis.samples_per_project(subset_db, **analysis.BASELINE)
    assert dict(zip(counts["project"], counts["n_samples"])) == {"prj1": 3, "prj3": 1}


def test_subject_with_two_samples_is_counted_once(subset_db):
    # Four samples, but only three subjects: "a" has two baseline samples.
    by_response = analysis.subjects_by("response", subset_db, **analysis.BASELINE)
    assert dict(zip(by_response["response"], by_response["n_subjects"])) == {
        "yes": 1,
        "no": 2,
    }

    by_sex = analysis.subjects_by("sex", subset_db, **analysis.BASELINE)
    assert dict(zip(by_sex["sex"], by_sex["n_subjects"])) == {"M": 2, "F": 1}


def test_no_filters_returns_every_sample(subset_db):
    assert len(analysis.select_samples(subset_db)) == len(ROWS)


def test_filters_can_be_combined_freely(subset_db):
    samples = analysis.select_samples(subset_db, treatment="phauximab")
    assert list(samples["sample"]) == ["s08"]
    samples = analysis.select_samples(subset_db, condition="melanoma", time=7)
    assert list(samples["sample"]) == ["s05"]


def test_unknown_filter_is_rejected(subset_db):
    with pytest.raises(ValueError, match="unknown filters"):
        analysis.select_samples(subset_db, colour="blue")


def test_grouping_column_is_restricted(subset_db):
    with pytest.raises(ValueError, match="cannot group"):
        analysis.subjects_by("age; DROP TABLE subjects", subset_db)


def test_mean_count_uses_raw_counts_of_the_subset(subset_db):
    # Melanoma male responders at day 0, any treatment and sample type:
    # s01 (100), s02 (200) and s08 (800).
    mean, n_samples = analysis.mean_count(
        "b_cell", subset_db, condition="melanoma", sex="M", response="yes", time=0
    )
    assert n_samples == 3
    assert mean == pytest.approx((100 + 200 + 800) / 3)


def test_mean_count_of_empty_subset_is_none(subset_db):
    mean, n_samples = analysis.mean_count("b_cell", subset_db, condition="lymphoma")
    assert (mean, n_samples) == (None, 0)


# --- the real data ---------------------------------------------------------


@pytest.fixture(scope="module")
def raw_baseline():
    raw = pd.read_csv(REAL_CSV)
    return raw[
        (raw["condition"] == "melanoma")
        & (raw["treatment"] == "miraclib")
        & (raw["sample_type"] == "PBMC")
        & (raw["time_from_treatment_start"] == 0)
    ]


def test_real_baseline_samples_match_the_csv(real_db, raw_baseline):
    samples = analysis.select_samples(real_db, **analysis.BASELINE)
    assert sorted(samples["sample"]) == sorted(raw_baseline["sample"])
    assert len(samples) == 656


def test_real_baseline_counts_match_the_csv(real_db, raw_baseline):
    by_project = analysis.samples_per_project(real_db, **analysis.BASELINE)
    expected = raw_baseline.groupby("project").size().to_dict()
    assert dict(zip(by_project["project"], by_project["n_samples"])) == expected
    assert expected == {"prj1": 384, "prj3": 272}

    for column, reference in (
        ("response", {"yes": 331, "no": 325}),
        ("sex", {"M": 344, "F": 312}),
    ):
        counts = analysis.subjects_by(column, real_db, **analysis.BASELINE)
        expected = raw_baseline.groupby(column)["subject"].nunique().to_dict()
        assert dict(zip(counts[column], counts["n_subjects"])) == expected == reference


def test_real_mean_b_cell_count_matches_the_csv(real_db):
    raw = pd.read_csv(REAL_CSV)
    subset = raw[
        (raw["condition"] == "melanoma")
        & (raw["sex"] == "M")
        & (raw["response"] == "yes")
        & (raw["time_from_treatment_start"] == 0)
    ]
    mean, n_samples = analysis.mean_count(
        "b_cell", real_db, condition="melanoma", sex="M", response="yes", time=0
    )
    assert n_samples == len(subset) == 485
    assert mean == pytest.approx(subset["b_cell"].mean())
    assert f"{mean:.2f}" == "10206.15"
