"""Run the OddlySane daily preparation workflow in a safe, ordered sequence.

This orchestrator refreshes local reports only. It does not send email, generate
images, or publish to Facebook. A failed or incomplete phase stops the run.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPORTS = ROOT / "reports"

STEPS = [
    ("catalogue_crawl", [sys.executable, "main.py"], "discovery.json"),
    ("market_research", [sys.executable, "-m", "research.trend_research"], "trend_signals.json"),
    ("product_matching", [sys.executable, "campaign_matcher.py"], "campaign_matches.json"),
    ("live_verification", [sys.executable, "campaign_verifier.py"], "campaign_verification.json"),
    ("campaign_drafting", [sys.executable, "campaign_drafter.py"], "campaign_drafts.json"),
]


def _validate_report(step_name, report_path, reports_dir=None):
    """Validate phase-specific output; zero matches are valid, zero signals are not."""
    reports_dir = Path(reports_dir) if reports_dir is not None else Path(report_path).parent
    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, f"report missing or invalid JSON: {exc}"

    if step_name == "catalogue_crawl" and not data.get("sitemaps"):
        return False, "no accessible sitemap was discovered"
    if step_name == "market_research" and not data.get("signals"):
        return False, "no market signals were collected"
    if step_name == "live_verification":
        expected = None
        matches_path = reports_dir / "campaign_matches.json"
        try:
            expected = len(json.loads(matches_path.read_text(encoding="utf-8")).get("matches", []))
        except (OSError, json.JSONDecodeError) as exc:
            return False, f"cannot validate match count: {exc}"
        if data.get("checked_count") != expected:
            return False, "verification count does not match the current shortlist"
    return True, "ok"


def run_pipeline(root=ROOT, steps=STEPS, runner=subprocess.run, clock=time.time_ns):
    """Execute each phase and write a run summary. Injectable dependencies support tests."""
    root = Path(root)
    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    started = datetime.now().astimezone().isoformat()
    results = []
    success = True

    # Child scripts may print symbols such as ₹. Force UTF-8 for their console
    # streams so Windows' legacy cp1252 console encoding cannot abort a phase.
    child_env = os.environ.copy()
    child_env["PYTHONIOENCODING"] = "utf-8"

    for name, command, output_name in steps:
        output_path = reports / output_name
        previous_mtime = output_path.stat().st_mtime_ns if output_path.exists() else 0
        clock()
        print(f"\n=== {name.replace('_', ' ').title()} ===", flush=True)
        try:
            completed = runner(
                command,
                cwd=str(root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=900,
                env=child_env,
            )
            stdout = completed.stdout or ""
            stderr = completed.stderr or ""
            if stdout:
                print(stdout, end="" if stdout.endswith("\n") else "\n", flush=True)
            if stderr:
                print(stderr, end="" if stderr.endswith("\n") else "\n", file=sys.stderr, flush=True)
            if completed.returncode != 0:
                raise RuntimeError(f"command exited with code {completed.returncode}")
            if not output_path.exists() or output_path.stat().st_mtime_ns <= previous_mtime:
                raise RuntimeError(f"expected fresh report was not written: {output_name}")
            valid, reason = _validate_report(name, output_path)
            if not valid:
                raise RuntimeError(reason)
            results.append({"step": name, "status": "completed", "report": f"reports/{output_name}"})
        except Exception as exc:
            results.append({"step": name, "status": "failed", "error": f"{type(exc).__name__}: {exc}"})
            success = False
            print(f"STOPPED: {name}: {exc}", file=sys.stderr, flush=True)
            break

    finished = datetime.now().astimezone().isoformat()
    summary = {
        "started_at": started,
        "finished_at": finished,
        "status": "completed" if success else "stopped",
        "steps_completed": sum(1 for item in results if item["status"] == "completed"),
        "steps": results,
        "email_sent": False,
        "facebook_published": False,
        "note": "Local preparation only. Review all reports manually; no email or social publishing occurred.",
    }
    run_report = reports / "daily_pipeline.json"
    run_report.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nPipeline {summary['status']}. Completed steps: {summary['steps_completed']}/{len(steps)}")
    print("Run summary: reports/daily_pipeline.json")
    print("No email was sent and nothing was published to Facebook.")
    return 0 if success else 1


def main():
    raise SystemExit(run_pipeline())


if __name__ == "__main__":
    main()
