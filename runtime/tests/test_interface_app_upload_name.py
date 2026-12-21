"""The plain name a chosen file is sent under (interface/js/app/models/upload-name.js, decision W2-16 of 2026-12-21): the service takes an uploaded
file only under `[A-Za-z0-9][A-Za-z0-9._-]{0,99}` (runtime/service.py UPLOAD_NAME, checked again by runtime/drop.py NAME), and the page makes a
chosen name plain before it sends it. The module is pure and runs under Node. Every non-ASCII test input is written as an escape (the validator's
english-only check refuses the literal letters), and the inputs reach Node through json.dumps.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_upload_name.py
"""
from __future__ import annotations

import json
import re

import standin_tree as st
from test_interface_blocks import INTERFACE, needs_node, run_node

service = st.load("service")
MODULE = INTERFACE / "js" / "app" / "models" / "upload-name.js"
DROP = st.REPO / "runtime" / "drop.py"

# The corpus of Step 4's table: (chosen name, the plain name the page sends).
TABLE = [
    ("Relat\u00f3rio final (1).pdf", "Relatorio-final-1.pdf"),
    ("\u5831\u544a\u66f8.pdf", "file.pdf"),
    (".env", "env"),
    (".gitignore", "gitignore"),
    ("a" * 140 + ".pdf", "a" * 96 + ".pdf"),
    ("a" * 101, "a" * 100),
    ("Spring Prices.csv", "Spring-Prices.csv"),
    ("A\u00e7\u00e3o & Rea\u00e7\u00e3o \u2014 2024.xlsx", "Acao-Reacao-2024.xlsx"),
    ("a - b.txt", "a-b.txt"),
    ("photo.JPG ", "photo.JPG"),
    ("\U0001F389 party.png", "party.png"),
    ("..pdf", "file.pdf"),
    ("\uff52\uff45\uff50\uff4f\uff52\uff54.pdf", "report.pdf"),
    ("\ufb01le.txt", "file.txt"),
    ("", "file"),
    ("   ", "file"),
    (None, "file"),
    ("notes.txt", "notes.txt"),
    ("report.v2.final.docx", "report.v2.final.docx"),
    ("data.tar.gz", "data.tar.gz"),
    ("name.", "name."),
]

# The pieces of Step 4's random corpus, written as escapes.
PIECES = ["a", "Z", "9", ".", "-", "_", " ", "(", ")", "\u00e9", "\u00fc", "\u00e7", "\u00f1", "\u5831",
          "\U0001F389", "\u0301", "/", "\\", ":", "\x00", "\uff52", "\ufb01", "\u03a9"]

HEAD = (
    'import { plainFileName, UPLOAD_NAME } from "@JS@/app/models/upload-name.js";\n'
    "const ascii = (value) => JSON.stringify(value).replace(/[\\u007f-\\uffff]/g, (c) => \"\\\\u\" + c.charCodeAt(0).toString(16).padStart(4, \"0\"));\n"
)


def drop_pattern() -> str:
    return re.search(r'^NAME = re\.compile\(r"(.+)"\)$', DROP.read_text(encoding="utf-8"), re.M).group(1)


@needs_node
def test_a_chosen_name_is_made_plain_as_the_decision_says(tmp_path):
    body = HEAD + f"const pairs = {json.dumps(TABLE)};\n" + (
        "const out = pairs.map(([name, want]) => [name, plainFileName(name), want]);\nconsole.log(ascii(out));\n")
    got = run_node(tmp_path, body)
    for chosen, sent, want in got:
        assert sent == want, (chosen, sent, want)
    assert len(got) == len(TABLE)


@needs_node
def test_the_plain_name_rule_is_the_services_and_the_drops(tmp_path):
    assert service.UPLOAD_NAME.pattern == "[A-Za-z0-9][A-Za-z0-9._-]{0,99}"
    assert drop_pattern() == service.UPLOAD_NAME.pattern
    got = run_node(tmp_path, HEAD + "console.log(ascii(UPLOAD_NAME.source));\n")
    assert got == "^" + drop_pattern() + "$", got


@needs_node
def test_every_plain_name_passes_the_services_and_the_drops_check(tmp_path):
    body = HEAD + (
        f"const pieces = {json.dumps(PIECES)};\n"
        "let seed = 12345;\n"
        "const next = () => { seed = (Math.imul(seed, 1103515245) + 12345) >>> 0; return seed / 4294967296; };\n"
        "const out = [];\n"
        "for (let i = 0; i < 5000; i += 1) {\n"
        "  const count = Math.floor(next() * 161);\n"
        "  let name = \"\";\n"
        "  for (let j = 0; j < count; j += 1) name += pieces[Math.floor(next() * pieces.length)];\n"
        "  out.push([name, plainFileName(name)]);\n"
        "}\n"
        "console.log(ascii(out));\n"
    )
    pairs = run_node(tmp_path, body)
    assert len(pairs) == 5000
    drop = re.compile(drop_pattern())
    for given, sent in pairs:
        assert service.UPLOAD_NAME.fullmatch(sent), (given, sent)
        assert drop.fullmatch(sent), (given, sent)
        if service.UPLOAD_NAME.fullmatch(given):
            assert sent == given, (given, sent)


def test_the_module_is_pure():
    text = MODULE.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert not re.search(r"^\s*import\b", text, re.M)
    for marker in ("document.", "window.", "fetch("):
        assert marker not in text, marker
