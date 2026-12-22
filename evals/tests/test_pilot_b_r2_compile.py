"""Offline tests of the round-2 compile of the path B pilot (evals/pilots/path-b/round-2/compile.py, R2-C).

Run from the repository root:
    python3 scripts/test_slots.py -- uv run --with pytest==9.1.1 --with pytest-xdist==3.8.0 pytest -q \
        -n "$(python3 scripts/test_slots.py --workers)" evals/tests/test_pilot_b_r2_compile.py

The file loads compile.py by its path. No model, no network and no runtime operation is used: each project is a copy
of a task's fixture, with git, in a temporary folder."""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / "evals" / "pilots" / "path-b"
R2 = PILOT / "round-2"
TASKS = PILOT / "tasks"
sys.path.insert(0, str(ROOT / "runtime"))

_spec = importlib.util.spec_from_file_location("pilot_b_r2_compile", R2 / "compile.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

TASK_IDS = ["T1", "T2", "T3", "T4", "T5"]
ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def commit(project):
    for args in (["init", "-q"], ["add", "-A"],
                 ["-c", "user.name=t", "-c", "user.email=t@t.example", "-c", "commit.gpgsign=false",
                  "commit", "-q", "-m", "fixture"]):
        subprocess.run(["git"] + args, cwd=project, check=True, env=ENV)


def project_of(task, tmp_path, name=None):
    dest = tmp_path / (name or task)
    shutil.copytree(TASKS / task / "fixture", dest)
    commit(dest)
    return dest


def load(task, name):
    with open(TASKS / task / name, encoding="utf-8") as f:
        return json.load(f)


def plain_project(tmp_path, files):
    project = tmp_path / "plain"
    for rel, text in files.items():
        path = project / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    commit(project)
    return project


# 1 ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("task", TASK_IDS)
def test_regression_against_round_one(task, tmp_path):
    expected = load(task, "expected.json")
    key = load(task, "key.json")
    view = C.view_of(str(project_of(task, tmp_path)))
    got = C.compile(view, C.ROOT, key["expected_targets"], accept=expected["report"]["accepted"], name=f"pb-{task.lower()}-0")
    assert got["flow"] == expected["flow"]
    for field in ("closure_sha256", "nodes", "skills", "slug", "dependents", "accepted"):
        assert got["report"][field] == expected["report"][field], field


# 2, 3 ------------------------------------------------------------------------------------------------------------

HIDDEN = {
    "T1": {"brand": "unmet-row", "website": "document-before-code-writes-tracked"},
    "T2": {"brand": "unmet-row", "website": "document-before-code-writes-tracked"},
    "T3": {"brand": "unmet-row", "short-video": "unmet-row"},
    "T4": {"brand": "unmet-row", "short-video": "unmet-row"},
    "T5": {"brand": "unmet-row"},
}
COUNTS = {"T1": 99, "T2": 126, "T3": 38, "T4": 37, "T5": 62}


@pytest.mark.parametrize("task", TASK_IDS)
def test_hidden_presets(task, tmp_path):
    view = C.view_of(str(project_of(task, tmp_path)))
    assert C.hidden_presets(view) == HIDDEN[task]


@pytest.mark.parametrize("task", TASK_IDS)
def test_target_counts(task, tmp_path):
    view = C.view_of(str(project_of(task, tmp_path)))
    assert len(C.targets(view)) == COUNTS[task]
    assert not {"preset:" + n for n in HIDDEN[task]} & {t["id"] for t in C.targets(view)}


# 4 ---------------------------------------------------------------------------------------------------------------

BANNED = {"doc:docs/brand/profile.md", "doc:docs/brand/video-identity.md", "doc:docs/delivery/repo-baseline.md",
          "doc:docs/engineering/architecture.md", "doc:docs/engineering/codebase-map.md",
          "new:docs/security/audit-<date>.md=<slug>"}


@pytest.mark.parametrize("task", TASK_IDS)
def test_no_unrunnable_owner(task, tmp_path):
    view = C.view_of(str(project_of(task, tmp_path)))
    ids = {t["id"] for t in C.targets(view)}
    assert not ids & BANNED
    F = C.facts(C.ROOT)
    unrunnable = {s for s, f in F.items() if not (ROOT / "skills" / s / "evals" / "runtime-manifest.json").is_file()}
    assert unrunnable == {s for s, f in F.items() if not f["runnable"]}
    for e in C._table(view, C.ROOT, F):
        assert e.get("owner") not in unrunnable


# 5, 6 ------------------------------------------------------------------------------------------------------------

def test_hidden_preset_is_refused(tmp_path):
    view = C.view_of(str(project_of("T4", tmp_path)))
    with pytest.raises(C.CompileError) as e:
        C.compile(view, C.ROOT, ["preset:brand"], name="pb-t4-0")
    assert e.value.code == "not-a-member"


def test_unrunnable_owner_is_never_pulled(tmp_path):
    view = C.view_of(str(project_of("T4", tmp_path)))
    with pytest.raises(C.CompileError) as e:
        C.compile(view, C.ROOT, ["doc:docs/brand/voice.md"], name="pb-t4-0")
    assert e.value.code == "unmet-row"
    assert "docs/brand/profile.md" in e.value.args[0]


# 7, 7b -----------------------------------------------------------------------------------------------------------

def test_order_by_declared_inputs_in_a_real_closure(tmp_path):
    project = project_of("T4", tmp_path, "t4b")
    path = project / "docs" / "brand" / "profile.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('# Profile\n\n## Samples\n\n- "We fire on Thursdays." (written by the owner)\n', encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=project, check=True, env=ENV)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t.example", "-c", "commit.gpgsign=false",
                    "commit", "-q", "-m", "profile"], cwd=project, check=True, env=ENV)
    view = C.view_of(str(project))
    got = C.compile(view, C.ROOT, ["preset:market-positioning", "preset:brand"], name="pb-t4-1")
    keys = [t["key"] for t in got["flow"]["tasks"]]
    assert keys == ["market-positioning-market", "market-positioning-positioning", "brand-strategy", "brand-name",
                    "brand-voice", "brand-identity", "brand-guidelines"]
    by = {t["key"]: t for t in got["flow"]["tasks"]}
    assert "market-positioning-positioning" in by["brand-strategy"]["depends_on"]


def test_soft_constraints_never_block_a_required_one():
    nodes = [{"key": "A", "writes": ["docs/a.md"], "reads": ["docs/c.md"]},
             {"key": "B", "writes": ["docs/b.md"], "reads": ["docs/a.md"]},
             {"key": "C", "writes": ["docs/c.md"], "reads": ["docs/b.md"]}]
    constraints = {("C", "A")}
    C._soft_constraints(nodes, constraints)
    assert constraints == {("C", "A"), ("A", "B")}


def test_soft_pass_runs_after_the_required_row_loop(tmp_path, monkeypatch):
    project = project_of("T4", tmp_path, "t4c")
    path = project / "docs" / "brand" / "profile.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# Profile\n\n## Samples\n\n- one\n", encoding="utf-8")
    view = C.view_of(str(project))
    calls = {"topological": 0, "at_soft": []}
    real_top, real_soft = C._topological, C._soft_constraints

    def top(*a, **k):
        calls["topological"] += 1
        return real_top(*a, **k)

    def soft(*a, **k):
        calls["at_soft"].append(calls["topological"])
        return real_soft(*a, **k)

    order = []
    real_pin = C._pin_met_rows

    def pin(*a, **k):
        order.append("pin")
        return real_pin(*a, **k)

    def soft_logged(*a, **k):
        order.append("soft")
        return soft(*a, **k)

    monkeypatch.setattr(C, "_topological", top)
    monkeypatch.setattr(C, "_soft_constraints", soft_logged)
    monkeypatch.setattr(C, "_pin_met_rows", pin)
    C.compile(view, C.ROOT, ["preset:market-positioning", "preset:brand"], name="pb-t4-1")
    assert calls["at_soft"] and calls["at_soft"][0] >= 1
    assert order[:2] == ["pin", "soft"]          # every met required row is pinned before the soft pass
    assert calls["topological"] > calls["at_soft"][0]       # and the order is made again after it


def test_a_met_required_row_is_pinned_before_the_soft_pass():
    """REVIEW-R2C m1: B needs docs/p.md from A only; the soft pass must not put B before A."""
    nodes = [{"key": "A", "writes": ["docs/p.md"], "reads": ["docs/r.md", "docs/t.md"]},
             {"key": "B", "writes": ["docs/r.md", "docs/s.md"], "reads": ["docs/p.md"]},
             {"key": "X", "writes": ["docs/t.md"], "reads": ["docs/s.md"]}]
    start = {n["key"]: i for i, n in enumerate(nodes)}
    constraints = set()
    order = C._topological(nodes, constraints, start)
    assert [n["key"] for n in order] == ["A", "B", "X"]
    place = {n["key"]: i for i, n in enumerate(order)}
    C._pin_met_rows([(nodes[1], [nodes[0]])], place, constraints)
    assert constraints == {("A", "B")}
    C._soft_constraints(order, constraints)
    final = [n["key"] for n in C._topological(order, constraints, start)]
    assert final.index("A") < final.index("B")


# 8 ---------------------------------------------------------------------------------------------------------------

NOTES = """- preset:build-feature — Build a feature, to its pull request. Writes docs/product/specs/<feature>.md and docs/engineering/designs/<feature>.md. Changes code; ends at a pull request.
- preset:fix-bug — Fix a bug, to its pull request. Writes no document. Changes code; ends at a pull request.
- preset:market-positioning — Market and positioning. Writes docs/business/market.md, docs/business/icp.md and docs/business/positioning.md.
- preset:website — Website. Writes docs/product/prd.md, docs/product/specs/<feature>.md, docs/design/flows.md, docs/design/design-system.md, docs/design/briefs/<artifact>.md, docs/design/results/<artifact>.md and docs/design/handoff/<screen>.md. Changes code."""


def test_preset_notes_on_t4(tmp_path):
    view = C.view_of(str(project_of("T4", tmp_path)))
    prompt = C.pick_prompt("r", C.targets(view))
    lines = [l for l in prompt.splitlines() if re.match(r"- preset:(build-feature|fix-bug|market-positioning|website) ", l)]
    assert lines == NOTES.splitlines()


def test_exists_note_and_the_runnable_filter_of_presets(tmp_path):
    project = project_of("T4", tmp_path, "t4d")
    market = project / "docs" / "business" / "market.md"
    market.parent.mkdir(parents=True, exist_ok=True)
    market.write_text("# Market\n", encoding="utf-8")
    view = C.view_of(str(project))
    note = next(t["note"] for t in C.targets(view) if t["id"] == "preset:market-positioning")
    assert note == ("Market and positioning. Writes docs/business/market.md (exists), docs/business/icp.md and "
                    "docs/business/positioning.md.")
    F = C.facts(C.ROOT)

    def flow(skill):
        return {"flow": "own-flow", "title": "Own flow", "tasks": [
            {"key": "one", "skill": skill, "title": "One", "text": "do it", "depends_on": [], "milestone": False}]}

    for skill, listed in (("brand-strategy", True), ("brand-profile", False)):
        extra = project / "docs" / "workbench" / "flows"
        extra.mkdir(parents=True, exist_ok=True)
        (extra / "own-flow.json").write_text(json.dumps(flow(skill)), encoding="utf-8")
        assert ("own-flow" in C._presets(C.view_of(str(project)), C.ROOT, F)) is listed, skill


# 9 ---------------------------------------------------------------------------------------------------------------

TAIL = """
How to choose:
1. A preset is a whole process: it writes every document its line lists, and changes code when its line says so. Pick a preset only when the request asks for that whole process. When the request asks only for some of the documents a preset writes, pick their doc, section or new targets instead.
2. A doc target changes that whole document; a section target (path#heading) changes only that section.
3. A new target writes one new document. Write one new line for each document to be written, each with its own slug: copy the line and replace <slug> with a short name of lowercase letters, digits and hyphens.
4. Pick every target the request needs and none it does not need. Doc, section and new targets may be picked together with a preset.
5. Pick a doc or section target only when the request asks to change what that document says. A document the request only reads from is not a target, and neither is a document that another picked target only records something in: that target's own step records it.

Reply in exactly this form and nothing else:
Targets:
- <target>
- <target>
Reason: <one line>"""


def test_rule_five_names_no_task_word():
    rule = next(l for l in TAIL.splitlines() if l.startswith("5. "))
    for word in ("post", "calendar", "wholesale", "positioning", "colour", "page", "bug"):
        assert word not in rule.lower(), word


def test_prompt_tail():
    prompt = C.pick_prompt("r", [])
    assert prompt.endswith(TAIL)
    for text in ("fewest", "Example", "docs/brand/identity.md", "site/wholesale.html", "orders/pricing.py",
                 "docs/business/", "docs/marketing/content/"):
        assert text not in prompt


# 9b --------------------------------------------------------------------------------------------------------------

def test_named_documents_on_the_tasks(tmp_path):
    docs = {}
    for task in TASK_IDS:
        project = project_of(task, tmp_path)
        request = load(task, "task.json")["request"]
        docs[task] = C.named_documents(request, str(project), C.view_of(str(project)))
    assert [p for p, _ in docs["T5"]] == ["docs/marketing/calendar.md"]
    text = docs["T5"][0][1]
    source = (TASKS / "T5" / "fixture" / "docs" / "marketing" / "calendar.md").read_text(encoding="utf-8").splitlines()
    assert len(text.splitlines()) == 29 == len(source)
    assert text.splitlines() == [l[:200] for l in source]
    row4 = next(l for l in source if re.match(r"\|?\s*4\b", l) or l.startswith("4"))
    assert row4[:200] in C.pick_prompt("r", [], docs["T5"])
    assert [p for p, _ in docs["T2"]] == ["docs/product/specs/website.md"]
    spec = (TASKS / "T2" / "fixture" / "docs" / "product" / "specs" / "website.md").read_text(encoding="utf-8").splitlines()
    assert len(spec) > 60
    assert docs["T2"][0][1] == "\n".join(l[:200] for l in spec[:60])
    for task in ("T1", "T3", "T4"):
        assert docs[task] == []


def test_named_documents_limits(tmp_path):
    project = plain_project(tmp_path, {
        "docs/alpha.md": ("x" * 100 + "\n") * 40,
        "docs/beta.md": ("y" * 100 + "\n") * 40,
        "docs/gamma-extra.md": "no\n",
        "docs/delta.md": "small\n",
        "docs/workbench/state.md": "state\n",
        "docs/workbench/delta.md": "no\n"})
    view = C.view_of(str(project))
    got = C.named_documents("alpha beta delta state", str(project), view)
    assert [p for p, _ in got] == ["docs/alpha.md", "docs/beta.md", "docs/delta.md"]
    assert got[2][1] == "(not shown: over the size limit)"
    assert got[0][1] != "(not shown: over the size limit)"
    assert got[1][1] == "(not shown: over the size limit)"
    assert C.named_documents("alpha gamma", str(project), view) == [("docs/alpha.md", got[0][1])]
    long = plain_project(tmp_path / "x", {"docs/a.md": "z" * 500 + "\n"})
    assert len(C.named_documents("a", str(long), C.view_of(str(long)))[0][1]) == 200


def test_named_documents_plural_rule(tmp_path):
    project = plain_project(tmp_path, {"docs/post.md": "# Post\n", "docs/notes.md": "# Notes\n"})
    view = C.view_of(str(project))
    assert [p for p, _ in C.named_documents("write the posts", str(project), view)] == ["docs/post.md"]
    assert C.named_documents("add a note", str(project), view) == []
    assert [p for p, _ in C.named_documents("add the notes", str(project), view)] == ["docs/notes.md"]


# 10 --------------------------------------------------------------------------------------------------------------

def test_repair_prompt():
    listing = [{"id": "doc:docs/a.md", "kind": "doc", "note": "exists"}]
    base = C.pick_prompt("req", listing)
    got = C.repair_prompt("req", listing, "r" * 5000, "not-a-member", "x: nope")
    assert got.startswith(base)
    assert "not-a-member" in got and "x: nope" in got
    assert "r" * 2000 in got and "r" * 2001 not in got


# 11 --------------------------------------------------------------------------------------------------------------

def test_bound_new(tmp_path):
    view = C.view_of(str(project_of("T2", tmp_path)))
    pick = "new:docs/product/specs/<feature>.md=wholesale"
    both = C.compile(view, C.ROOT, ["preset:build-feature", pick], name="pb-t2-0")
    assert both["report"]["bound_new"] == [pick]
    assert C.compile(view, C.ROOT, ["preset:build-feature"], name="pb-t2-0")["report"]["bound_new"] == []
    alone = C.compile(view, C.ROOT, [pick], name="pb-t2-0")
    assert alone["report"]["bound_new"] == []
    assert alone["report"]["slug"] == "pb-t2-0"


def test_no_unrunnable_dependent(tmp_path):
    project = plain_project(tmp_path, {
        "AGENTS.md": "# a\n", "docs/workbench/state.md": "# s\n",
        "docs/brand/strategy.md": "# S\n## Positioning\n", "docs/brand/identity.md": "# I\n",
        "docs/brand/video-identity.md": "# V\n", ".workbench-local/video/facts/a.md": "x\n"})
    view = C.view_of(str(project))
    got = C.compile(view, C.ROOT, ["doc:docs/brand/strategy.md"])
    assert got["report"]["dependents"] == ["brand-identity"]
    F = C.facts(C.ROOT)
    assert all(F[s]["runnable"] for s in got["report"]["dependents"])


# 12 --------------------------------------------------------------------------------------------------------------

def test_command(tmp_path):
    project = project_of("T5", tmp_path)
    run = lambda *a: subprocess.run([sys.executable, str(R2 / "compile.py"), "--project", str(project), *a],
                                    capture_output=True, text=True)
    done = run("--hidden")
    assert done.returncode == 0 and json.loads(done.stdout) == {"brand": "unmet-row"}
    refused = run("--pick", "preset:brand")
    assert refused.returncode == 3
    assert "not-a-member" in refused.stderr


# 13 --------------------------------------------------------------------------------------------------------------

def test_round_one_is_untouched():
    rule = (PILOT / "RULE.md").read_text(encoding="utf-8")
    for name in ("compile.py", "preset_fixes.json"):
        digest = hashlib.sha256((PILOT / name).read_bytes()).hexdigest()
        assert digest in rule, name
    assert (R2 / "preset_fixes.json").read_bytes() == (PILOT / "preset_fixes.json").read_bytes()
