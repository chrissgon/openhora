"""Offline tests of skills/mkt-analytics/scripts/analytics.py. Every name and number below is fictional."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SCRIPT = ROOT / "skills/mkt-analytics/scripts/analytics.py"
PLATFORM = ROOT / "shared/references/platforms/linkedin.json"
URL1 = "https://www.linkedin.com/feed/update/urn:li:share:1001/"
URL2 = "https://www.linkedin.com/feed/update/urn:li:share:1002/"


def run(*args, stdin=""):
    return subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin, capture_output=True, text=True, timeout=60)


def line(week=1, key="k1", url=URL1, metric="Impressions", value=100, shown="100", read="exact", source="typed 2038-10-12"):
    return {"week": week, "post_key": key, "post_url": url, "metric": metric, "value": value, "as_shown": shown,
            "read": read, "source": source}


def record(log, *rows, extra=()):
    return run("record", "--log", str(log), "--platform", "linkedin", "--platform-file", str(PLATFORM), *extra,
               stdin="\n".join(json.dumps(r) for r in rows))


def test_record_appends_and_numbers_the_lines(tmp_path):
    log = tmp_path / "docs/marketing/analytics-log.jsonl"
    r = record(log, line(), line(key="k2", url=URL2, value=40, shown="40"))
    assert r.returncode == 0 and "log:1 to log:2" in r.stdout
    assert len(log.read_text().splitlines()) == 2
    r = record(log, line(metric="Likes", value=0, shown="0"))
    assert "log:3 to log:3" in r.stdout


def test_record_appends_nothing_when_one_line_is_wrong(tmp_path):
    log = tmp_path / "log.jsonl"
    r = record(log, line(), line(key="k2", url="https://evil.example/feed/update/urn:li:share:1/"))
    assert r.returncode == 1 and "host" in r.stderr and not log.exists()


def test_an_abbreviated_or_ambiguous_figure_is_not_exact(tmp_path):
    log = tmp_path / "log.jsonl"
    for shown, value in (("1.234", 1234), ("1,2 mil", 1200), ("1.2K", 1200), ("1 234", 1234)):
        r = record(log, line(shown=shown, value=value))
        assert r.returncode == 1 and "two ways" in r.stderr, shown
    r = record(log, line(shown="1.234", value=None, read="as shown"), line(key="k2", url=URL2, shown="4,5%", value=4.5))
    assert r.returncode == 0, r.stderr


def test_a_missing_metric_has_no_number_and_a_zero_is_a_zero(tmp_path):
    log = tmp_path / "log.jsonl"
    assert record(log, line(read="not given", value=0, shown="")).returncode == 1
    assert record(log, line(read="not given", value=None, shown="")).returncode == 0
    assert record(log, line(key="k2", url=URL2, value=0, shown="0")).returncode == 0


def test_an_account_figure_has_no_address_and_a_post_figure_needs_one(tmp_path):
    log = tmp_path / "log.jsonl"
    assert record(log, line(key="account", url="", metric="Followers", value=900, shown="900")).returncode == 0
    r = record(log, line(key="k9", url=""))
    assert r.returncode == 1 and "post_url" in r.stderr
    r = record(log, line(key="account", url=URL1, metric="Impressions"))
    assert r.returncode == 1


def test_a_post_not_in_the_ledger_is_kept_under_its_address(tmp_path):
    log = tmp_path / "log.jsonl"
    assert record(log, line(key="not in the ledger", url=URL2)).returncode == 0


def test_a_second_value_for_the_same_figure_is_refused_unless_corrected(tmp_path):
    log = tmp_path / "log.jsonl"
    record(log, line())
    r = record(log, line(value=120, shown="120"))
    assert r.returncode == 1 and "already in the log" in r.stderr
    r = record(log, line(value=100, shown="100"), line(value=120, shown="120"))
    assert r.returncode == 1
    assert record(log, line(value=120, shown="120"), extra=("--correction",)).returncode == 0
    out = run("compare", "--log", str(log), "--week", "1").stdout
    assert "| Impressions | 120 | 1 |" in out


def test_source_must_say_where_the_figure_came_from(tmp_path):
    log = tmp_path / "log.jsonl"
    assert record(log, line(source="")).returncode == 1
    assert record(log, line(source="file export-2038-10 v2")).returncode == 0
    assert record(log, line(key="k2", url=URL2, source="screenshot 1 2038-10-12")).returncode == 0


def test_compare_sums_counts_and_percent(tmp_path):
    log = tmp_path / "log.jsonl"
    rows = [line(week=1, value=100, shown="100"), line(week=1, key="k2", url=URL2, value=300, shown="300"),
            line(week=2, value=150, shown="150"), line(week=2, key="k2", url=URL2, value=450, shown="450"),
            line(week=2, key="k3", url="https://www.linkedin.com/feed/update/urn:li:share:1003/", value=0, shown="0"),
            line(week=2, key="k4", url="https://www.linkedin.com/feed/update/urn:li:share:1004/", read="not given",
                 value=None, shown="")]
    record(log, *rows)
    data = json.loads(run("compare", "--log", str(log), "--week", "2", "--json").stdout)
    m = data["posts"][0]
    assert (m["sum"], m["posts"], m["previous_sum"], m["previous_posts"], m["difference"], m["percent"]) == (600, 3, 400, 2, 200, 50.0)
    assert [g["read"] for g in data["gaps"]] == ["not given"] and data["gaps"][0]["log"] == 6
    assert any("few posts" in n for n in m["notes"])


def test_percent_is_n_a_when_the_previous_sum_is_zero_and_no_previous_week_is_said(tmp_path):
    log = tmp_path / "log.jsonl"
    record(log, line(week=1, value=0, shown="0"), line(week=2, value=5, shown="5"))
    out = run("compare", "--log", str(log), "--week", "2").stdout
    assert "n/a" in out and "previous sum is 0" in out
    out = run("compare", "--log", str(log), "--week", "1").stdout
    assert "no previous week to compare" in out


def test_compare_handles_account_figures(tmp_path):
    log = tmp_path / "log.jsonl"
    record(log, line(week=1, key="account", url="", metric="Followers", value=900, shown="900"),
           line(week=2, key="account", url="", metric="Followers", value=945, shown="945"))
    out = run("compare", "--log", str(log), "--week", "2").stdout
    assert "| Followers | 945 | 900 | 45 | +5.0% |" in out


def calendar(tmp_path):
    cal = tmp_path / "calendar.md"
    cal.write_text("# Calendar\n\n## Week 1: 2038-10-04 (rotation A)\n\n## Week 2: 2038-10-11 (rotation B)\n")
    return cal


def week_of(cal, date, *extra):
    return run("week-of", "--date", date, "--tz", "America/Sao_Paulo", "--calendar", str(cal), *extra)


def test_week_of_reads_the_calendar_headings_monday_start(tmp_path):
    cal = calendar(tmp_path)
    assert week_of(cal, "2038-10-10").stdout.strip() == "1"      # a Sunday
    assert week_of(cal, "2038-10-11").stdout.strip() == "2"
    assert week_of(cal, "2038-10-24").stdout.strip() == "3"      # after the last heading, one per week
    assert week_of(cal, "2038-10-25").stdout.strip() == "4"
    assert week_of(cal, "2038-10-03").returncode == 1


def test_week_of_uses_the_time_zone_of_the_project(tmp_path):
    cal = calendar(tmp_path)
    # Monday 02:00 UTC is still Sunday evening in Sao Paulo
    assert week_of(cal, "2038-10-11T02:00:00+00:00").stdout.strip() == "1"
    assert week_of(cal, "2038-10-11T12:00:00+00:00").stdout.strip() == "2"


def test_week_of_without_headings_needs_an_origin(tmp_path):
    r = run("week-of", "--date", "2038-10-12", "--tz", "UTC")
    assert r.returncode == 1 and "ask" in r.stderr
    r = run("week-of", "--date", "2038-10-20", "--tz", "UTC", "--origin", "2038-10-12")
    assert r.stdout.strip() == "2"


REPORT = """# Analytics

## Week 1: 2038-10-04

| Post | Metric | As shown | Read | Source | Log |
|---|---|---|---|---|---|
| k1 | Impressions | 100 | exact | typed 2038-10-12 | log:1 |

## Week 2: 2038-10-11

| Post | Metric | As shown | Read | Source | Log |
|---|---|---|---|---|---|
| k1 | Impressions | 150 | exact | typed 2038-10-19 | log:2 |

## Comparison

{comparison}

## Recommendations for next week

1. Post on Tuesday, because week 2 held the highest figure (log:2).

## Strategy proposals

- Stop the weekly poll: it is the weakest post (log:2).
"""


def setup(tmp_path):
    log = tmp_path / "log.jsonl"
    record(log, line(week=1), line(week=2, value=150, shown="150", source="typed 2038-10-19"))
    comparison = run("compare", "--log", str(log), "--week", "2").stdout.strip()
    rep = tmp_path / "analytics.md"
    rep.write_text(REPORT.format(comparison=comparison))
    return log, rep


def check(log, rep, *extra):
    return run("check", "--log", str(log), "--analysis", str(rep), "--week", "2", *extra)


def test_check_passes_a_report_that_follows_the_log(tmp_path):
    log, rep = setup(tmp_path)
    out = tmp_path / "check.json"
    r = check(log, rep, "--report", str(out))
    assert r.returncode == 0, r.stdout
    data = json.loads(out.read_text())
    assert data["ok"] is True and data["script"] == "analytics.py" and data["summary"] in r.stdout


def test_check_names_a_figure_the_log_does_not_say(tmp_path):
    log, rep = setup(tmp_path)
    rep.write_text(rep.read_text().replace("| 150 | exact", "| 300 | exact"))
    r = check(log, rep)
    assert r.returncode == 1 and "log:2 does not say the same" in r.stdout and "300" not in r.stderr


def test_check_names_a_figure_with_no_log_line(tmp_path):
    log, rep = setup(tmp_path)
    rep.write_text(rep.read_text().replace("| exact | typed 2038-10-19 | log:2 |", "| exact | typed 2038-10-19 | log:9 |"))
    r = check(log, rep)
    assert r.returncode == 1 and "log:<n>" in r.stdout


def test_check_refuses_a_changed_comparison_and_too_many_recommendations(tmp_path):
    log, rep = setup(tmp_path)
    rep.write_text(rep.read_text().replace("+50.0%", "+90.0%"))
    assert "lacks the line of `compare`" in check(log, rep).stdout
    log, rep = setup(tmp_path)
    rep.write_text(rep.read_text().replace("1. Post on Tuesday, because week 2 held the highest figure (log:2).",
                                           "\n".join(f"{i}. Try {i} (log:2)." for i in range(1, 5))))
    assert "at most 3" in check(log, rep).stdout


def test_check_wants_a_log_line_under_every_recommendation_and_proposal(tmp_path):
    log, rep = setup(tmp_path)
    rep.write_text(rep.read_text().replace(" (log:2).\n\n## Strategy", ".\n\n## Strategy").replace("weakest post (log:2)", "weakest post (log:7)"))
    out = check(log, rep).stdout
    assert "cites no log line" in out and "log:7, which is not in the log" in out


def test_check_reads_translated_headings(tmp_path):
    log, rep = setup(tmp_path)
    text = rep.read_text().replace("## Comparison", "## Comparacao").replace("## Strategy proposals", "## Propostas")
    text = text.replace("## Recommendations for next week", "## Recomendacoes")
    rep.write_text(text)
    assert check(log, rep).returncode == 1
    r = check(log, rep, "--comparison-heading", "Comparacao", "--recommendations-heading", "Recomendacoes",
              "--proposals-heading", "Propostas")
    assert r.returncode == 0, r.stdout
