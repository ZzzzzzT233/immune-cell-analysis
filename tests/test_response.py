"""Part 3: responders vs non-responders."""

import numpy as np
import pandas as pd
import pytest
from conftest import REAL_CSV
from scipy.stats import mannwhitneyu

import analysis
import load_data

# subject, condition, treatment, response, sample, sample_type, time
# Only the first four subjects belong to the Part 3 group.
COHORT_ROWS = [
    ("r1", "melanoma", "miraclib", "yes", "s01", "PBMC", 0),
    ("r1", "melanoma", "miraclib", "yes", "s02", "PBMC", 7),
    ("r2", "melanoma", "miraclib", "yes", "s03", "PBMC", 0),
    ("n1", "melanoma", "miraclib", "no", "s04", "PBMC", 0),
    ("n2", "melanoma", "miraclib", "no", "s05", "PBMC", 0),
    ("x1", "carcinoma", "miraclib", "yes", "s06", "PBMC", 0),  # wrong condition
    ("x2", "melanoma", "phauximab", "yes", "s07", "PBMC", 0),  # wrong treatment
    ("x3", "melanoma", "miraclib", "no", "s08", "WB", 0),  # wrong sample type
    ("x4", "healthy", "none", "", "s09", "PBMC", 0),  # no response
]


@pytest.fixture
def cohort_db(write_csv, tmp_path):
    rows = [
        f"prj1,{subject},{condition},60,F,{treatment},{response},"
        f"{sample},{sample_type},{time},10,20,30,25,15"
        for subject, condition, treatment, response, sample, sample_type, time in COHORT_ROWS
    ]
    db_path = tmp_path / "cohort.db"
    load_data.build_database(write_csv(rows), db_path)
    return db_path


def frame(values_by_response, population="b_cell", time=0):
    """Build the input of compare_responders from {'yes': [...], 'no': [...]}."""
    rows = []
    for response, values in values_by_response.items():
        for index, value in enumerate(values):
            rows.append(
                {
                    "sample": f"{population}-{time}-{response}-{index}",
                    "subject": f"{response}-{index}",
                    "time_from_treatment_start": time,
                    "response": response,
                    "population": population,
                    "percentage": value,
                }
            )
    return pd.DataFrame(rows)


# --- which samples are compared -------------------------------------------


def test_only_melanoma_miraclib_pbmc_samples_with_a_response(cohort_db):
    cohort = analysis.response_frequencies(cohort_db)
    assert set(cohort["sample"]) == {"s01", "s02", "s03", "s04", "s05"}
    assert set(cohort["subject"]) == {"r1", "r2", "n1", "n2"}


def test_cohort_uses_the_part_2_percentages(cohort_db):
    cohort = analysis.response_frequencies(cohort_db)
    table = analysis.frequency_table(cohort_db)
    merged = cohort.merge(table, on=["sample", "population"], suffixes=("", "_table"))
    assert len(merged) == len(cohort) == 5 * 5
    assert np.allclose(merged["percentage"], merged["percentage_table"])


def test_other_groups_can_be_selected(cohort_db):
    cohort = analysis.response_frequencies(cohort_db, treatment="phauximab")
    assert set(cohort["sample"]) == {"s07"}


# --- the statistics --------------------------------------------------------


def test_statistics_match_hand_calculation():
    # Responders 12, 15, 18 vs non-responders 9, 11, 14.
    # Of the 3 x 3 pairs the responder is higher in 8, so U = 8 and the
    # exact two-sided p-value is 2 * 2/20 = 0.2.
    result = analysis.compare_responders(
        frame({"yes": [12, 15, 18], "no": [9, 11, 14]})
    )
    row = result.iloc[0]
    assert (row["n_responders"], row["n_non_responders"]) == (3, 3)
    assert row["median_responders"] == 15
    assert row["median_non_responders"] == 11
    assert row["median_difference"] == 4
    assert row["u_statistic"] == 8
    assert row["prob_responder_higher"] == pytest.approx(8 / 9)
    assert row["p_value"] == pytest.approx(0.2)


def test_benjamini_hochberg_correction_matches_hand_calculation():
    # Two tests. b_cell: p = 0.2 (as above). nk_cell: four against four with
    # no overlap, exact p = 2/70. Sorted: 2/70 (rank 1), 0.2 (rank 2).
    # Adjusted = p * 2 / rank -> 4/70 and 0.2.
    data = pd.concat(
        [
            frame({"yes": [12, 15, 18], "no": [9, 11, 14]}, population="b_cell"),
            frame({"yes": [5, 6, 7, 8], "no": [1, 2, 3, 4]}, population="nk_cell"),
        ]
    )
    result = analysis.compare_responders(data).set_index("population")
    assert result.loc["nk_cell", "p_value"] == pytest.approx(2 / 70)
    assert result.loc["nk_cell", "p_adjusted"] == pytest.approx(4 / 70)
    assert result.loc["b_cell", "p_adjusted"] == pytest.approx(0.2)
    # 4/70 = 0.057 is above 0.05: significant before correction, not after.
    assert not result["significant"].any()


def test_clear_difference_is_reported_as_significant():
    responders = list(range(30, 50))
    non_responders = list(range(20))
    result = analysis.compare_responders(
        frame({"yes": responders, "no": non_responders})
    )
    assert result["significant"].all()
    assert result["prob_responder_higher"].iloc[0] == 1.0


def test_each_time_point_is_tested_separately():
    data = pd.concat(
        [
            frame({"yes": [12, 15, 18], "no": [9, 11, 14]}, time=0),
            frame({"yes": [9, 11, 14], "no": [12, 15, 18]}, time=7),
        ]
    )
    result = analysis.compare_responders(data).set_index("time_from_treatment_start")
    assert list(result.index) == [0, 7]
    assert result.loc[0, "median_difference"] == 4
    assert result.loc[7, "median_difference"] == -4


def test_repeated_samples_of_a_subject_in_one_test_are_rejected():
    data = frame({"yes": [12, 15, 18], "no": [9, 11, 14]})
    data.loc[1, "subject"] = data.loc[0, "subject"]  # same patient twice on day 0
    with pytest.raises(ValueError, match="independent"):
        analysis.compare_responders(data)


def test_group_without_non_responders_is_reported_but_not_tested():
    result = analysis.compare_responders(frame({"yes": [12, 15, 18], "no": []}))
    row = result.iloc[0]
    assert row["n_non_responders"] == 0
    assert np.isnan(row["p_value"])
    assert not row["significant"]


def test_boxplot_file_is_written(cohort_db, tmp_path):
    cohort = analysis.response_frequencies(cohort_db)
    statistics = analysis.compare_responders(cohort)
    path = tmp_path / "boxplots.png"
    analysis.plot_response_boxplots(cohort, statistics, path)
    assert path.stat().st_size > 0


def test_group_without_any_samples_gives_an_empty_table(cohort_db):
    cohort = analysis.response_frequencies(cohort_db, condition="lymphoma")
    result = analysis.compare_responders(cohort)
    assert result.empty
    assert list(result.columns) == analysis.STATISTICS_COLUMNS


# --- all days combined -----------------------------------------------------


def test_subject_means_average_each_subject_over_its_samples():
    data = pd.DataFrame(
        {
            "sample": ["s1", "s2", "s3", "s4"],
            "subject": ["a", "a", "a", "b"],
            "time_from_treatment_start": [0, 7, 14, 0],
            "response": ["yes", "yes", "yes", "no"],
            "population": ["b_cell"] * 4,
            "percentage": [10.0, 20.0, 30.0, 8.0],
        }
    )
    means = analysis.subject_means(data).set_index("subject")
    assert len(means) == 2
    assert means.loc["a", "percentage"] == pytest.approx(20.0)
    assert means.loc["b", "percentage"] == pytest.approx(8.0)
    assert (means["time_from_treatment_start"] == analysis.ALL_DAYS).all()


def test_combined_comparison_counts_each_subject_once(cohort_db):
    cohort = analysis.response_frequencies(cohort_db)  # r1 has two samples
    combined = analysis.compare_responders(analysis.subject_means(cohort))
    assert len(combined) == 5
    assert (combined["n_responders"] == 2).all()
    assert (combined["n_non_responders"] == 2).all()


def test_findings_name_the_closest_population_when_nothing_is_significant():
    result = analysis.compare_responders(
        frame({"yes": [12, 15, 18], "no": [9, 11, 14]})
    )
    (line,) = analysis.describe_findings(result)
    assert "no population differs significantly" in line
    assert "b_cell" in line and "q = 0.2" in line


# --- the real data ---------------------------------------------------------


def test_real_data_combined_matches_independent_calculation_from_the_csv(real_db):
    raw = pd.read_csv(REAL_CSV)
    populations = ["b_cell", "cd8_t_cell", "cd4_t_cell", "nk_cell", "monocyte"]
    group = raw[
        (raw["condition"] == "melanoma")
        & (raw["treatment"] == "miraclib")
        & (raw["sample_type"] == "PBMC")
    ]
    percentage = 100 * group[populations].div(group[populations].sum(axis=1), axis=0)
    per_subject = (
        percentage.groupby([group["subject"], group["response"]]).mean().reset_index()
    )

    cohort = analysis.response_frequencies(real_db)
    combined = analysis.compare_responders(analysis.subject_means(cohort)).set_index(
        "population"
    )
    assert len(combined) == len(populations)
    for population in populations:
        yes = per_subject.loc[per_subject["response"] == "yes", population]
        no = per_subject.loc[per_subject["response"] == "no", population]
        expected = mannwhitneyu(yes, no, alternative="two-sided")
        assert combined.loc[population, "n_responders"] == len(yes) == 331
        assert combined.loc[population, "n_non_responders"] == len(no) == 325
        assert combined.loc[population, "p_value"] == pytest.approx(expected.pvalue)


def test_real_data_matches_independent_calculation_from_the_csv(real_db):
    """Redo one test straight from the CSV, without the database or analysis code."""
    raw = pd.read_csv(REAL_CSV)
    populations = ["b_cell", "cd8_t_cell", "cd4_t_cell", "nk_cell", "monocyte"]
    group = raw[
        (raw["condition"] == "melanoma")
        & (raw["treatment"] == "miraclib")
        & (raw["sample_type"] == "PBMC")
    ]
    statistics = analysis.compare_responders(analysis.response_frequencies(real_db))
    assert len(statistics) == 3 * len(populations)

    for time in (0, 7, 14):
        day = group[group["time_from_treatment_start"] == time]
        percentage = 100 * day[populations].div(day[populations].sum(axis=1), axis=0)
        for population in populations:
            yes = percentage.loc[day["response"] == "yes", population]
            no = percentage.loc[day["response"] == "no", population]
            expected = mannwhitneyu(yes, no, alternative="two-sided")
            row = statistics[
                (statistics["time_from_treatment_start"] == time)
                & (statistics["population"] == population)
            ].iloc[0]
            assert (row["n_responders"], row["n_non_responders"]) == (len(yes), len(no))
            assert row["p_value"] == pytest.approx(expected.pvalue)
            assert row["median_difference"] == pytest.approx(yes.median() - no.median())


def test_real_data_counts_each_subject_once_per_day(real_db):
    cohort = analysis.response_frequencies(real_db)
    per_test = cohort.groupby(["time_from_treatment_start", "population"])["subject"]
    assert (per_test.nunique() == per_test.size()).all()
