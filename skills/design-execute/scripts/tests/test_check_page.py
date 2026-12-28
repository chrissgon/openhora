"""Tests for skills/design-execute/scripts/check_page.mjs: one planted page for each check, and what is no problem.

Run: uv run --with pytest pytest skills/design-execute/scripts/tests/test_check_page.py -q

Offline, with a real browser; skipped without node or a Chromium-family browser. Every name below is fictional.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from browser_kit import BROWSER, NODE

SCRIPT = Path(__file__).resolve().parents[1] / "check_page.mjs"

needs_browser = pytest.mark.skipif(NODE is None or BROWSER is None, reason="needs node and a browser")

BRIEF = """# Brief: Harbor tools desk

| Role | Light | Dark |
|------|-------|------|
| Background | #FFFFFF | #101418 |
| Text | #111111 | #F2F2F2 |
| Line | #CCCCCC | #333333 |
| Accent | #0B5FFF | #7FA8FF |
| Faint | #BBBBBB | #BBBBBB |
"""

STYLE = """:root{color-scheme:light dark}
body{margin:0;background:#fff;color:#111;font:16px/1.5 sans-serif}
@media (prefers-color-scheme: dark){body{background:#101418;color:#f2f2f2}}"""


def page(body: str, style: str = "") -> str:
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{STYLE}{style}</style></head>'
            f"<body>{body}</body></html>")


def check(root: Path, pages: dict[str, str], *extra: str, widths: str = "390", modes: str = "light"):
    (root / "brief.md").write_text(BRIEF, encoding="utf-8")
    for name, text in pages.items():
        (root / name).write_text(text, encoding="utf-8")
    proc = subprocess.run([NODE, str(SCRIPT), "--html", *pages, "--widths", widths, "--modes", modes, "--colours",
                           "brief.md", "--report", "report.json", "--browser", BROWSER, *extra],
                          cwd=root, capture_output=True, text=True, timeout=180)
    assert proc.returncode in (0, 1), proc.stderr
    return proc.returncode, json.loads(proc.stdout)


PLANTED = {
    "sideways": page('<div style="width:700px;height:20px"></div>'),
    "outside": page('<div style="overflow:hidden"><div id="bar" style="width:700px">Loans</div></div>'),
    "cut": page('<div style="width:60px;overflow:hidden;white-space:nowrap">A very long tool name indeed</div>'),
    "colour": page('<p style="color:#aa0000">Overdue</p>'),
    "contrast": page('<p style="color:#bbbbbb">Due today</p>'),
}


@needs_browser
@pytest.mark.parametrize("kind", sorted(PLANTED))
def test_each_planted_page_has_its_problem(tmp_path, kind):
    code, out = check(tmp_path, {"p.html": PLANTED[kind]})
    assert code == 1 and out["ok"] is False
    assert any(line.startswith("p.html 390 light ") and f": {kind}: " in line for line in out["errors"]), out
    assert out["summary"].startswith("check_page FAILED: ")


@needs_browser
def test_a_clean_page_is_ok_at_both_widths_and_modes_and_the_report_is_written(tmp_path):
    clean = page('<h1>Loans desk</h1><p style="border-bottom:1px solid #ccc">Two tools are out.</p>',
                 "@media (prefers-color-scheme: dark){p{border-color:#333 !important}}")
    code, out = check(tmp_path, {"p.html": clean}, widths="1280,390", modes="light,dark")
    assert code == 0, out
    assert out["summary"] == "check_page ok: 0 problems, 0 warnings; 1 pages, 4 views"
    record = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert record["script"] == "check_page.mjs" and record["ok"] is True and record["summary"] == out["summary"]
    assert record["arguments"]["--html"] == ["p.html"]
    assert (tmp_path / "p.html").read_text(encoding="utf-8") == clean


@needs_browser
def test_a_dark_only_fault_is_named_with_its_mode(tmp_path):
    code, out = check(tmp_path, {"p.html": page('<p style="color:#111">Returned</p>')}, modes="light,dark")
    assert code == 1
    assert [line.split()[:3] for line in out["errors"]] == [["p.html", "390", "dark"]]


@needs_browser
def test_an_ellipsis_a_scroll_box_a_hidden_element_and_a_half_transparent_colour_are_no_problem(tmp_path):
    body = (
        '<div style="width:60px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis">A very long tool name</div>'
        '<div style="overflow-x:auto"><div style="width:700px">Wide table of loans</div></div>'
        '<p style="display:none;color:#aa0000">never shown</p>'
        '<p style="visibility:hidden;color:#aa0000">never shown</p>'
        '<span style="position:absolute;width:1px;height:1px;overflow:hidden;color:#aa0000">for readers</span>'
        '<div style="background:rgba(170,0,0,0.05);border:1px solid rgba(170,0,0,0.5)">Notice</div>'
    )
    code, out = check(tmp_path, {"p.html": page(body)})
    assert code == 0, out


@needs_browser
def test_text_over_a_gradient_is_a_warning(tmp_path):
    code, out = check(tmp_path, {"p.html": page(
        '<div style="background-image:linear-gradient(#fff,#ccc)"><p>Notice</p></div>')})
    assert code == 0 and len(out["warnings"]) == 1 and "gradient" in out["warnings"][0]


BLOCK = '<div data-block="notice" data-state="default">\n  <p>Saved.</p>\n</div>'


@needs_browser
def test_blocks_copied_unchanged_pass_and_changed_or_missing_ones_do_not(tmp_path):
    (tmp_path / "blocks").mkdir()
    (tmp_path / "blocks" / "notice.html").write_text(page(BLOCK), encoding="utf-8")
    same = page('<main><div data-state="default"   data-block="notice"><p>Saved.</p></div></main>')
    code, out = check(tmp_path, {"same.html": same}, "--blocks", "blocks", widths="1280,390")
    assert code == 0, out
    changed = page(BLOCK.replace("Saved.", "Saved!"))
    state = page(BLOCK.replace('"default"', '"error"'))
    missing = page(BLOCK.replace('"notice"', '"filters"'))
    code, out = check(tmp_path, {"changed.html": changed, "state.html": state, "missing.html": missing},
                      "--blocks", "blocks", widths="1280,390")
    assert code == 1
    first, *rest = out["errors"]
    assert first.startswith("changed.html - - [notice/default]: changed: the markup is not the block file's: ")
    assert 'block file "' in first and "Saved." in first and "Saved!" in first and len(first) < 260, first
    assert rest == [
        "state.html - - [notice/error]: changed: the block's file has no such state",
        "missing.html - - [filters/default]: changed: the block has no file",
    ]
    code, out = check(tmp_path, {"bare.html": page("<p>Saved.</p>")}, "--blocks", "blocks")
    assert code == 1 and out["errors"] == [
        "bare.html - - page: changed: no element has data-block and data-state: nothing compared"]


@pytest.mark.skipif(NODE is None, reason="node is not on PATH")
def test_usage_errors_exit_two(tmp_path):
    (tmp_path / "p.html").write_text(page(""), encoding="utf-8")
    (tmp_path / "brief.md").write_text(BRIEF, encoding="utf-8")
    (tmp_path / "none.md").write_text("no colour here\n", encoding="utf-8")
    good = {"--html": "p.html", "--widths": "390", "--modes": "light", "--colours": "brief.md", "--report": "r.json"}
    bad = [("--widths", "wide"), ("--modes", "sepia"), ("--html", "missing.html"), ("--report", "../r.json"),
           ("--report", "r.txt"), ("--colours", "none.md")]
    for flag, value in bad:
        argv = [x for k, v in {**good, flag: value}.items() for x in (k, v)]
        proc = subprocess.run([NODE, str(SCRIPT), *argv], cwd=tmp_path, capture_output=True, text=True, timeout=60)
        assert proc.returncode == 2 and proc.stdout == "", (flag, value, proc.stderr)
    proc = subprocess.run([NODE, str(SCRIPT), "--help"], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0 and "--blocks" in proc.stdout
