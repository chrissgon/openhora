"""The Lucide licence notice of `interface/icons/` (LIC-LUCIDE): the licence text kept byte for byte, and the README that records
the release the icons were compared with and the icons that are not that release's drawing.

Offline, no node needed.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_icons_licence.py
"""
from __future__ import annotations

import hashlib
import re

from interface_kit import INTERFACE

ICONS = INTERFACE / "icons"
README = INTERFACE / "README.md"

# The sha256 of the LICENSE file of the lucide-icons/lucide release 1.94.0.
LICENCE_SHA256 = "b495047bd93a9b06913511076f504daba17d5bbeb3e0650f3bb53a4220329c57"


def test_the_icons_folder_carries_lucides_isc_licence():
    path = ICONS / "LICENSE"
    assert path.is_file()
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    first = next(line for line in text.splitlines() if line.strip())
    assert "ISC License" in first
    assert "Lucide" in text
    assert "Permission to use, copy, modify, and/or distribute this software for any purpose" in " ".join(text.split())
    assert hashlib.sha256(raw).hexdigest() == LICENCE_SHA256


def test_the_readme_names_the_licence_the_release_and_the_icons_drawn_here():
    text = README.read_text(encoding="utf-8")
    row = next(line for line in text.splitlines() if line.startswith("| `icons/` |"))
    assert "icons/LICENSE" in row and "ISC" in row
    assert "### The icons' source" in text
    section = text.split("### The icons' source", 1)[1].split("\n## ", 1)[0]
    assert "lucide-icons/lucide" in section
    assert re.search(r"\d+\.\d+\.\d+", section)
    listed = []
    for span in re.findall(r"`([a-z0-9][a-z0-9, -]*)`", section):
        listed += [name.strip() for name in span.split(",")]
    names = [n for n in listed if n and "/" not in n and n != "LICENSE"]
    assert names, "the paragraph lists no icon"
    for name in names:
        assert (ICONS / f"{name}.svg").is_file(), name


def test_every_file_of_the_icons_folder_is_an_svg_or_the_licence():
    for path in ICONS.iterdir():
        assert path.name == "LICENSE" or path.suffix == ".svg", path.name
