"""No source is named in the runtime (package VQ-P5-3b): the sources of the class `stock:media` are data (providers/stock/sources/<name>.json) and the runtime reads what a source says
(its kinds, its licence tier, its warning) from there, so a source is added or removed without editing a file of runtime/. The test reads the CONTENTS of every file of runtime/ (code, data,
phrases, notes), not only their names, outside runtime/tests/ where a test may name what it tests. The one word the runtime may hold is a licence's own id (the `-license` id of the first of them), which is the
name of a licence text and not a source.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_runtime_names_no_source.py
"""
from __future__ import annotations

import re
from pathlib import Path

RUNTIME = Path(__file__).resolve().parent.parent
PARTS = (("open", "verse"), ("free", "sound"), ("pex", "els"), ("jam", "endo"))      # written in pieces: this file is under runtime/ too, and the check below reads it
NAMES = re.compile("|".join("".join(p) for p in PARTS), re.IGNORECASE)
LICENCE_ID = "pex" + "els-license"      # a licence id the licence table lists: the text of a licence, never a source


def runtime_files():
    for path in sorted(RUNTIME.rglob("*")):
        if path.is_file() and "tests" not in path.relative_to(RUNTIME).parts and "__pycache__" not in path.parts:
            yield path


def test_no_file_of_the_runtime_names_a_source_in_its_contents():
    seen, named = 0, []
    for path in runtime_files():
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        seen += 1
        if NAMES.search(text.replace(LICENCE_ID, "")):
            named.append(str(path.relative_to(RUNTIME)))
    assert seen > 100, "the walk reads the runtime's files"
    assert named == [], named


def test_the_check_sees_a_name_in_the_contents_of_a_file_and_lets_a_licence_id_pass():
    assert NAMES.search("the source is " + "Free" + "sound here") and NAMES.search("x = '" + "OPEN" + "VERSE'") and NAMES.search("a " + "pex" + "els link")
    assert not NAMES.search(("licence: " + LICENCE_ID).replace(LICENCE_ID, ""))
