import json
from pathlib import Path
from types import SimpleNamespace

from daily_pipeline import _validate_report, run_pipeline


def test_market_research_requires_at_least_one_signal(tmp_path):
    report = tmp_path / "trend_signals.json"
    report.write_text(json.dumps({"signals": []}), encoding="utf-8")
    ok, reason = _validate_report("market_research", report)
    assert not ok
    assert "no market signals" in reason


def test_zero_campaign_matches_are_not_an_error(tmp_path):
    report = tmp_path / "campaign_matches.json"
    report.write_text(json.dumps({"matches": []}), encoding="utf-8")
    ok, reason = _validate_report("product_matching", report)
    assert ok
    assert reason == "ok"


def test_verification_count_must_match_shortlist(tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "campaign_matches.json").write_text(
        json.dumps({"matches": [{"product_url": "https://oddlysane.org/product/a"}]}),
        encoding="utf-8",
    )
    verification = reports / "campaign_verification.json"
    verification.write_text(json.dumps({"checked_count": 0}), encoding="utf-8")
    ok, reason = _validate_report("live_verification", verification)
    assert not ok
    assert "does not match" in reason


def test_pipeline_stops_after_failed_step_and_writes_summary(tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    calls = []

    def fake_runner(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(returncode=1, stdout="", stderr="network failure")

    steps = [
        ("catalogue_crawl", ["python", "main.py"], "discovery.json"),
        ("market_research", ["python", "-m", "research.trend_research"], "trend_signals.json"),
    ]
    result = run_pipeline(root=tmp_path, steps=steps, runner=fake_runner, clock=lambda: 10)
    assert result == 1
    assert len(calls) == 1
    assert calls[0][1]["env"]["PYTHONIOENCODING"] == "utf-8"
    summary = json.loads((reports / "daily_pipeline.json").read_text(encoding="utf-8"))
    assert summary["status"] == "stopped"
    assert summary["steps"][0]["status"] == "failed"
    assert summary["email_sent"] is False
    assert summary["facebook_published"] is False


def test_pipeline_rejects_stale_output_report(tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    output = reports / "discovery.json"
    output.write_text(json.dumps({"sitemaps": ["https://example.com/sitemap.xml"]}), encoding="utf-8")

    def fake_runner(command, **kwargs):
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    result = run_pipeline(
        root=tmp_path,
        steps=[("catalogue_crawl", ["python", "main.py"], "discovery.json")],
        runner=fake_runner,
        clock=lambda: 10**30,
    )
    assert result == 1
    summary = json.loads((reports / "daily_pipeline.json").read_text(encoding="utf-8"))
    assert "fresh report" in summary["steps"][0]["error"]


def test_pipeline_accepts_fresh_valid_phase_report(tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    captured = {}

    def fake_runner(command, **kwargs):
        captured.update(kwargs)
        (reports / "discovery.json").write_text(
            json.dumps({"sitemaps": ["https://example.com/sitemap.xml"]}),
            encoding="utf-8",
        )
        return SimpleNamespace(returncode=0, stdout="crawl complete", stderr="")

    result = run_pipeline(
        root=tmp_path,
        steps=[("catalogue_crawl", ["python", "main.py"], "discovery.json")],
        runner=fake_runner,
        clock=lambda: 1,
    )
    assert result == 0
    assert captured["env"]["PYTHONIOENCODING"] == "utf-8"
    summary = json.loads((reports / "daily_pipeline.json").read_text(encoding="utf-8"))
    assert summary["status"] == "completed"
    assert summary["steps_completed"] == 1
