"""Interactive dashboard for the cell-count analysis (Parts 2-4).

Usage:
    make pipeline     # builds cell_count.db
    make dashboard    # or: streamlit run dashboard.py

Every number shown is computed by analysis.py from the database that the
pipeline created.

Design: a product-style dashboard. A coloured header carries the title and
the dataset's key figures; each block of results sits on its own white card.
Indigo is the interface accent. In the charts, blue always means responders
and orange always means non-responders.
"""

import html

import plotly.express as px
import streamlit as st

import analysis

DB = analysis.DB_PATH
INK = "#1a1f36"
MUTED = "#697386"
ACCENT = "#4f46e5"
FONT = "Inter, Source Sans, sans-serif"

POPULATION_LABELS = {
    "b_cell": "B cells",
    "cd4_t_cell": "CD4 T cells",
    "cd8_t_cell": "CD8 T cells",
    "nk_cell": "NK cells",
    "monocyte": "Monocytes",
}

STYLE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, .stApp, .stApp p, .stApp label, .stApp input, .stApp button, .stApp li,
.stApp h1, .stApp h2, .stApp h3 { font-family: 'Inter', 'Source Sans', sans-serif; }
.stApp { font-variant-numeric: tabular-nums; }
.block-container { max-width: 1280px; padding-top: 4.2rem; padding-bottom: 5rem; }

/* Header band */
.hero { border-radius: 22px; padding: 2.4rem 2.6rem 5.4rem; color: #ffffff;
        background:
          radial-gradient(900px 300px at 85% -20%, rgba(255,255,255,0.22), transparent 60%),
          radial-gradient(600px 260px at 10% 120%, rgba(56,189,248,0.35), transparent 60%),
          linear-gradient(120deg, #3730a3 0%, #4f46e5 48%, #2f7fe6 100%); }
.hero .badge { display: inline-block; background: rgba(255,255,255,0.16); color: #ffffff;
               border: 1px solid rgba(255,255,255,0.28); border-radius: 999px;
               padding: 0.2rem 0.8rem; font-size: 0.8rem; font-weight: 600; margin-bottom: 0.9rem; }
.hero h1 { color: #ffffff; font-size: 2.3rem; font-weight: 700; letter-spacing: -0.025em;
           line-height: 1.15; margin: 0 0 0.6rem 0; padding: 0; }
.hero p { color: rgba(255,255,255,0.88); font-size: 1.06rem; line-height: 1.55; margin: 0; max-width: 64ch; }

/* Key figures overlap the bottom of the header */
.st-key-kpis { margin: -3.6rem 1.4rem 0.6rem; position: relative; z-index: 2; width: auto; }
[data-testid="stMetric"] { background: #ffffff; border-radius: 16px; padding: 1.05rem 1.25rem;
    border: 1px solid #e7eaf3;
    box-shadow: 0 1px 2px rgba(26,31,54,0.05), 0 10px 28px rgba(26,31,54,0.09); }
[data-testid="stMetricLabel"] p { color: #697386; font-size: 0.9rem; font-weight: 500; }
[data-testid="stMetricLabel"] span[data-testid="stIconMaterial"] { color: #4f46e5; }
[data-testid="stMetricValue"] { font-size: 2rem; font-weight: 700; letter-spacing: -0.02em; color: #1a1f36; }

/* Tabs as pills */
div[data-baseweb="tab-list"] { gap: 0.4rem; background: #e9ecf7; border-radius: 14px;
                               padding: 0.35rem; width: fit-content; margin-top: 0.8rem; }
div[data-baseweb="tab-highlight"], div[data-baseweb="tab-border"] { display: none; }
button[data-baseweb="tab"] { border-radius: 10px; padding: 0.5rem 1.1rem; height: auto; }
button[data-baseweb="tab"] p { font-size: 0.98rem; font-weight: 600; color: #4b5574; }
button[data-baseweb="tab"][aria-selected="true"] { background: #ffffff;
    box-shadow: 0 1px 2px rgba(26,31,54,0.08), 0 4px 12px rgba(26,31,54,0.08); }
button[data-baseweb="tab"][aria-selected="true"] p { color: #4f46e5; }

.stApp h3 { font-size: 1.5rem; font-weight: 700; letter-spacing: -0.02em; padding: 1.3rem 0 0.15rem; }

/* Cards */
[class*="st-key-card_"] { background: #ffffff; border-radius: 16px; padding: 1.2rem 1.4rem 1.3rem;
    border: 1px solid #e7eaf3;
    box-shadow: 0 1px 2px rgba(26,31,54,0.04), 0 8px 24px rgba(26,31,54,0.06); }
[class*="st-key-card_filters"] { padding-bottom: 1.4rem; }
.card-title { font-weight: 650; font-size: 1.02rem; color: #1a1f36; margin: 0 0 0.2rem 0; }
.card-note { color: #697386; font-size: 0.9rem; margin: 0; }

/* Verdict banner */
.verdict { border-radius: 16px; padding: 1.3rem 1.5rem; display: flex; gap: 1rem; align-items: flex-start;
           background: linear-gradient(120deg, #eef2ff 0%, #e8f1fe 100%); border: 1px solid #d5dcfb; }
.verdict.found { background: linear-gradient(120deg, #e6f6ef 0%, #e8f6fb 100%); border-color: #bfe6d3; }
.verdict .icon { flex: none; width: 44px; height: 44px; border-radius: 12px; background: #4f46e5;
                 color: #ffffff; display: grid; place-items: center; font-size: 1.3rem; font-weight: 700; }
.verdict.found .icon { background: #0e9f6e; }
.verdict .headline { font-size: 1.3rem; font-weight: 700; letter-spacing: -0.015em; color: #1a1f36; margin: 0; }
.verdict .detail { color: #4b5574; margin: 0.3rem 0 0 0; font-size: 0.98rem; line-height: 1.5; }

/* One card per sampling day */
.day { border-top: 4px solid #4f46e5; margin: -1.2rem -1.4rem 0; padding: 1.1rem 1.4rem 0;
       border-radius: 16px 16px 0 0; }
.day.d7 { border-top-color: #2f7fe6; } .day.d14 { border-top-color: #0ea5e9; }
.day .when { font-size: 1.25rem; font-weight: 700; letter-spacing: -0.015em; color: #1a1f36; margin: 0; }
.day .phase { color: #697386; font-size: 0.88rem; margin: 0.05rem 0 0.8rem; }
.day .closest { color: #4b5574; font-size: 0.93rem; margin: 0.7rem 0 0; line-height: 1.45; }
.day .closest b { color: #1a1f36; }
.pill { display: inline-block; border-radius: 999px; padding: 0.22rem 0.75rem; font-size: 0.82rem; font-weight: 600; }
.pill.group { background: #e6e8fd; color: #3730a3; }
.cohort { display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; }
.cohort > span:first-child { color: #697386; font-size: 0.9rem; margin-right: 0.3rem; }
.pill.no { background: #eef0f6; color: #4b5574; }
.pill.yes { background: #d9f5e7; color: #06704c; }

/* Highlighted answer card */
.st-key-card_bcells { background: linear-gradient(120deg, #4338ca 0%, #4f46e5 55%, #2f7fe6 100%); border: none; }
.st-key-card_bcells p { color: rgba(255,255,255,0.9); }
.st-key-card_bcells .big { color: #ffffff; font-size: 2.4rem; font-weight: 700; letter-spacing: -0.02em;
                           margin: 0.1rem 0 0.2rem; line-height: 1.1; }
.st-key-card_bcells .card-title { color: #ffffff; }
</style>
"""


def label(population):
    return POPULATION_LABELS.get(population, population.replace("_", " "))


def style(figure, height):
    """Apply one look to every chart."""
    figure.update_layout(
        height=height,
        font={"family": FONT, "size": 13, "color": INK},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin={"l": 10, "r": 10, "t": 30, "b": 10},
        hoverlabel={"bgcolor": "#ffffff", "font_size": 13, "font_family": FONT},
    )
    figure.update_xaxes(showgrid=False, linecolor="#cfd5e3", tickfont_color=MUTED)
    figure.update_yaxes(gridcolor="#eceff6", zeroline=False, tickfont_color=MUTED)
    return figure


def show(figure):
    st.plotly_chart(figure, width="stretch", config={"displayModeBar": False})


def card_title(title, note=None):
    note_html = f'<p class="card-note">{note}</p>' if note else ""
    st.html(f'<p class="card-title">{title}</p>{note_html}')


st.set_page_config(
    page_title="Immune cell populations in the miraclib trial", layout="wide"
)
st.html(STYLE)
st.html(
    '<div class="hero"><span class="badge">Loblaw Bio clinical trial</span>'
    "<h1>Immune cell populations in the miraclib trial</h1>"
    "<p>How common each immune cell population is in every blood sample, whether that "
    "differs between patients who respond to treatment and those who do not, and who is "
    "in the baseline samples.</p></div>"
)

if not DB.exists():
    st.error(
        f"Database {DB.name} not found. Run `make pipeline` first, then reload this page."
    )
    st.stop()

# Cached results are keyed on the database's modification time, so they
# refresh when the pipeline is run again.
VERSION = DB.stat().st_mtime


@st.cache_data
def load_frequencies(version):
    return analysis.frequency_table(DB)


@st.cache_data
def load_all_samples(version):
    return analysis.select_samples(DB)


@st.cache_data
def load_response(version):
    cohort = analysis.response_frequencies(DB)
    statistics = analysis.compare_responders(cohort)
    combined = analysis.compare_responders(analysis.subject_means(cohort))
    return cohort, statistics, combined


@st.cache_data
def load_subset(version, **filters):
    return (
        analysis.select_samples(DB, **filters),
        analysis.samples_per_project(DB, **filters),
        analysis.subjects_by("response", DB, **filters),
        analysis.subjects_by("sex", DB, **filters),
    )


def statistics_table(statistics):
    """Show a statistics table with readable names."""
    st.dataframe(
        statistics.assign(population=statistics["population"].map(label)),
        hide_index=True,
        width="stretch",
        column_order=[
            "time_from_treatment_start",
            "population",
            "n_responders",
            "n_non_responders",
            "median_responders",
            "median_non_responders",
            "median_difference",
            "prob_responder_higher",
            "p_value",
            "p_adjusted",
            "significant",
        ],
        column_config={
            "time_from_treatment_start": st.column_config.Column("Day", width="small"),
            "population": "Population",
            "n_responders": st.column_config.NumberColumn(
                "Responders", help="Number of responders in this test."
            ),
            "n_non_responders": st.column_config.NumberColumn(
                "Non-responders", help="Number of non-responders in this test."
            ),
            "median_responders": st.column_config.NumberColumn(
                "Median, resp.",
                format="%.2f%%",
                help="Median percentage among responders.",
            ),
            "median_non_responders": st.column_config.NumberColumn(
                "Median, non-resp.",
                format="%.2f%%",
                help="Median percentage among non-responders.",
            ),
            "median_difference": st.column_config.NumberColumn(
                "Difference",
                format="%+.2f",
                help="Responder median minus non-responder median, in percentage points.",
            ),
            "prob_responder_higher": st.column_config.NumberColumn(
                "P(resp. higher)",
                format="%.3f",
                help="Chance that a random responder has a higher percentage than a "
                "random non-responder. 0.5 means no difference.",
            ),
            "p_value": st.column_config.NumberColumn(
                "p-value", format="%.4f", help="Two-sided Mann-Whitney U test."
            ),
            "p_adjusted": st.column_config.NumberColumn(
                "q-value",
                format="%.4f",
                help="p-value after Benjamini-Hochberg correction over all tests in this table.",
            ),
            "significant": st.column_config.CheckboxColumn(
                "Significant", help=f"q-value below {analysis.ALPHA}."
            ),
        },
    )


def count_bars(counts, category, value, colors=None):
    """Horizontal bars with the count written at the end of each bar."""
    figure = px.bar(counts, y=category, x=value, text=value, orientation="h")
    bar_colors = (
        [colors.get(name, ACCENT) for name in counts[category]] if colors else ACCENT
    )
    figure.update_traces(
        marker_color=bar_colors,
        marker_cornerradius=6,
        textposition="outside",
        cliponaxis=False,
        textfont={"size": 15, "color": INK, "family": FONT},
        hovertemplate="%{y}: %{x}<extra></extra>",
        width=0.56,
    )
    style(figure, 60 + 50 * len(counts))
    figure.update_layout(
        xaxis_title=None,
        yaxis_title=None,
        yaxis_type="category",
        margin={"t": 6, "r": 50},
    )
    figure.update_xaxes(visible=False, rangemode="tozero")
    figure.update_yaxes(
        showgrid=False,
        autorange="reversed",
        tickfont={"size": 14, "color": INK},
        ticksuffix="  ",
    )
    show(figure)


def day_card(time, rows):
    """What happened on one sampling day."""
    phase = "Before treatment" if time == 0 else "On treatment"
    head = f'<div class="day d{time}"><p class="when">Day {time}</p><p class="phase">{phase}</p>'
    tested = rows.dropna(subset=["p_adjusted"])
    if tested.empty:
        st.html(head + '<span class="pill no">Not enough samples to test</span></div>')
        return
    hits = tested[tested["significant"]]
    if hits.empty:
        best = tested.loc[tested["p_adjusted"].idxmin()]
        st.html(
            head + '<span class="pill no">No significant difference</span>'
            f'<p class="closest">Closest: <b>{label(best["population"])}</b>, '
            f"{best['median_difference']:+.2f} points in responders "
            f"(q = {best['p_adjusted']:.2f})</p></div>"
        )
    else:
        lines = "".join(
            f'<p class="closest"><b>{label(row.population)}</b> '
            f"{'higher' if row.median_difference > 0 else 'lower'} in responders: "
            f"{row.median_difference:+.2f} points (q = {row.p_adjusted:.3f})</p>"
            for row in hits.itertuples()
        )
        st.html(
            head + f'<span class="pill yes">{len(hits)} significant</span>{lines}</div>'
        )


frequencies = load_frequencies(VERSION)
populations = sorted(frequencies["population"].unique())
all_samples = load_all_samples(VERSION)

with st.container(key="kpis"):
    figures = st.columns(4)
    figures[0].metric(":material/water_drop: Samples", f"{len(all_samples):,}")
    figures[1].metric(
        ":material/group: Subjects", f"{all_samples['subject'].nunique():,}"
    )
    figures[2].metric(
        ":material/folder_open: Projects", all_samples["project"].nunique()
    )
    figures[3].metric(":material/bubble_chart: Cell populations", len(populations))

frequency_tab, response_tab, subset_tab = st.tabs(
    [
        ":material/table_chart: Cell frequencies",
        ":material/compare_arrows: Responders vs non-responders",
        ":material/group: Baseline samples",
    ]
)

# ---------------------------------------------------------------------------
# Part 2
# ---------------------------------------------------------------------------
with frequency_tab:
    st.subheader("How common is each cell population in each sample?")
    st.caption(
        "Part 2. total_count is the sum of the five populations in a sample; "
        "percentage is count divided by total_count, times 100."
    )

    with st.container(key="card_filters_frequency"):
        left, right = st.columns([1, 2])
        sample_query = left.text_input(
            "Search by sample ID",
            placeholder="Type an ID, then press Enter",
            icon=":material/search:",
            help="Filters the table and the chart below. Part of an ID is enough: "
            "0001 finds every sample whose ID contains 0001.",
        ).strip()
        chosen = right.multiselect(
            "Populations shown",
            populations,
            default=populations,
            format_func=label,
        )

    table = frequencies[frequencies["population"].isin(chosen)]
    if sample_query:
        table = table[
            table["sample"].str.contains(sample_query, case=False, regex=False)
        ]

    table_column, chart_column = st.columns([3, 2], gap="medium")
    with table_column.container(key="card_table"):
        n_samples = table["sample"].nunique()
        card_title(
            "Frequency table",
            (f'Matching "{html.escape(sample_query)}": ' if sample_query else "")
            + f"{len(table):,} rows from {n_samples:,} sample{'' if n_samples == 1 else 's'}",
        )
        st.dataframe(
            table,
            hide_index=True,
            width="stretch",
            height=410 if len(table) > 10 else "auto",
            column_config={
                "total_count": st.column_config.NumberColumn(format="%d"),
                "count": st.column_config.NumberColumn(format="%d"),
                "percentage": st.column_config.ProgressColumn(
                    format="%.2f%%", min_value=0, max_value=100
                ),
            },
        )
        st.download_button(
            "Download table as CSV",
            table.to_csv(index=False),
            file_name="frequency_table.csv",
            mime="text/csv",
            icon=":material/download:",
        )
    with chart_column.container(key="card_spread"):
        plot_table = table.assign(Population=table["population"].map(label))
        population_order = {"Population": [label(name) for name in populations]}
        if table.empty:
            card_title("Spread across the samples shown")
            st.info("No sample matches. Clear the search box or select a population.")
        elif n_samples == 1:
            # One sample has one value per population, so a box plot would
            # collapse to a line. Show the sample's composition instead.
            card_title(
                f"Composition of {html.escape(table['sample'].iloc[0])}",
                "Share of each population in this sample",
            )
            figure = px.bar(
                plot_table,
                y="Population",
                x="percentage",
                orientation="h",
                text="percentage",
                category_orders=population_order,
            )
            figure.update_traces(
                marker_color=ACCENT,
                marker_cornerradius=6,
                texttemplate="%{x:.2f}%",
                textposition="outside",
                cliponaxis=False,
                textfont={"size": 14, "color": INK, "family": FONT},
                hovertemplate="%{y}: %{x:.2f}%<extra></extra>",
                width=0.56,
            )
            style(figure, 452)
            figure.update_layout(yaxis_title=None, margin={"t": 6, "r": 70})
            figure.update_xaxes(visible=False, rangemode="tozero")
            figure.update_yaxes(showgrid=False, tickfont={"size": 14, "color": INK})
            show(figure)
        else:
            card_title("Spread across the samples shown", "Median, quartiles and range")
            figure = px.box(
                plot_table,
                y="Population",
                x="percentage",
                points=False,
                orientation="h",
                category_orders=population_order,
            )
            figure.update_traces(
                marker_color=ACCENT, line_width=1.6, fillcolor="#c7d2fe"
            )
            style(figure, 452)
            figure.update_layout(
                yaxis_title=None, xaxis_title="Relative frequency (%)", margin={"t": 6}
            )
            figure.update_xaxes(showgrid=True, gridcolor="#eceff6")
            figure.update_yaxes(showgrid=False, tickfont={"size": 14, "color": INK})
            show(figure)

# ---------------------------------------------------------------------------
# Part 3
# ---------------------------------------------------------------------------
with response_tab:
    st.subheader("Do responders and non-responders differ?")
    st.caption(
        "Part 3. Compares how common each population is in patients who responded to "
        "treatment and in those who did not."
    )

    # The task asks about one group only, so the group is fixed. Offering other
    # groups would invite searching through them for a small p-value.
    st.html(
        '<div class="cohort"><span>Group analysed</span>'
        '<span class="pill group">Melanoma</span>'
        '<span class="pill group">Treated with miraclib</span>'
        '<span class="pill group">PBMC samples</span></div>'
    )

    cohort, statistics, combined = load_response(VERSION)

    if cohort.empty:
        st.info(
            "The database has no melanoma PBMC samples from miraclib-treated patients."
        )
    else:
        subjects = cohort.drop_duplicates("subject")["response"].value_counts()
        hits = statistics[statistics["significant"]]
        largest = statistics["median_difference"].abs().max()
        group = (
            f"{cohort['subject'].nunique():,} subjects "
            f"({subjects.get('yes', 0)} responders, {subjects.get('no', 0)} non-responders), "
            f"{cohort['sample'].nunique():,} samples."
        )
        if hits.empty:
            st.html(
                '<div class="verdict"><div class="icon">=</div><div>'
                '<p class="headline">No cell population differs significantly on any day.</p>'
                f'<p class="detail">{group} The largest gap between the two groups\' medians '
                f"is {largest:.2f} percentage points.</p></div></div>"
            )
        else:
            st.html(
                '<div class="verdict found"><div class="icon">&ne;</div><div>'
                f'<p class="headline">{len(hits)} significant '
                f"difference{'s' if len(hits) > 1 else ''} between responders and "
                f'non-responders.</p><p class="detail">{group} The largest gap between the '
                f"two groups' medians is {largest:.2f} percentage points.</p></div></div>"
            )
        days = sorted(statistics["time_from_treatment_start"].unique())
        for column, day in zip(st.columns(len(days), gap="medium"), days):
            with column.container(key=f"card_day_{day}"):
                day_card(
                    day, statistics[statistics["time_from_treatment_start"] == day]
                )

        plot_data = cohort.assign(
            Response=cohort["response"].map(analysis.RESPONSE_LABELS),
            Day=cohort["time_from_treatment_start"].astype(str),
            Population=cohort["population"].map(label),
        )
        figure = px.box(
            plot_data,
            x="Day",
            y="percentage",
            color="Response",
            facet_col="Population",
            facet_col_spacing=0.04,
            points="outliers",
            category_orders={
                "Day": [str(day) for day in days],
                "Response": list(analysis.RESPONSE_COLORS),
                "Population": sorted(plot_data["Population"].unique()),
            },
            color_discrete_map=analysis.RESPONSE_COLORS,
            labels={"percentage": "Relative frequency (%)", "Day": "Day"},
        )
        figure.for_each_annotation(
            lambda a: a.update(
                text=f"<b>{a.text.split('=')[-1]}</b>", font_size=14, font_color=INK
            )
        )
        figure.update_yaxes(matches=None, showticklabels=True)
        figure.update_traces(marker_size=3, line_width=1.5)
        style(figure, 500)
        figure.update_layout(
            boxmode="group",
            boxgap=0.25,
            boxgroupgap=0.2,
            legend={
                "orientation": "h",
                "y": 1.17,
                "x": 0,
                "title": None,
                "font_size": 14,
            },
            margin={"t": 80},
        )
        with st.container(key="card_figure"):
            card_title(
                "Relative frequency of each population, by day and response",
                "Hover a box for its median and quartiles. Dots are outliers.",
            )
            show(figure)

        with st.container(key="card_statistics"):
            card_title(
                "Statistics, each day tested separately",
                "Two-sided Mann-Whitney U with Benjamini-Hochberg correction. "
                "Hover a column name for what it means.",
            )
            statistics_table(statistics)

        with st.container(key="card_supplementary"):
            card_title("Supplementary check: all days combined (mean per subject)")
            st.markdown(
                "This is a supplementary check, not the main analysis. Each subject's "
                "samples are averaged into one value, then the two groups are compared. "
                "It asks whether the conclusion changes when all days are used at once. "
                "The average mixes samples taken before and after treatment started, so "
                "it says nothing about predicting response before treatment."
            )
            for line in analysis.describe_findings(combined):
                st.markdown(f"- {line}")
            statistics_table(combined)

        with st.container(key="card_method"):
            card_title("How the comparison is done")
            st.markdown(
                "- **Data**: the percentages from the Part 2 table.\n"
                "- **Test**: two-sided Mann-Whitney U. It compares the two groups by "
                "rank, so it does not assume a bell-shaped distribution and is not "
                "driven by a few extreme values.\n"
                "- **One patient, one value per test**: every patient was sampled on "
                "several days, and samples of the same patient are not independent. "
                "Each day is therefore tested on its own.\n"
                "- **Multiple testing**: p-values are corrected with the "
                f"Benjamini-Hochberg procedure; a result is significant when q < "
                f"{analysis.ALPHA}.\n"
                "- **Effect size**: the difference of the medians, and the chance that "
                "a random responder is higher than a random non-responder."
            )

# ---------------------------------------------------------------------------
# Part 4
# ---------------------------------------------------------------------------
with subset_tab:
    st.subheader("Who is in the baseline samples?")
    st.caption(
        "Part 4. Melanoma PBMC samples taken at baseline (day 0) from patients "
        "treated with miraclib."
    )
    st.html(
        '<div class="cohort"><span>Group shown</span>'
        '<span class="pill group">Melanoma</span>'
        '<span class="pill group">Treated with miraclib</span>'
        '<span class="pill group">PBMC samples</span>'
        '<span class="pill group">Day 0 (baseline)</span></div>'
    )

    samples, by_project, by_response, by_sex = load_subset(VERSION, **analysis.BASELINE)
    mean_b, n_b = analysis.mean_count(
        "b_cell", DB, condition="melanoma", sex="M", response="yes", time=0
    )

    totals = st.columns([1, 1, 2], gap="medium")
    totals[0].metric(":material/water_drop: Baseline samples", f"{len(samples):,}")
    totals[1].metric(
        ":material/group: Baseline subjects", f"{samples['subject'].nunique():,}"
    )
    with totals[2].container(key="card_bcells"):
        st.html(
            '<p class="card-title">Average B cell count</p>'
            f'<p class="big">{mean_b:.2f}</p>'
            f"<p>Melanoma male responders at day 0, all sample types and treatments "
            f"({n_b} samples).</p>"
        )

    if samples.empty:
        st.info(
            "The database has no baseline melanoma PBMC samples from miraclib-treated patients."
        )
    else:
        charts = st.columns(3, gap="medium")
        with charts[0].container(key="card_count_project"):
            card_title("Samples per project")
            count_bars(by_project, "project", "n_samples")
        with charts[1].container(key="card_count_response"):
            card_title("Subjects by response")
            labelled = by_response.assign(
                response=by_response["response"]
                .map(analysis.RESPONSE_LABELS)
                .fillna("Not recorded")
            )
            count_bars(
                labelled, "response", "n_subjects", colors=analysis.RESPONSE_COLORS
            )
        with charts[2].container(key="card_count_sex"):
            card_title("Subjects by sex")
            labelled = by_sex.assign(
                sex=by_sex["sex"].map({"M": "Male", "F": "Female"})
            )
            count_bars(labelled, "sex", "n_subjects")

        with st.container(key="card_samples"):
            card_title("Baseline samples")
            st.dataframe(samples, hide_index=True, width="stretch", height=300)
            st.download_button(
                "Download baseline samples as CSV",
                samples.to_csv(index=False),
                file_name="baseline_samples.csv",
                mime="text/csv",
                icon=":material/download:",
            )
