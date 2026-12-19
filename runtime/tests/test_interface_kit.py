"""Tests of the interface's test kit (runtime/tests/interface_kit.py, package K-1 of the new interface).

The old page's test files are deleted with it (package X-1). The tests that stay take their shared helpers (the paths, the Node
check, the fake documents and the four Node runners) from the kit, never from one of those files. This file guards that: no kept
file imports a test file X-1 deletes, and the failure lists each import line. It also checks that the kit's four runners work on
their own, and that the one fake document the kit copies from a file it does not replace is still the same text while that file
is there. No browser, no model and no service.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_kit.py
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

import standin_tree as st
from interface_kit import (FAKE_DOM, SCENE_DOM, LOBBY_EXTRA, ADJUSTMENTS_EXTRA, needs_node,
                           run_adjustments_node, run_floor_node, run_lobby_node, run_plates_node)

TESTS = Path(__file__).resolve().parent

# The test files X-1 deletes with the old page (the plan's section 7.2, "Delete at X-1": 43 files).
DELETED = frozenset({
    "test_interface_adj_b1", "test_interface_adjustments", "test_interface_caps_billing", "test_interface_cards_fields",
    "test_interface_control", "test_interface_floor", "test_interface_flows", "test_interface_language", "test_interface_live",
    "test_interface_lobby", "test_interface_msg3c", "test_interface_office", "test_interface_parallel", "test_interface_phone_sheet",
    "test_interface_plates_meters", "test_interface_r4_building", "test_interface_r4_city", "test_interface_r4_control",
    "test_interface_r4_d2", "test_interface_r4_floor", "test_interface_r4_frame", "test_interface_r4_lobby", "test_interface_r4_nav",
    "test_interface_r4_p1", "test_interface_r4_p2", "test_interface_r4_p3", "test_interface_r4_routing", "test_interface_resolved_said",
    "test_interface_scene", "test_interface_scene_feedback", "test_interface_scene_owl_pick", "test_interface_scene_r4",
    "test_interface_scene_r4_rooms", "test_interface_scene_r4_server", "test_interface_scene_round2", "test_interface_scene_round3",
    "test_interface_scene_seats", "test_interface_small_fixes", "test_interface_sources", "test_interface_steps_brake",
    "test_interface_stop_task", "test_interface_tasks_tab", "test_interface_token_prompt",
})
SKIP_DIRS = {"node_modules", "__pycache__", "venv"}
IMPORT_MODULE = re.compile(r"""import_module\(\s*["'](test_interface_[a-z0-9_]+)["']""")


def kept_python_files() -> list[Path]:
    """Every Python file of the repository that names a test_interface_ module and is not one X-1 deletes."""
    found = []
    for path in st.REPO.rglob("*.py"):
        parts = path.relative_to(st.REPO).parts
        if SKIP_DIRS.intersection(parts) or any(part.startswith(".") for part in parts) or path.stem in DELETED:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if "test_interface_" in text:
            found.append(path)
    return sorted(found)


def imports_of_deleted(path: Path, root: Path = st.REPO) -> list[str]:
    """The lines of `path` that import a test file X-1 deletes, as "<path from root>:<line>: <the line>", in line order."""
    name = path.relative_to(root)
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    hits = []
    for node in ast.walk(ast.parse(text, filename=str(path))):
        if isinstance(node, ast.Import):
            names = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module.split(".")[0]]
        else:
            continue
        if DELETED.intersection(names):
            hits.append((node.lineno, f"{name}:{node.lineno}: {lines[node.lineno - 1].strip()}"))
    for number, line in enumerate(lines, start=1):
        match = IMPORT_MODULE.search(line)
        if match and match.group(1) in DELETED:
            hits.append((number, f"{name}:{number}: {line.strip()}"))
    return [hit for _, hit in sorted(hits)]


def test_the_list_of_deleted_test_files_is_the_plans_43():
    assert len(DELETED) == 43
    assert all(name.startswith("test_interface_") for name in DELETED)


def test_no_kept_file_imports_a_test_file_that_the_switch_deletes():
    files = kept_python_files()
    assert TESTS / "test_interface_blocks.py" in files and TESTS / "test_interface_kit.py" in files
    hits = [hit for path in files for hit in imports_of_deleted(path)]
    assert not hits, "these kept files import a test file X-1 deletes; import the helper from interface_kit instead:\n" + "\n".join(hits)


def test_the_guard_finds_each_form_of_import(tmp_path):
    planted = tmp_path / "test_planted.py"
    planted.write_text(
        "import test_interface_floor as floor_tests\n"
        "from test_interface_lobby import run_node\n"
        "def f():\n"
        "    from test_interface_scene import FAKE_DOM\n"
        "    return importlib.{call}('test_interface_live')\n"
        "from test_interface_blocks import run_node as kept\n"
        "import interface_kit\n".format(call="import_module"),
        encoding="utf-8")
    hits = imports_of_deleted(planted, tmp_path)
    assert [hit.split(":")[1] for hit in hits] == ["1", "2", "4", "5"], hits


def test_the_scene_fake_document_is_the_one_its_old_file_holds_while_that_file_is_there():
    scene = TESTS / "test_interface_scene.py"
    if not scene.is_file():
        pytest.skip("test_interface_scene.py is deleted (X-1): the kit's copy is the only one")
    tree = ast.parse(scene.read_text(encoding="utf-8"))
    values = [node.value.value for node in tree.body if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
              and any(isinstance(t, ast.Name) and t.id == "FAKE_DOM" for t in node.targets)]
    assert values == [SCENE_DOM]


def test_the_fake_documents_differ_where_the_runners_need_them_to():
    assert "export function find(root, selector)" in FAKE_DOM and "export { FakeNode };" in SCENE_DOM
    assert "export const find = (root, pick)" in LOBBY_EXTRA and "export const where = (root, pick)" in ADJUSTMENTS_EXTRA
    assert "export const find =" not in ADJUSTMENTS_EXTRA and '"dataset"' in ADJUSTMENTS_EXTRA


BODY = r"""
import { kindWord } from "@JS@/format.js";
import * as fake from "@FAKE@";
const node = document.createElement("div");
node.classList.add("probe");
node.append(document.createElement("span"));
console.log(JSON.stringify({ kind: typeof kindWord, exports: Object.keys(fake).sort(), tag: node.tagName, children: node.children.length }));
"""


@needs_node
def test_the_floor_runner_writes_the_floor_fake_document(tmp_path):
    got = run_floor_node(tmp_path, BODY)
    assert got["kind"] == "function" and got["tag"] == "DIV" and got["children"] == 1
    assert {"FakeNode", "settle", "find", "all", "text"} <= set(got["exports"])


@needs_node
def test_the_lobby_runner_writes_the_frame_fake_document_with_the_lobbys_additions(tmp_path):
    got = run_lobby_node(tmp_path, BODY)
    assert got["kind"] == "function" and got["tag"] == "DIV" and got["children"] == 1
    assert {"FakeNode", "accessibleName", "click", "press", "textOf", "find", "byClass"} <= set(got["exports"])


@needs_node
def test_the_adjustments_runner_renames_the_lobbys_find_to_where(tmp_path):
    got = run_adjustments_node(tmp_path, BODY)
    assert got["kind"] == "function" and got["tag"] == "DIV" and got["children"] == 1
    assert {"FakeNode", "find", "where", "byClass", "click"} <= set(got["exports"])


@needs_node
def test_the_plates_runner_writes_the_floor_fake_document_or_the_one_it_is_given(tmp_path):
    got = run_plates_node(tmp_path, BODY)
    assert {"settle", "all"} <= set(got["exports"]) and "accessibleName" not in got["exports"]
    other = tmp_path / "other"
    other.mkdir()
    got = run_plates_node(other, BODY, SCENE_DOM)
    assert {"FakeNode", "accessibleName"} == set(got["exports"])
