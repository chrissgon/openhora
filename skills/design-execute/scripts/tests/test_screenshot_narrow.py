"""A width under 500 is laid out at that width: skills/design-execute/scripts/screenshot.mjs with a real browser.

Run: uv run --with pytest pytest skills/design-execute/scripts/tests/test_screenshot_narrow.py -q

A headless window has a floor of about 500 px, so through the command line a narrow page was laid out wide and
cropped. Offline; skipped without node or a Chromium-family browser. The `playwright` package is kept out of reach
(no NODE_PATH, the scripts run from a copy), so the system browser is the engine.
"""
from __future__ import annotations

import json
import os
import shutil
import struct
import subprocess
import zlib
from pathlib import Path

import pytest

from browser_kit import BROWSER, NODE

SCRIPTS = Path(__file__).resolve().parents[1]

pytestmark = [
    pytest.mark.skipif(NODE is None, reason="node is not on PATH"),
    pytest.mark.skipif(BROWSER is None, reason="no browser to render with"),
]

PAGE = """<!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1">
<style>body{margin:0;background:#fff}div{height:100px;background:#0000ff}
@media (max-width: 480px){div{background:#ff0000}}</style></head><body><div></div></body></html>"""


def first_pixel(png: Path) -> tuple[int, int, int]:
    """The top left pixel: with no neighbour before it, every PNG filter leaves its bytes as they are."""
    data, at, idat = png.read_bytes(), 8, b""
    while at < len(data):
        length, kind = struct.unpack(">I4s", data[at:at + 8])
        if kind == b"IDAT":
            idat += data[at + 8:at + 8 + length]
        at += length + 12
    return tuple(zlib.decompress(idat)[1:4])


@pytest.mark.parametrize("width, colour", [(390, (255, 0, 0)), (600, (0, 0, 255))])
def test_a_page_gets_the_look_of_the_width_asked(tmp_path, width, colour):
    for name in ("screenshot.mjs", "browser.mjs"):
        shutil.copy(SCRIPTS / name, tmp_path / name)
    (tmp_path / "page.html").write_text(PAGE, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "NODE_PATH"}
    proc = subprocess.run([NODE, "screenshot.mjs", "--html", "page.html", "--out", "page.png", "--width", str(width),
                           "--height", "200", "--browser", BROWSER],
                          cwd=tmp_path, capture_output=True, text=True, timeout=180, env=env)
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["pixel_width"] == width
    assert first_pixel(tmp_path / "page.png") == colour


def test_a_dialog_does_not_hold_a_narrow_page(tmp_path):
    for name in ("screenshot.mjs", "browser.mjs"):
        shutil.copy(SCRIPTS / name, tmp_path / name)
    (tmp_path / "page.html").write_text(PAGE.replace("<div></div>", '<div></div><script>alert("Saved")</script>'),
                                        encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "NODE_PATH"}
    proc = subprocess.run([NODE, "screenshot.mjs", "--html", "page.html", "--out", "page.png", "--width", "390",
                           "--height", "200", "--browser", BROWSER],
                          cwd=tmp_path, capture_output=True, text=True, timeout=45, env=env)
    assert proc.returncode == 0, proc.stderr
    assert first_pixel(tmp_path / "page.png") == (255, 0, 0)
