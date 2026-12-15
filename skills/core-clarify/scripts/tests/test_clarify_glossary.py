"""Tests for `clarify.py glossary`: the project's glossary of business terms.

Run: uv run --with pytest pytest skills/core-clarify/scripts/tests/test_clarify_glossary.py

Offline; every name and figure is fictional.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SCRIPT = ROOT / "skills/core-clarify/scripts/clarify.py"
INIT = ROOT / "skills/core-project-init/scripts/init_project.py"
CAP = "the glossary holds 30 terms or 5,000 characters: ask the user which term to remove"
LANG_ERR = "the glossary does not exist yet: pass --language <the brief's Language tag>"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=60)
    return p.returncode, (json.loads(p.stdout) if p.stdout.strip().startswith("{") else None), p.stderr


def entries(tmp_path, items, name="entries.json"):
    f = tmp_path / name
    f.write_text(json.dumps(items), encoding="utf-8")
    return str(f)


def glossary(tmp_path, items, *extra, language="en"):
    g = tmp_path / "docs/product/glossary.md"
    args = ["glossary", "--file", str(g), "--entries", entries(tmp_path, items), "--date", "2026-12-04"]
    if language:
        args += ["--language", language]
    return g, run(*args, *extra)


CREDIT = {"term": "credit", "means": "A prepaid balance a customer buys and spends on orders", "avoid": ["refund"]}
SEAT = {"term": "Seat", "means": "One named person who may sign in to a workspace", "avoid": []}


def test_create_from_template_and_check(tmp_path):
    g, (code, data, _) = glossary(tmp_path, [CREDIT])
    assert code == 0 and data["added"] == 1 and data["terms"] == 1
    text = g.read_text(encoding="utf-8")
    assert text.startswith("# Glossary\n\n- Owner: core-clarify\n- Language: en\n- Status: draft\n- Date: 2026-12-04\n")
    assert "| credit | A prepaid balance a customer buys and spends on orders | refund | 2026-12-04 |" in text
    code, data, _ = run("glossary", "--file", str(g), "--check")
    assert code == 0 and data["terms"] == 1 and data["chars"] == len(text)


def test_missing_language_creates_nothing(tmp_path):
    g, (code, data, _) = glossary(tmp_path, [CREDIT], language=None)
    assert code == 1 and data["errors"] == [LANG_ERR]
    assert not g.exists()


def test_rows_sorted_changed_removed(tmp_path):
    g, (code, data, _) = glossary(tmp_path, [SEAT, CREDIT])
    assert code == 0 and data["added"] == 2
    rows = [l.split("|")[1].strip() for l in g.read_text(encoding="utf-8").splitlines() if l.startswith("| ") and "---" not in l][1:]
    assert rows == ["credit", "Seat"]
    new = {"term": "CREDIT", "means": "A balance bought in packs and spent on orders only", "avoid": ["refund", "voucher"]}
    _, (code, data, _) = glossary(tmp_path, [new])
    assert code == 0 and data["changed"] == 1 and data["added"] == 0 and data["terms"] == 2
    text = g.read_text(encoding="utf-8")
    assert "| CREDIT | A balance bought in packs and spent on orders only | refund, voucher | 2026-12-04 |" in text
    assert "| credit |" not in text
    _, (code, data, _) = glossary(tmp_path, [{"term": "seat", "remove": True}])
    assert code == 0 and data["removed"] == 1 and data["terms"] == 1
    before = g.read_bytes()
    _, (code, data, _) = glossary(tmp_path, [{"term": "nothing", "remove": True}])
    assert code == 1 and "not in the glossary" in data["errors"][0]
    assert g.read_bytes() == before


def test_refusals_leave_the_file_byte_equal(tmp_path):
    g, (code, _, _) = glossary(tmp_path, [CREDIT])
    assert code == 0
    before = g.read_bytes()
    bad = [
        {"term": "pack", "means": "Ten | twenty five dollars of credit", "avoid": []},
        {"term": "pack\nsize", "means": "The amount of dollars in one credit pack", "avoid": []},
        {"term": "pack", "means": "The amount of dollars" + chr(0x200B) + " in one credit pack", "avoid": []},
        {"term": "pack", "means": "x" * 201, "avoid": []},
        {"term": "pack", "means": "short", "avoid": []},
        {"term": "p" * 41, "means": "The amount of dollars in one credit pack", "avoid": []},
        {"term": "pack", "means": "The amount of dollars in one credit pack", "avoid": ["a" * 81]},
    ]
    for item in bad:
        _, (code, data, _) = glossary(tmp_path, [item])
        assert code == 1 and data["errors"], item
        assert g.read_bytes() == before, item
    full = [{"term": f"term{i:02d}", "means": "A meaning that is long enough to count", "avoid": []} for i in range(30)]
    _, (code, data, _) = glossary(tmp_path, full)  # 31 terms with the existing one
    assert code == 1 and data["errors"] == [CAP]
    assert g.read_bytes() == before
    big = [{"term": f"t{i}", "means": "m" * 200, "avoid": ["a" * 40, "b" * 38]} for i in range(24)]
    _, (code, data, _) = glossary(tmp_path, big)
    assert code == 1 and data["errors"] == [CAP]
    assert g.read_bytes() == before


def test_state_registration(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "package.json").write_text('{"name": "lumen-notes"}\n', encoding="utf-8")
    r = subprocess.run([sys.executable, str(INIT), "--root", str(proj), "--apply", "--name", "Lumen Notes",
                        "--autonomy", "every-phase"], capture_output=True, text=True)
    state = proj / "docs/workbench/state.md"
    assert state.exists(), r.stdout + r.stderr
    original = state.read_text(encoding="utf-8").splitlines()
    g = proj / "docs/product/glossary.md"
    args = ["glossary", "--file", str(g), "--entries", entries(tmp_path, [CREDIT]), "--language", "en",
            "--state", str(state), "--date", "2026-12-04"]
    code, data, _ = run(*args)
    assert code == 0 and data["registered"] is True
    row = "| docs/product/glossary.md | core-clarify | draft | 2026-12-04 |"
    lines = state.read_text(encoding="utf-8").splitlines()
    assert lines.count(row) == 1 and [l for l in lines if l != row] == original
    args[args.index("2026-12-04")] = "2026-12-05"
    code, data, _ = run(*args)
    assert code == 0
    again = state.read_text(encoding="utf-8").splitlines()
    assert "| docs/product/glossary.md | core-clarify | draft | 2026-12-05 |" in again
    assert len([l for l in again if "docs/product/glossary.md" in l]) == 1 and len(again) == len(lines)
    code, data, _ = run("glossary", "--file", str(g), "--entries", entries(tmp_path, [SEAT]),
                        "--state", str(tmp_path / "missing.md"), "--date", "2026-12-04")
    assert code == 0 and data["registered"] is False and data["warnings"]


def test_state_artifact_still_registers_a_brief(tmp_path):
    state = tmp_path / "state.md"
    state.write_text("# Workbench state\n\n## Artifacts\n\n| Artifact | Owner skill | Status | Updated |\n"
                     "|----------|-------------|--------|---------|\n| a.md | existing | approved | 2026-01-01 |\n\n"
                     "## Decisions\n\n- 2026-01-01: Keep it. (user)\n", encoding="utf-8")
    code, data, _ = run("state", "--state", str(state), "--artifact", "docs/workbench/briefs/x.md", "--date", "2026-12-04")
    assert code == 0 and data["artifact_registered"] is True
    text = state.read_text(encoding="utf-8")
    assert "| a.md | existing | approved | 2026-01-01 |\n| docs/workbench/briefs/x.md | core-clarify | draft | 2026-12-04 |\n" in text
    bare = tmp_path / "bare.md"
    bare.write_text("# Workbench state\n", encoding="utf-8")
    code, data, _ = run("state", "--state", str(bare), "--artifact", "b.md")
    assert code == 0 and data["artifact_registered"] is False and data["warnings"]


def test_check_names_the_broken_line(tmp_path):
    g, (code, _, _) = glossary(tmp_path, [CREDIT, SEAT])
    assert code == 0
    lines = g.read_text(encoding="utf-8").split("\n")
    i = next(k for k, l in enumerate(lines) if l.startswith("| credit"))
    lines[i] = "| credit | broken row |"
    g.write_text("\n".join(lines), encoding="utf-8")
    code, data, _ = run("glossary", "--file", str(g), "--check")
    assert code == 1 and any(e.startswith(f"line {i + 1}:") for e in data["errors"])
    # a write refuses too, and leaves the broken file as it is
    before = g.read_bytes()
    _, (code, data, _) = glossary(tmp_path, [SEAT])
    assert code == 1 and g.read_bytes() == before


def test_shell_text_is_stored_literally(tmp_path):
    item = {"term": "pack", "means": "A set of $(touch pwned) dollars of credit `id`", "avoid": []}
    g, (code, _, _) = glossary(tmp_path, [item])
    assert code == 0
    assert "$(touch pwned)" in g.read_text(encoding="utf-8")
    assert not list(tmp_path.rglob("pwned")) and not (Path.cwd() / "pwned").exists()
