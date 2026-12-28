"""A live test of skills/design-execute/scripts/screenshot.mjs with a real browser: a post image rendered to JPEG is what the
runtime's attach-image step accepts for a platform whose data file lists jpg as its only image type.

Run (on a machine with a Chromium-family browser; skipped otherwise and unless WB_SCREENSHOT_LIVE=1):
  WB_SCREENSHOT_LIVE=1 uv run --with pytest pytest skills/design-execute/scripts/tests/test_screenshot_jpeg_live.py -q -rA

The browser is the one the script finds (CHROME_BIN, PATH, the macOS application folders). Every name below is fictional.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "screenshot.mjs"
REPO = Path(__file__).resolve().parents[4]
NODE = shutil.which("node")
BROWSERS = [os.environ.get("CHROME_BIN") or "", shutil.which("chromium") or "", shutil.which("google-chrome") or "",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium"]

pytestmark = [
    pytest.mark.skipif(os.environ.get("WB_SCREENSHOT_LIVE") != "1", reason="live test: set WB_SCREENSHOT_LIVE=1"),
    pytest.mark.skipif(NODE is None, reason="node is not on PATH"),
    pytest.mark.skipif(not any(b and os.access(b, os.X_OK) for b in BROWSERS), reason="no browser to render with"),
]

PAGE = """<!doctype html><html><head><style>
body{margin:0;width:1080px;height:1350px;background:#FFFDF7;font-family:sans-serif;color:#1B1B1B}
h1{margin:96px;font-size:88px}p{margin:0 96px;font-size:56px}
.dial{position:absolute;left:290px;top:760px;width:500px;height:500px;border:16px solid #0B6E4F;border-radius:50%}
</style></head><body><h1>Check your tire pressure every Monday.</h1><p>Ten seconds saves a flat.</p>
<div class="dial"></div></body></html>"""


def test_a_real_browser_renders_a_post_image_that_attach_image_accepts(tmp_path):
    (tmp_path / "post.html").write_text(PAGE, encoding="utf-8")
    shutil.copy(SCRIPT, tmp_path.parent / f"{tmp_path.name}-screenshot.mjs")
    shutil.copy(SCRIPT.with_name("browser.mjs"), tmp_path.parent / "browser.mjs")
    media = json.loads((REPO / "shared/references/platforms/instagram.json").read_text(encoding="utf-8"))["media"]
    jpg = next(t for t in media["types"] if t["name"] == "jpg")
    cap = min(jpg.get("max_bytes", media["max_bytes"]), media["max_bytes"])
    w, h = media["post_image"]["width"], media["post_image"]["height"]
    proc = subprocess.run([NODE, str(tmp_path.parent / f"{tmp_path.name}-screenshot.mjs"), "--html", "post.html", "--out",
                           "post.jpg", "--width", str(w), "--height", str(h), "--max-bytes", str(cap)],
                          cwd=tmp_path, capture_output=True, text=True, timeout=180)
    assert proc.returncode == 0, proc.stderr
    record = json.loads(proc.stdout)
    print(proc.stderr.strip().splitlines()[0], "->", proc.stdout.strip())
    data = (tmp_path / "post.jpg").read_bytes()
    assert data[:3] == b"\xff\xd8\xff" and (record["pixel_width"], record["pixel_height"]) == (w, h) and record["bytes"] == len(data)
    sys.path.insert(0, str(REPO / "runtime"))
    try:
        import step_attach_image as attach
    finally:
        sys.path.remove(str(REPO / "runtime"))
    limits = {"max_bytes": media["max_bytes"], "types": media["types"], "width": w, "height": h}
    assert attach.judge("post.jpg", data, limits) is None
