"""The dashboard runs end to end on the real data and shows the key results."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import analysis

DASHBOARD = str(Path(__file__).resolve().parent.parent / "dashboard.py")


@pytest.fixture
def app(real_db, monkeypatch):
    monkeypatch.setattr(analysis, "DB_PATH", real_db)
    return AppTest.from_file(DASHBOARD, default_timeout=60).run()


def text_of(app):
    html = [element.proto.body for element in app.get("html")]
    return " ".join(
        [*(element.value for element in [*app.markdown, *app.caption]), *html]
    )


def test_dashboard_runs_without_errors(app):
    assert not app.exception
    assert not app.error


def test_dashboard_shows_the_headline_numbers(app):
    metrics = {metric.label.split(": ")[-1]: metric.value for metric in app.metric}
    assert metrics["Samples"] == "10,500"  # whole dataset
    assert metrics["Subjects"] == "3,500"
    assert metrics["Baseline samples"] == "656"  # Part 4 baseline subset
    assert metrics["Baseline subjects"] == "656"
    assert "656 subjects (331 responders, 325 non-responders)" in text_of(app)  # Part 3


def test_dashboard_labels_the_combined_analysis_as_supplementary(app):
    assert "supplementary check, not the main analysis" in text_of(app)


def test_dashboard_shows_only_the_groups_the_task_asks_about(app):
    # Parts 3 and 4 are fixed to the groups named in the task: no group filters.
    assert not app.selectbox
    assert "Treated with miraclib" in text_of(app)
    assert "Day 0 (baseline)" in text_of(app)


def test_dashboard_explains_a_missing_database(tmp_path, monkeypatch):
    monkeypatch.setattr(analysis, "DB_PATH", tmp_path / "missing.db")
    app = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert any("make pipeline" in error.value for error in app.error)


def test_hosted_entry_point_builds_a_missing_database(tmp_path, monkeypatch):
    database = tmp_path / "hosted.db"
    monkeypatch.setattr(analysis, "DB_PATH", database)
    entry = str(Path(DASHBOARD).with_name("streamlit_app.py"))
    app = AppTest.from_file(entry, default_timeout=120).run()
    assert not app.exception
    assert not app.error
    assert database.exists()
    assert "656 subjects (331 responders, 325 non-responders)" in text_of(app)


def test_hosted_entry_point_survives_visitors_arriving_together(tmp_path, monkeypatch):
    # The host opens the page for a health check and for the visitor at once.
    database = tmp_path / "hosted.db"
    monkeypatch.setattr(analysis, "DB_PATH", database)
    entry = str(Path(DASHBOARD).with_name("streamlit_app.py"))
    apps = [AppTest.from_file(entry, default_timeout=120) for _ in range(4)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda app: app.run(), apps))
    for app in results:
        assert not app.exception
    assert not list(tmp_path.glob("*.building"))
