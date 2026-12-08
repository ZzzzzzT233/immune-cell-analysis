# Immune cell populations in the miraclib trial

## Summary

Loblaw Bio is testing a drug, **miraclib**. Some patients improve on it
(responders) and some do not (non-responders). Each patient gave blood
samples, and five kinds of immune cells were counted in every sample.

**Question:** is the mix of immune cells different in patients who respond?

**Answer:** not in this data. Among melanoma patients treated with miraclib,
no cell type is significantly more or less common in responders. The largest
gap is under one percentage point. CD4 T cells show a faint hint worth
checking in future data, but it is not a finding.

## How to run

Works in GitHub Codespaces as is. Needs Python 3.11 or newer (Codespaces has
3.12). Run in this order:

```bash
make setup
```

```bash
make pipeline
```

```bash
make dashboard
```

| Command | What it does |
|---|---|
| `make setup` | Installs the required libraries. |
| `make pipeline` | Builds the database `cell_count.db` from `cell-count.csv`, runs the analysis, prints the results and saves them in `outputs/`. |
| `make dashboard` | Starts the interactive dashboard on port 8501. |

## Dashboard

**Live dashboard: <https://immune-cell-analysis-tong.streamlit.app/>**

No setup needed. The free host puts the app to sleep when it has not been
visited for a while; if a wake-up screen appears, click the button and wait
about a minute.

To run the same dashboard yourself, after `make dashboard`:

- **Codespaces:** click **Open in Browser** in the notification, or the
  globe icon next to port 8501 in the **Ports** tab.
- **Local:** <http://localhost:8501>

It has one tab per question: cell frequencies, responders vs non-responders,
and baseline samples.

## Terms

| Term | Meaning |
|---|---|
| Subject | One person in the trial. |
| Sample | One blood draw. Each person was sampled on day 0 (before treatment), day 7 and day 14. |
| Cell population | One kind of immune cell: B cells, CD4 T cells, CD8 T cells, NK cells, monocytes. |
| PBMC / WB | Two ways of preparing a blood sample (selected white blood cells / whole blood). |
| Relative frequency | The share of a sample made up by one cell type, in percent. |

## Results

### Part 1: database

`load_data.py` loads the 10,500 rows of the CSV into three linked tables:
3,500 subjects, 10,500 samples and 52,500 cell counts.

### Part 2: relative frequencies

Samples contain different numbers of cells, so raw counts cannot be compared
directly. Each count is converted to a share of its sample: a sample with
10 B cells out of 100 cells in total has 10% B cells.

The table has 52,500 rows (10,500 samples × 5 cell types) with the columns
`sample`, `total_count`, `population`, `count`, `percentage`. Saved as
`outputs/frequency_table.csv`.

### Part 3: responders vs non-responders

Group: melanoma, treated with miraclib, PBMC samples. 656 people
(331 responders, 325 non-responders), 1,968 samples.

**No cell type differs significantly on any day.** The closest result on
each day:

| Day | Cell type | Median, responders | Median, non-responders | Difference | p | q |
|----:|---|--:|--:|--:|--:|--:|
| 0  | Monocytes   | 19.61% | 20.29% | −0.68 | 0.211 | 0.53 |
| 7  | CD4 T cells | 30.45% | 29.55% | +0.90 | 0.030 | 0.22 |
| 14 | B cells     | 9.11%  | 9.84%  | −0.73 | 0.014 | 0.22 |

- **Median:** the value of the person in the middle of the group.
- **p:** how often chance alone would produce a gap this large if the groups
  were really the same.
- **q:** p corrected for running many tests. A result is significant only
  when **q < 0.05**. The smallest q here is 0.22.

All 15 comparisons are in `outputs/response_statistics.csv`; the boxplots
are in `outputs/response_boxplots.png`.

### Part 4: baseline samples

Group: melanoma, PBMC, day 0, treated with miraclib. 656 samples from 656
people.

| Samples per project | | Subjects by response | | Subjects by sex | |
|---|--:|---|--:|---|--:|
| prj1 | 384 | Responders | 331 | Male | 344 |
| prj3 | 272 | Non-responders | 325 | Female | 312 |

prj2 has no samples in this group because all of its samples are whole
blood.

Average B cell count for melanoma male responders at day 0, all sample types
and treatments: **10206.15** (485 samples).

## How the comparison was done (Part 3)

1. **Percentages, not raw counts**, for the reason given in Part 2.
2. **Mann-Whitney U test.** It ranks everyone from lowest to highest and
   asks whether responders sit higher or lower in the ranking. A few extreme
   values cannot swing it, and it does not assume a bell-shaped
   distribution.
3. **Each day is tested separately.** Three samples from one person are not
   three independent pieces of evidence. Pooling all samples would count
   each person three times and overstate the certainty. Tested day by day,
   each person appears once per test; the code refuses to run otherwise.
4. **Correction for many tests.** 5 cell types × 3 days = 15 tests, and with
   that many, some will look unusual by luck. The Benjamini-Hochberg
   correction accounts for this and produces the q-values. Without it, the
   day 14 B cell result (p = 0.014) would be wrongly reported as a finding.

**Supplementary check, not the main analysis.** As a second look, each
person's three samples were averaged into one value and the groups compared
again (5 tests, same correction). The conclusion is unchanged: nothing is
significant, and CD4 T cells come closest (+0.39 points, p = 0.012,
q = 0.062). This check was added after the main analysis, and it mixes
samples from before and during treatment, so it says nothing about
predicting response in advance. Results:
`outputs/response_statistics_all_days.csv`.

**Limitations.** The five percentages always add up to 100, so they are not
independent of each other. Only day 0 can predict response; differences on
days 7 and 14 may be effects of the drug. Change over time within a person
is not modelled; a mixed-effects model would be the next step for that.

## Database design

```
subjects     one row per person      subject_id, project, condition, age, sex, treatment, response
   │
samples      one row per blood draw  sample_id, subject_id, sample_type, time_from_treatment_start
   │
cell_counts  one row per cell type   sample_id, population, count
             per blood draw
```

**Each fact is stored once.** The CSV repeats a person's age, sex and
response on every one of their samples. Here they are written once in
`subjects`, so the copies cannot disagree. If the CSV gives one person two
different values, loading stops with an error.

**Cell counts are rows, not columns.** The CSV has one column per cell type.
The database has one row per sample and cell type. A new cell type then adds
rows and changes nothing else: no redesign, no rewritten queries. The loader
treats every non-descriptive CSV column as a cell type, so it already
handles this.

**Checks built in.** Every sample must belong to an existing subject and
every count to an existing sample. Sex and response accept only their known
values, counts cannot be negative, and a sample cannot list a cell type
twice. Loading is all-or-nothing.

**Left out on purpose.** Projects, treatments and cell types have no tables
of their own. Each is only a name today, and a table holding nothing but a
name adds complexity without information.

### Scaling to hundreds of projects and thousands of samples

- **Volume.** 100,000 samples × 30 cell types is 3 million small rows, well
  within what SQLite handles. Indexes cover the columns the analyses search
  by.
- **New analyses.** A new question is a new query, not a new table. Any
  combination of project, condition, treatment, sample type, day, sex and
  response can be selected. Part 4 and the B cell question already use one
  query with two sets of conditions.
- **More detail.** When projects need a sponsor or treatments a dose, add a
  table and link it. That is an addition, not a redesign.
- **One choice to revisit.** Treatment and response are stored per subject,
  because each subject here has exactly one treatment. If a person could
  receive several, those fields should move to a table with one row per
  subject and study.
- **Many simultaneous users.** The same tables move to PostgreSQL unchanged.

## Code structure

```
load_data.py      Part 1: builds the database. Standard library only.
analysis.py       Parts 2-4: all calculations and the figure.
dashboard.py      Interactive dashboard. Displays results only.
streamlit_app.py  Start file for the live dashboard: builds the database if
                  the host has none, then runs dashboard.py.
Makefile          setup, pipeline, dashboard, test
tests/            Automated checks (make test)
```

- **Loading is separate from analysis**, and needs nothing beyond Python, so
  `python load_data.py` runs anywhere.
- **Every number is calculated in one place.** The dashboard does no
  calculating; it calls `analysis.py` and draws the result. The dashboard
  and `make pipeline` therefore cannot disagree.
- **SQL selects and counts; Python does the statistics**, using SciPy and
  statsmodels instead of hand-written formulas.
- **The dashboard shows only the groups the task asks about.** Switching
  between groups in Part 3 would invite hunting for one that looks
  significant.
- **Tests.** 56 checks. Some use small made-up data whose answers can be
  worked out by hand. Others recompute the real results directly from the
  CSV by a second route and require the two to match, including the B cell
  average.

## Use of AI

Developed with the help of an AI coding assistant (Claude). I directed the
design decisions, reviewed the code and results, and can explain every part
of the submission.
