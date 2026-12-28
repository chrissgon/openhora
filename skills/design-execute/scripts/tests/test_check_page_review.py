"""More cases of skills/design-execute/scripts/check_page.mjs: long output, joined lines, what was not compared,
translucent backgrounds, relative files, dialogs and signals.

Run: uv run --with pytest pytest skills/design-execute/scripts/tests/test_check_page_review.py -q

Offline, with a real browser; skipped without node or a Chromium-family browser. Every name below is fictional.
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path

import pytest

from browser_kit import BROWSER, MAC_APPS, NODE
from test_check_page import BLOCK, BRIEF, SCRIPT, check, page

pytestmark = pytest.mark.skipif(NODE is None or BROWSER is None, reason="needs node and a browser")


def test_an_output_over_64_kb_reaches_a_pipe_whole(tmp_path):
    body = "".join(f'<p style="color:#{0x660000 + n:06x}">Loan number {n} of the desk</p>' for n in range(900))
    code, out = check(tmp_path, {"p.html": page(body)})
    assert code == 1 and len(json.dumps(out)) > 65536 and len(out["errors"]) == 900


def test_one_line_per_file_check_and_what_with_the_views_and_how_many_more(tmp_path):
    body = '<p style="color:#aa0000">One</p><p style="color:#aa0000">Two</p><p style="color:#aa0000">Three</p>'
    code, out = check(tmp_path, {"p.html": page(body)}, modes="light,dark")
    colour = [line for line in out["errors"] if ": colour: " in line]
    assert len(colour) == 1, out
    assert colour[0].startswith('p.html 390 light, 390 dark p "One": colour: ') and colour[0].endswith("(and 2 more)")


def test_a_block_without_a_state_is_a_problem_and_an_unused_block_file_a_warning(tmp_path):
    (tmp_path / "blocks").mkdir()
    (tmp_path / "blocks" / "notice.html").write_text(page(BLOCK), encoding="utf-8")
    (tmp_path / "blocks" / "new-loan.html").write_text(page(BLOCK.replace("notice", "new-loan")), encoding="utf-8")
    screen = page(BLOCK + '<div data-block="notice"><p>Anything at all</p></div>')
    code, out = check(tmp_path, {"s.html": screen}, "--blocks", "blocks")
    assert code == 1
    assert out["errors"] == ["s.html - - [notice/?]: changed: data-block without data-state"]
    assert out["warnings"] == ["blocks/new-loan.html - - page: changed: no page given uses this block"]
    assert out["failed_blocks"] == ["notice"]


def test_every_block_with_a_problem_is_in_the_report_even_when_lines_are_joined(tmp_path):
    body = "".join(f'<div data-block="{name}" data-state="default"><p style="color:#aa0000">x</p></div>'
                   for name in ("filters", "list"))
    code, out = check(tmp_path, {"p.html": page(body)})
    assert code == 1 and out["failed_blocks"] == ["filters", "list"]
    assert json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))["failed_blocks"] == ["filters", "list"]


def test_a_disabled_control_has_no_contrast_problem(tmp_path):
    grey = "color:#bbbbbb;background:#fff;border:0"
    body = (f'<button disabled style="{grey}"><span>Save loan</span></button>'
            f'<div aria-disabled="true" style="{grey}">Mark returned</div>')
    code, out = check(tmp_path, {"p.html": page(body)})
    assert code == 0, out


@pytest.mark.parametrize("veil, ink, problem", [
    ("rgba(17,17,17,0.9)", "#ffffff", False),   # dark once blended: white text reads
    ("rgba(17,17,17,0.9)", "#111111", True),    # and dark text does not
])
def test_translucent_backgrounds_are_blended_down_to_the_opaque_one(tmp_path, veil, ink, problem):
    body = f'<div style="background:{veil}"><p style="color:{ink}">Returned</p></div>'
    code, out = check(tmp_path, {"p.html": page(body)})
    assert any(": contrast: " in line for line in out["errors"]) is problem, out


def test_a_relative_file_counts_by_where_it_points(tmp_path):
    (tmp_path / "blocks").mkdir()
    block = ('<div data-block="bar" data-state="default"><img src="logo.svg" srcset="logo.svg 2x" alt="">'
             '<a href="#list" style="color:#111">List</a></div>')
    (tmp_path / "blocks" / "bar.html").write_text(page(block), encoding="utf-8")
    (tmp_path / "blocks" / "logo.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"/>')
    moved = page(block.replace("logo.svg", "blocks/logo.svg"))
    code, out = check(tmp_path, {"moved.html": moved}, "--blocks", "blocks")
    assert code == 0 and out["warnings"] == [], out
    code, out = check(tmp_path, {"same.html": page(block)}, "--blocks", "blocks")
    assert code == 1 and "markup is not the block file's" in out["errors"][0]


def test_an_empty_page_and_a_file_that_did_not_load_are_warnings(tmp_path):
    code, out = check(tmp_path, {"empty.html": page("")})
    assert code == 0 and out["warnings"] == ["empty.html 390 light page: empty: no visible element"], out
    lost = page('<link rel="stylesheet" href="gone.css"><p>Loans</p><img src="gone.png" alt="Drill">')
    code, out = check(tmp_path, {"lost.html": lost})
    said = " ".join(out["warnings"])
    assert "did not load" in said and "gone.css" in said and "gone.png" in said, out


@pytest.mark.parametrize("brief_extra, known", [("Issue #a00 is the reason.\n", False),
                                                ("\n## Visual language\n\nAlert #a00.\n", True)])
def test_a_three_digit_value_counts_only_in_the_visual_language(tmp_path, brief_extra, known):
    (tmp_path / "three.md").write_text(BRIEF + brief_extra, encoding="utf-8")
    (tmp_path / "p.html").write_text(page('<p style="color:#aa0000">Overdue</p>'), encoding="utf-8")
    proc = subprocess.run([NODE, str(SCRIPT), "--html", "p.html", "--widths", "390", "--modes", "light", "--colours",
                           "three.md", "--report", "r.json", "--browser", BROWSER],
                          cwd=tmp_path, capture_output=True, text=True, timeout=180)
    assert proc.returncode == (0 if known else 1), proc.stdout


def test_a_dialog_is_dismissed(tmp_path):
    code, out = check(tmp_path, {"p.html": page('<p>Loans</p><script>alert("hello"); confirm("sure?")</script>')})
    assert code == 0, out


@pytest.mark.parametrize("sign", [signal.SIGTERM, signal.SIGINT])
def test_a_signal_removes_the_temporary_profile(tmp_path, sign):
    (tmp_path / "brief.md").write_text(BRIEF, encoding="utf-8")
    (tmp_path / "p.html").write_text(page("<script>while (true) {}</script>"), encoding="utf-8")
    temp = Path(tempfile.mkdtemp())  # short: the browser's own socket path has a limit of about 100 characters
    proc = subprocess.Popen([NODE, str(SCRIPT), "--html", "p.html", "--widths", "390", "--modes", "light", "--colours",
                             "brief.md", "--report", "r.json", "--browser", BROWSER], cwd=tmp_path,
                            env={**os.environ, "TMPDIR": str(temp)}, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    try:
        for _ in range(200):
            if list(temp.glob("browser-*/profile")):
                break
            time.sleep(0.1)
        assert list(temp.glob("browser-*")), "the browser never started"
        time.sleep(1)
        assert proc.poll() is None, "the check ended before the signal"
        proc.send_signal(sign)
        proc.wait(timeout=30)
    finally:
        proc.kill()
    left = list(temp.glob("browser-*"))
    shutil.rmtree(temp, ignore_errors=True)
    assert not left


def test_a_closed_panel_on_either_side_is_not_outside(tmp_path):
    body = ('<div style="position:fixed;top:0;left:0;width:200px;height:50px;transform:translateX(-100%)">Menu</div>'
            '<div style="position:fixed;top:60px;right:0;width:200px;height:50px;transform:translateX(100%)">Panel</div>'
            '<p>Loans</p>')
    code, out = check(tmp_path, {"p.html": page(body)})
    assert code == 0, out


def test_only_the_outermost_box_past_the_edge_is_named(tmp_path):
    body = ('<div id="bar" style="width:700px"><div style="width:700px"><div style="width:700px">Loans'
            "</div></div></div>")
    code, out = check(tmp_path, {"p.html": page(body)})
    outside = [line for line in out["errors"] if ": outside: " in line]
    assert len(outside) == 1 and " div#bar " in outside[0] and "more)" not in outside[0], out


@pytest.mark.parametrize("style, problem", [
    ("font-size:24px", False), ("font-size:23px", True),
    ("font-size:19px;font-weight:700", False), ("font-size:18px;font-weight:700", True),
])
def test_large_text_needs_three_to_one(tmp_path, style, problem):
    # #888888 on white is 3.54:1: enough for large text only.
    (tmp_path / "large.md").write_text(BRIEF + "| Mid | #888888 | #888888 |\n", encoding="utf-8")
    (tmp_path / "p.html").write_text(page(f'<p style="color:#888888;{style}">Due</p>'), encoding="utf-8")
    proc = subprocess.run([NODE, str(SCRIPT), "--html", "p.html", "--widths", "390", "--modes", "light", "--colours",
                           "large.md", "--report", "r.json", "--browser", BROWSER],
                          cwd=tmp_path, capture_output=True, text=True, timeout=180)
    assert proc.returncode == (1 if problem else 0), proc.stdout


@pytest.mark.skipif(any(os.path.exists(p) or os.path.exists(os.path.expanduser("~") + p) for p in MAC_APPS),
                    reason="a real browser is installed in an application folder the script looks in")
def test_with_no_engine_the_report_is_still_written(tmp_path):
    (tmp_path / "brief.md").write_text(BRIEF, encoding="utf-8")
    (tmp_path / "p.html").write_text(page("<p>Loans</p>"), encoding="utf-8")
    only = tmp_path / "node-only"
    only.mkdir()
    (only / "node").symlink_to(NODE)
    proc = subprocess.run([NODE, str(SCRIPT), "--html", "p.html", "--widths", "390", "--modes", "light", "--colours",
                           "brief.md", "--report", "r.json"], cwd=tmp_path, capture_output=True, text=True,
                          timeout=60, env={"PATH": str(only), "HOME": str(tmp_path)})
    assert proc.returncode == 2 and "no engine" in proc.stderr
    record = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert record["ok"] is False and record["engine"] is None and "no engine" in record["errors"][0]
    assert record["arguments"]["--html"] == ["p.html"]
