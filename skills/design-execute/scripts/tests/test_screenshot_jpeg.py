"""Tests for skills/design-execute/scripts/screenshot.mjs: a JPEG output (--out .jpg or .jpeg), --max-bytes, and that the
runtime's attach-image step accepts the JPEG the script writes.

Run: uv run --with pytest pytest skills/design-execute/scripts/tests/test_screenshot_jpeg.py -q

Offline. No real browser is started: a stand-in executable writes, where --screenshot points, a PNG or, for a .jpg or .jpeg
name, the header of a JPEG (start of image, a JFIF segment, a baseline start-of-frame with the window size, end of image).
The script is copied to a temporary folder so that no `playwright` package is resolvable from it. Needs `node` on PATH;
the tests are skipped without it. Every name and number below is fictional.
"""
from __future__ import annotations

import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "screenshot.mjs"
REPO = Path(__file__).resolve().parents[4]
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not on PATH")

STAND_IN = r'''#!__PYTHON__
"""Stand-in browser: writes a PNG, or the header of a JPEG for a .jpg or .jpeg name, of the window size."""
import json, os, struct, sys, zlib

args = sys.argv[1:]
with open(os.environ["FAKE_BROWSER_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({"args": args}) + "\n")
value = lambda prefix: next((a[len(prefix):] for a in args if a.startswith(prefix)), None)
w, h = (int(n) for n in value("--window-size=").split(","))
shot = value("--screenshot=")
if shot:
    if shot.lower().endswith((".jpg", ".jpeg")) and not os.environ.get("FAKE_BROWSER_PNG_ONLY"):
        app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        sof = b"\xff\xc0" + struct.pack(">HBHHB", 17, 8, h, w, 3) + b"\x01\x22\x00\x02\x11\x01\x03\x11\x01"
        data = b"\xff\xd8" + app0 + sof + b"\x00" * 64 + b"\xff\xd9"
    else:
        def chunk(kind, body):
            return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
        rows = (b"\x00" + b"\xff\xff\xff" * w) * h
        data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
    with open(shot, "wb") as f:
        f.write(data)
'''


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    (root / "out").mkdir(parents=True)
    (root / "post.html").write_text("<!doctype html><html><body><h1>Check your chain.</h1></body></html>", encoding="utf-8")
    shutil.copy(SCRIPT, tmp_path / "screenshot.mjs")
    shutil.copy(SCRIPT.with_name("browser.mjs"), tmp_path / "browser.mjs")
    browser = tmp_path / "bin" / "stand-in-browser"
    browser.parent.mkdir()
    browser.write_text(STAND_IN.replace("__PYTHON__", sys.executable), encoding="utf-8")
    browser.chmod(0o755)
    node_only = tmp_path / "node-only"
    node_only.mkdir()
    (node_only / "node").symlink_to(NODE)
    return root


def run(project: Path, *args: str, env: dict | None = None):
    log = project.parent / "calls.jsonl"
    if log.exists():
        log.unlink()
    full = {"PATH": str(project.parent / "node-only"), "HOME": str(project.parent / "home"), "TMPDIR": str(project.parent),
            "FAKE_BROWSER_LOG": str(log), "CHROME_BIN": str(project.parent / "bin" / "stand-in-browser"), **(env or {})}
    proc = subprocess.run([NODE, str(project.parent / "screenshot.mjs"), *args], cwd=project, env=full,
                          capture_output=True, text=True, timeout=60)
    calls = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    return proc, calls


def post(out: str, *extra: str):
    return ("--html", "post.html", "--out", out, "--width", "1080", "--height", "1350", *extra)


@pytest.mark.parametrize("out", ["out/post.jpg", "out/post.jpeg", "out/post.JPG"])
def test_jpg_out_writes_a_jpeg_and_the_record_reads_its_size(project, out):
    proc, calls = run(project, *post(out))
    assert proc.returncode == 0, proc.stderr
    data = (project / out).read_bytes()
    assert data[:3] == b"\xff\xd8\xff"
    assert json.loads(proc.stdout) == {"ok": True, "out": out, "width": 1080, "height": 1350, "pixel_width": 1080,
                                       "pixel_height": 1350, "bytes": len(data)}
    shot = next(a for a in calls[0]["args"] if a.startswith("--screenshot="))
    assert shot.endswith("shot.jpg")


def test_png_out_still_asks_the_browser_for_a_png(project):
    proc, calls = run(project, *post("out/post.png"))
    assert proc.returncode == 0, proc.stderr
    assert (project / "out/post.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert next(a for a in calls[0]["args"] if a.startswith("--screenshot=")).endswith("shot.png")


@pytest.mark.parametrize("out", ["out/post.gif", "out/post.webp", "out/post.jpe", "out/post"])
def test_another_extension_is_refused(project, out):
    proc, calls = run(project, *post(out))
    assert proc.returncode == 2 and proc.stdout == "" and calls == []
    assert "--out" in proc.stderr and "must end in .png, .jpg or .jpeg" in proc.stderr


def test_a_browser_that_writes_a_png_for_a_jpg_is_a_render_error(project):
    proc, _ = run(project, *post("out/post.jpg"), env={"FAKE_BROWSER_PNG_ONLY": "1"})
    assert proc.returncode == 1 and proc.stdout == ""
    assert "not a JPEG" in proc.stderr
    assert not (project / "out/post.jpg").exists()


@pytest.mark.parametrize("out", ["out/post.jpg", "out/post.png"])
def test_max_bytes_is_a_ceiling_on_the_file_written(project, out):
    proc, _ = run(project, *post(out))
    size = json.loads(proc.stdout)["bytes"]
    (project / out).unlink()
    proc, _ = run(project, *post(out, "--max-bytes", str(size)))
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["bytes"] == size
    (project / out).unlink()
    proc, _ = run(project, *post(out, "--max-bytes", str(size - 1)))
    assert proc.returncode == 1 and proc.stdout == ""
    assert f"is {size} bytes, more than --max-bytes {size - 1}, so nothing was written" in proc.stderr
    assert not (project / out).exists()


@pytest.mark.parametrize("value", ["0", "-5", "1.5", "lots", ""])
def test_max_bytes_must_be_a_positive_whole_number(project, value):
    proc, calls = run(project, *post("out/post.jpg", "--max-bytes", value))
    assert proc.returncode == 2 and calls == []
    assert "--max-bytes must be a positive whole number of bytes" in proc.stderr


def test_max_bytes_with_no_value_is_refused(project):
    proc, calls = run(project, *post("out/post.jpg"), "--max-bytes")
    assert proc.returncode == 2 and calls == []
    assert "--max-bytes must be a positive whole number of bytes" in proc.stderr


def test_help_states_the_jpeg_quality_and_the_extensions(project):
    proc, _ = run(project, "--help")
    assert proc.returncode == 0
    assert "quality 80" in proc.stdout and ".jpg" in proc.stdout and "--max-bytes" in proc.stdout


def test_attach_image_accepts_the_jpeg_at_the_post_image_size(project):
    """The runtime's attach-image step (PB21) judges the written JPEG against a platform whose data file lists jpg only:
    it passes at that platform's post_image size, and the PNG of the same page is refused by its type."""
    sys.path.insert(0, str(REPO / "runtime"))
    try:
        import step_attach_image as attach
    finally:
        sys.path.remove(str(REPO / "runtime"))
    data_file = json.loads((REPO / "shared/references/platforms/instagram.json").read_text(encoding="utf-8"))
    media = data_file["media"]
    limits = {"max_bytes": media["max_bytes"], "types": media["types"], "width": media["post_image"]["width"],
              "height": media["post_image"]["height"]}
    proc, _ = run(project, "--html", "post.html", "--out", "out/post.jpg", "--width", str(limits["width"]),
                  "--height", str(limits["height"]), "--max-bytes", "8000000")
    assert proc.returncode == 0, proc.stderr
    assert attach.judge("out/post.jpg", (project / "out/post.jpg").read_bytes(), limits) is None
    proc, _ = run(project, "--html", "post.html", "--out", "out/post.png", "--width", str(limits["width"]),
                  "--height", str(limits["height"]))
    assert proc.returncode == 0, proc.stderr
    assert attach.judge("out/post.png", (project / "out/post.png").read_bytes(), limits)[0] == "type"
