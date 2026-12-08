"""Analysis of the cell-count database built by load_data.py.

Usage:
    python load_data.py     # once, to build cell_count.db
    python analysis.py      # print the results and save them to outputs/

The functions return pandas DataFrames so the dashboard can reuse them.
"""

import sqlite3
from contextlib import closing
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # write figures to files; never open a window

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from scipy.stats import mannwhitneyu
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "cell_count.db"
OUTPUT_DIR = ROOT / "outputs"

ALPHA = 0.05
RESPONSE_LABELS = {"yes": "Responder", "no": "Non-responder"}
RESPONSE_COLORS = {"Responder": "#257de0", "Non-responder": "#f47230"}
ALL_DAYS = "all"  # value of time_from_treatment_start in the combined comparison


def connect(db_path=DB_PATH):
    """Open the database, with a clear error if it has not been built yet."""
    if not Path(db_path).exists():
        raise FileNotFoundError(
            f"{db_path} not found. Run `python load_data.py` first."
        )
    return sqlite3.connect(db_path)


# ---------------------------------------------------------------------------
# Part 2: relative frequency of each cell population in each sample
# ---------------------------------------------------------------------------

# One row per (sample, population). The window function sums the counts of
# all populations of the same sample, so the total and the percentage are
# computed by the database in a single pass.
FREQUENCY_SELECT = """
SELECT
    sample_id                                               AS sample,
    SUM(count) OVER (PARTITION BY sample_id)                AS total_count,
    population,
    count,
    100.0 * count / SUM(count) OVER (PARTITION BY sample_id) AS percentage
FROM cell_counts
"""

FREQUENCY_QUERY = FREQUENCY_SELECT + "ORDER BY sample_id, population"


def frequency_table(db_path=DB_PATH):
    """Return the summary table: sample, total_count, population, count, percentage.

    percentage is the population's share of the sample's total cell count,
    in percent (0-100). It is kept at full precision so later statistics are
    not affected by rounding; round only for display.
    """
    with closing(connect(db_path)) as connection:
        return pd.read_sql_query(FREQUENCY_QUERY, connection)


# ---------------------------------------------------------------------------
# Part 3: responders vs non-responders
# ---------------------------------------------------------------------------

# The Part 2 summary table, restricted to one group of patients and joined to
# the response and the time of each sample.
RESPONSE_QUERY = f"""
WITH frequencies AS ({FREQUENCY_SELECT})
SELECT
    f.sample,
    su.subject_id                AS subject,
    sa.time_from_treatment_start,
    su.response,
    f.population,
    f.percentage
FROM frequencies f
JOIN samples  sa ON sa.sample_id = f.sample
JOIN subjects su ON su.subject_id = sa.subject_id
WHERE su.condition = :condition
  AND su.treatment = :treatment
  AND sa.sample_type = :sample_type
  AND su.response IN ('yes', 'no')
ORDER BY sa.time_from_treatment_start, f.population, f.sample
"""


def response_frequencies(
    db_path=DB_PATH, condition="melanoma", treatment="miraclib", sample_type="PBMC"
):
    """Return the population percentages of the samples used to compare response.

    Defaults to the question asked in Part 3: PBMC samples of melanoma
    patients treated with miraclib.
    """
    parameters = {
        "condition": condition,
        "treatment": treatment,
        "sample_type": sample_type,
    }
    with closing(connect(db_path)) as connection:
        return pd.read_sql_query(RESPONSE_QUERY, connection, params=parameters)


STATISTICS_COLUMNS = [
    "time_from_treatment_start",
    "population",
    "n_responders",
    "n_non_responders",
    "median_responders",
    "median_non_responders",
    "median_difference",
    "prob_responder_higher",
    "u_statistic",
    "p_value",
    "p_adjusted",
    "significant",
]


def subject_means(frequencies):
    """Average each subject's samples into one value per population.

    Used for the combined comparison over all days: every patient still
    counts once, and all of their samples contribute.
    """
    means = frequencies.groupby(["subject", "response", "population"], as_index=False)[
        "percentage"
    ].mean()
    means["sample"] = means["subject"]
    means["time_from_treatment_start"] = ALL_DAYS
    return means


def compare_responders(frequencies, alpha=ALPHA):
    """Test responders against non-responders, per time point and population.

    Each patient is sampled at several time points, and samples of the same
    patient are not independent. Testing each time point on its own means
    every patient is counted once per test.

    Test: two-sided Mann-Whitney U (no assumption about the shape of the data).
    p_adjusted: Benjamini-Hochberg correction over all tests in the table.
    prob_responder_higher: chance that a randomly chosen responder has a
    higher percentage than a randomly chosen non-responder (0.5 = no difference).
    """
    rows = []
    groups = frequencies.groupby(["time_from_treatment_start", "population"], sort=True)
    for (time, population), group in groups:
        if group["subject"].duplicated().any():
            raise ValueError(
                f"a subject has more than one sample at time {time}; "
                "the samples in one test would not be independent"
            )
        responders = group.loc[group["response"] == "yes", "percentage"]
        non_responders = group.loc[group["response"] == "no", "percentage"]

        row = {
            "time_from_treatment_start": time,
            "population": population,
            "n_responders": len(responders),
            "n_non_responders": len(non_responders),
            "median_responders": responders.median(),
            "median_non_responders": non_responders.median(),
            "median_difference": responders.median() - non_responders.median(),
            "prob_responder_higher": float("nan"),
            "u_statistic": float("nan"),
            "p_value": float("nan"),
        }
        if len(responders) and len(non_responders):
            test = mannwhitneyu(responders, non_responders, alternative="two-sided")
            row["u_statistic"] = test.statistic
            row["p_value"] = test.pvalue
            row["prob_responder_higher"] = test.statistic / (
                len(responders) * len(non_responders)
            )
        rows.append(row)

    results = pd.DataFrame(rows, columns=STATISTICS_COLUMNS[:-2])
    results["p_adjusted"] = float("nan")
    tested = results["p_value"].notna()
    if tested.any():
        results.loc[tested, "p_adjusted"] = multipletests(
            results.loc[tested, "p_value"], method="fdr_bh"
        )[1]
    results["significant"] = results["p_adjusted"] < alpha
    return results


def plot_response_boxplots(
    frequencies, statistics, path, cohort="melanoma, miraclib, PBMC"
):
    """Save one boxplot panel per population: responders vs non-responders by day."""
    data = frequencies.assign(Response=frequencies["response"].map(RESPONSE_LABELS))
    populations = sorted(data["population"].unique())
    times = sorted(data["time_from_treatment_start"].unique())

    figure, axes = plt.subplots(
        1, len(populations), figsize=(3.4 * len(populations), 4.6)
    )
    for axis, population in zip(axes, populations):
        sns.boxplot(
            data=data[data["population"] == population],
            x="time_from_treatment_start",
            y="percentage",
            hue="Response",
            order=times,
            hue_order=list(RESPONSE_COLORS),
            palette=RESPONSE_COLORS,
            width=0.7,
            gap=0.15,
            linewidth=1,
            fliersize=2,
            ax=axis,
        )
        axis.set_title(population, fontsize=11, loc="left")
        axis.set_xlabel("Days from treatment start")
        axis.set_ylabel("Relative frequency (%)" if axis is axes[0] else "")
        axis.grid(axis="y", color="#e6e6e6", linewidth=0.8)
        axis.set_axisbelow(True)
        sns.despine(ax=axis)
        axis.get_legend().remove()

        # Adjusted p-value above each day; bold when significant.
        top = axis.get_ylim()[1]
        axis.set_ylim(top=top + 0.08 * (top - axis.get_ylim()[0]))
        for position, time in enumerate(times):
            match = statistics[
                (statistics["population"] == population)
                & (statistics["time_from_treatment_start"] == time)
            ]
            if match.empty or pd.isna(match["p_adjusted"].iloc[0]):
                continue
            axis.text(
                position,
                top,
                f"q = {match['p_adjusted'].iloc[0]:.2g}",
                ha="center",
                va="bottom",
                fontsize=9,
                color="#1a1a1a",
                fontweight="bold" if match["significant"].iloc[0] else "normal",
            )

    handles = [
        plt.Rectangle((0, 0), 1, 1, color=color) for color in RESPONSE_COLORS.values()
    ]
    figure.legend(
        handles,
        list(RESPONSE_COLORS),
        loc="upper right",
        ncol=2,
        frameon=False,
        fontsize=10,
    )
    figure.suptitle(
        f"Cell population frequencies: responders vs non-responders ({cohort})",
        x=0.01,
        ha="left",
        fontsize=13,
    )
    figure.text(
        0.01,
        0.01,
        "q = Mann-Whitney U p-value after Benjamini-Hochberg correction; bold = q < "
        f"{ALPHA}. Each patient appears once per day.",
        fontsize=8.5,
        color="#555555",
    )
    figure.tight_layout(rect=(0, 0.03, 1, 0.95))
    figure.savefig(path, dpi=150)
    plt.close(figure)


def describe_findings(statistics):
    """Return plain-language sentences summarising the comparison."""
    lines = []
    for time, group in statistics.groupby("time_from_treatment_start"):
        label = "All days (mean per subject)" if time == ALL_DAYS else f"Day {time}"
        significant = group[group["significant"]]
        if significant.empty:
            line = f"{label}: no population differs significantly."
            tested = group.dropna(subset=["p_adjusted"])
            if not tested.empty:
                closest = tested.loc[tested["p_adjusted"].idxmin()]
                line += (
                    f" Closest: {closest['population']} "
                    f"({closest['median_difference']:+.2f} percentage points, "
                    f"q = {closest['p_adjusted']:.3g})."
                )
            lines.append(line)
            continue
        parts = [
            f"{row.population} is {'higher' if row.median_difference > 0 else 'lower'} in "
            f"responders ({row.median_difference:+.2f} percentage points, "
            f"q = {row.p_adjusted:.3g})"
            for row in significant.itertuples()
        ]
        lines.append(f"{label}: " + "; ".join(parts) + ".")
    return lines


def format_statistics(statistics):
    """Round the statistics table for printing."""
    return statistics.rename(columns={"time_from_treatment_start": "day"}).round(
        {
            "median_responders": 2,
            "median_non_responders": 2,
            "median_difference": 2,
            "prob_responder_higher": 3,
            "u_statistic": 0,
            "p_value": 4,
            "p_adjusted": 4,
        }
    )


# ---------------------------------------------------------------------------
# Part 4: subsets of the data
# ---------------------------------------------------------------------------

# Samples joined to their subject. Every filter is optional: a filter that
# is NULL keeps all values, so the same query serves any combination.
COHORT_CTE = """
WITH cohort AS (
    SELECT
        sa.sample_id                 AS sample,
        su.subject_id                AS subject,
        su.project,
        su.condition,
        su.treatment,
        su.response,
        su.sex,
        su.age,
        sa.sample_type,
        sa.time_from_treatment_start
    FROM samples sa
    JOIN subjects su ON su.subject_id = sa.subject_id
    WHERE (:condition   IS NULL OR su.condition = :condition)
      AND (:treatment   IS NULL OR su.treatment = :treatment)
      AND (:sample_type IS NULL OR sa.sample_type = :sample_type)
      AND (:time        IS NULL OR sa.time_from_treatment_start = :time)
      AND (:sex         IS NULL OR su.sex = :sex)
      AND (:response    IS NULL OR su.response = :response)
)
"""

FILTERS = ("condition", "treatment", "sample_type", "time", "sex", "response")

# The subset asked for in Part 4: melanoma PBMC samples at baseline from
# patients treated with miraclib.
BASELINE = {
    "condition": "melanoma",
    "treatment": "miraclib",
    "sample_type": "PBMC",
    "time": 0,
}


def _filter_parameters(filters):
    unknown = set(filters) - set(FILTERS)
    if unknown:
        raise ValueError(f"unknown filters: {sorted(unknown)}; choose from {FILTERS}")
    return {name: filters.get(name) for name in FILTERS}


def _query(sql, filters, db_path):
    with closing(connect(db_path)) as connection:
        return pd.read_sql_query(
            COHORT_CTE + sql, connection, params=_filter_parameters(filters)
        )


def select_samples(db_path=DB_PATH, **filters):
    """Return the samples that match the filters, one row per sample."""
    return _query("SELECT * FROM cohort ORDER BY sample", filters, db_path)


def samples_per_project(db_path=DB_PATH, **filters):
    """Count the matching samples in each project."""
    sql = "SELECT project, COUNT(*) AS n_samples FROM cohort GROUP BY project ORDER BY project"
    return _query(sql, filters, db_path)


def subjects_by(column, db_path=DB_PATH, **filters):
    """Count the matching subjects per value of a subject column.

    A subject with several matching samples is counted once.
    """
    if column not in ("response", "sex", "project", "condition", "treatment"):
        raise ValueError(f"cannot group subjects by {column!r}")
    sql = (
        f"SELECT {column}, COUNT(DISTINCT subject) AS n_subjects "
        f"FROM cohort GROUP BY {column} ORDER BY {column}"
    )
    return _query(sql, filters, db_path)


def mean_count(population, db_path=DB_PATH, **filters):
    """Return (mean cell count, number of samples) of one population in a subset."""
    sql = """
    SELECT AVG(c.count) AS mean_count, COUNT(*) AS n_samples
    FROM cohort
    JOIN cell_counts c ON c.sample_id = cohort.sample
    WHERE c.population = :population
    """
    parameters = {**_filter_parameters(filters), "population": population}
    with closing(connect(db_path)) as connection:
        mean, n_samples = connection.execute(COHORT_CTE + sql, parameters).fetchone()
    return mean, n_samples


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

    cohort = response_frequencies()
    statistics = compare_responders(cohort)
    combined = compare_responders(subject_means(cohort))
    statistics_path = OUTPUT_DIR / "response_statistics.csv"
    combined_path = OUTPUT_DIR / "response_statistics_all_days.csv"
    figure_path = OUTPUT_DIR / "response_boxplots.png"
    statistics.to_csv(statistics_path, index=False)
    combined.to_csv(combined_path, index=False)
    plot_response_boxplots(cohort, statistics, figure_path)

    print("\nPart 3: responders vs non-responders (melanoma, miraclib, PBMC)")
    print(
        f"{cohort['subject'].nunique()} subjects, {cohort['sample'].nunique()} samples. "
        "Two-sided Mann-Whitney U with Benjamini-Hochberg correction."
    )
    print(f"\nMain analysis: each day separately ({len(statistics)} tests)")
    print(format_statistics(statistics).to_string(index=False))
    for line in describe_findings(statistics):
        print(line)
    print(
        f"\nSupplementary: all days combined, mean per subject ({len(combined)} tests)"
    )
    print(format_statistics(combined).to_string(index=False))
    for line in describe_findings(combined):
        print(line)
    print(
        f"Saved to {statistics_path.relative_to(ROOT)}, "
        f"{combined_path.relative_to(ROOT)} and {figure_path.relative_to(ROOT)}"
    )

    baseline = select_samples(**BASELINE)
    by_project = samples_per_project(**BASELINE)
    by_response = subjects_by("response", **BASELINE)
    by_sex = subjects_by("sex", **BASELINE)
    baseline_path = OUTPUT_DIR / "baseline_samples.csv"
    counts_path = OUTPUT_DIR / "baseline_counts.csv"
    baseline.to_csv(baseline_path, index=False)
    pd.concat(
        [
            by_project.set_axis(["value", "count"], axis=1).assign(
                breakdown="samples per project"
            ),
            by_response.set_axis(["value", "count"], axis=1).assign(
                breakdown="subjects by response"
            ),
            by_sex.set_axis(["value", "count"], axis=1).assign(
                breakdown="subjects by sex"
            ),
        ]
    )[["breakdown", "value", "count"]].to_csv(counts_path, index=False)

    print("\nPart 4: melanoma PBMC samples at baseline (day 0) from miraclib patients")
    print(f"{len(baseline)} samples from {baseline['subject'].nunique()} subjects")
    print("\nSamples per project")
    print(by_project.to_string(index=False))
    print("\nSubjects by response")
    print(by_response.to_string(index=False))
    print("\nSubjects by sex")
    print(by_sex.to_string(index=False))

    mean, n_samples = mean_count(
        "b_cell", condition="melanoma", sex="M", response="yes", time=0
    )
    print(
        "\nAverage B cell count, melanoma male responders at day 0 "
        f"(all sample types and treatments): {mean:.2f} ({n_samples} samples)"
    )
    print(
        f"Saved to {baseline_path.relative_to(ROOT)} and {counts_path.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    main()
