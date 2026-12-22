"""Offline tests of the frozen compile of the path B pilot (evals/pilots/path-b/compile.py).

Run from the repository root:
    python3 scripts/test_slots.py -- uv run --with pytest==9.1.1 --with pytest-xdist==3.8.0 pytest -q \
        -n "$(python3 scripts/test_slots.py --workers)" evals/tests/test_pilot_b_compile.py

The file loads compile.py by its path. No model, no network and no runtime operation is used: the project views are
built in a temporary folder, with git, from fictional files."""
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
COMPILE_PY = ROOT / "evals" / "pilots" / "path-b" / "compile.py"
sys.path.insert(0, str(ROOT / "runtime"))
import flow_files  # noqa: E402
import plan  # noqa: E402
import skill_meta  # noqa: E402

_spec = importlib.util.spec_from_file_location("pilot_b_compile", COMPILE_PY)
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

PRESETS = ["brand", "build-feature", "fix-bug", "improve-code", "market-positioning", "new-project",
           "short-video", "website"]


def make_project(tmp_path, extra=None, headings=None, name="proj", track=True):
    """A fictional project with AGENTS.md and the state file, the `extra` files, a git commit; its view."""
    project = tmp_path / name
    files = {"AGENTS.md": "# Crumb and Co\n## Commands\n", "docs/workbench/state.md": "# State\n"}
    files.update(extra or {})
    for rel, text in files.items():
        if rel.endswith(".md") and text == "":
            text = "# t\n" + "".join(f"## {h}\n" for h in (headings or {}).get(rel, []))
        path = project / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    subprocess.run(["git", "add", "-A"], cwd=project, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t.example", "commit", "-q", "-m", "start"],
                   cwd=project, check=True)
    return project


def view(tmp_path, extra=None, headings=None, name="proj"):
    return C.view_of(str(make_project(tmp_path, extra, headings, name)))


def node_pairs(result):
    return [(n["key"], n["skill"]) for n in result["report"]["nodes"]]


def deps(result):
    return {t["key"]: t["depends_on"] for t in result["flow"]["tasks"]}


# ---- the closed facts ----------------------------------------------------------------------------------------

def test_skill_set_equals_default_pack():
    assert C.skill_set(str(ROOT)) == sorted(plan.resolve_pack("default", str(ROOT)))


def test_normal_and_same_artifact_agree_with_plan():
    names = C.skill_set(str(ROOT))
    declared = [skill_meta.declared(str(ROOT / "skills" / n)) for n in names]
    inputs = sorted({p for d in declared for p in d["inputs"]})
    outputs = sorted({p for d in declared for p in d["outputs"] + d["updates"]})
    for p in inputs + outputs:
        assert C.normal(p) == plan.normal(p)
    for i in inputs:
        for o in outputs:
            assert C.same_artifact(i, o) == plan.same_artifact(i, o), (i, o)


def test_rows_cover_flow_files():
    for name in C.skill_set(str(ROOT)):
        text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        inputs = skill_meta.declared(str(ROOT / "skills" / name))["inputs"]
        mine = C.required_cells(text, inputs)
        theirs = flow_files.required_rows(text, inputs)
        assert len(mine) == len(theirs), name
        assert {p for _, paths in mine for p in paths} == {p for row in theirs for p in row}, name


def rows_of(name):
    text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
    return C.pilot_rows(text, skill_meta.declared(str(ROOT / "skills" / name))["inputs"])


def test_c2_reading():
    assert rows_of("eng-code-review") == [["AGENTS.md"]]
    assert not any("docs/workbench/briefs/<topic>.md" in g for g in rows_of("product-prd"))
    assert rows_of("mkt-social-copy") == [["docs/brand/voice.md"]]
    assert rows_of("eng-implement") == [["docs/product/backlog.md", "docs/engineering/plans/<task>.md",
                                         "docs/engineering/reviews/<change>.md"], ["AGENTS.md"]]
    assert rows_of("brand-guidelines") == [["docs/brand/strategy.md"], ["docs/brand/voice.md"]]
    text = (ROOT / "skills" / "design-handoff" / "SKILL.md").read_text(encoding="utf-8")
    declared = skill_meta.declared(str(ROOT / "skills" / "design-handoff"))["inputs"]
    theirs = flow_files.required_rows(text, declared)
    assert ["docs/design/results/<artifact>.md"] in theirs
    assert ["docs/design/results/<artifact>.md"] in rows_of("design-handoff")


# ---- the targets ---------------------------------------------------------------------------------------------

def colour_view(tmp_path):
    extra = {p: "" for p in ("docs/brand/strategy.md", "docs/brand/voice.md", "docs/brand/identity.md",
                             "docs/brand/guidelines.md", "docs/design/design-system.md", "docs/design/flows.md")}
    return view(tmp_path, extra, {"docs/brand/identity.md": ["Colours", "Type"]})


def test_targets_presets(tmp_path):
    flows = tmp_path / "flows"
    base = view(tmp_path)
    got = [t["id"] for t in C.targets(base, str(ROOT)) if t["kind"] == "preset"]
    assert got == ["preset:" + n for n in PRESETS]
    flow = json.loads((ROOT / "flows" / "market-positioning.json").read_text(encoding="utf-8"))
    mine = dict(flow, flow="my-flow", title="Mine")
    pb = dict(flow, flow="pb-t1-1", title="Compiled")
    extra = {"docs/workbench/flows/my-flow.json": json.dumps(mine), "docs/workbench/flows/pb-t1-1.json": json.dumps(pb)}
    with_flows = view(tmp_path, extra, name="proj2")
    ids = [t["id"] for t in C.targets(with_flows, str(ROOT)) if t["kind"] == "preset"]
    assert "preset:my-flow" in ids and "preset:pb-t1-1" not in ids
    assert not flows.exists()


def test_targets_kinds(tmp_path):
    v = colour_view(tmp_path)
    t = C.targets(v, str(ROOT))
    by_id = {x["id"]: x for x in t}
    assert by_id["doc:docs/brand/identity.md"]["note"] == "exists"
    assert by_id["doc:docs/brand/identity.md#Colours"]["kind"] == "section"
    assert "doc:docs/brand/identity.md#Type" in by_id
    assert any(x["id"] == "new:docs/marketing/content/<post>.md=<slug>" for x in t)
    assert not any(x["id"].startswith("doc:docs/workbench/") for x in t)
    for x in t:
        if x["id"].startswith("new:"):
            assert not any(token in x["id"] for token in C.PER_TASK)
            assert x["note"]
    order = {"preset": 0, "doc": 1, "section": 2, "new": 3}
    assert [(order[x["kind"]], x["id"]) for x in t] == sorted((order[x["kind"]], x["id"]) for x in t)
    assert t == C.targets(v, str(ROOT))
    assert by_id["doc:docs/brand/name.md"]["note"] == "missing"


# ---- the prompt and the pick ---------------------------------------------------------------------------------

def test_pick_prompt_text():
    text = C.pick_prompt("Do it.", [{"id": "preset:brand", "kind": "preset", "note": "Brand"},
                                    {"id": "doc:a.md#H", "kind": "section", "note": ""}])
    assert "The request:\nDo it.\n\nThe targets:\n- preset:brand — Brand\n- doc:a.md#H\n\nHow to choose:" in text
    assert text.startswith("You decide what a request changes in a project.")
    assert text.endswith("Targets:\n- <target>\n- <target>\nReason: <one line>")


def test_parse_pick(tmp_path):
    v = colour_view(tmp_path)
    t = C.targets(v, str(ROOT))
    reply = ("```text\nTargets:\n- doc:docs/brand/identity.md#Colours — the colour section\n"
             "- new:docs/marketing/content/<post>.md=launch-day\nReason: because\n```")
    assert C.parse_pick(reply, t, v) == ["doc:docs/brand/identity.md#Colours",
                                         "new:docs/marketing/content/<post>.md=launch-day"]

    def code(reply_):
        with pytest.raises(C.PickError) as e:
            C.parse_pick(reply_, t, v)
        return e.value.code

    assert code("- a\nReason: x") == "no-targets-line"
    assert code("Targets:\n- preset:brand") == "no-reason-line"
    assert code("Targets:\nReason: x") == "empty"
    assert code("Targets:\n- preset:brand\n- preset:brand\nReason: x") == "duplicate-pick"
    assert code("Targets:\n- doc:docs/none.md\nReason: x") == "not-a-member"
    assert code("Targets:\n- new:docs/marketing/content/<post>.md=Bad_Slug\nReason: x") == "bad-slug"
    assert code("Targets:\n- new:docs/brand/identity.md=ab\nReason: x") == "not-a-member"
    assert code("Targets:\n- new:docs/marketing/content/<post>.md=\nReason: x") == "bad-slug"


def test_parse_pick_slug_exists(tmp_path):
    v = view(tmp_path, {"docs/marketing/content/mon-loaf.md": ""})
    t = C.targets(v, str(ROOT))
    with pytest.raises(C.PickError) as e:
        C.parse_pick("Targets:\n- new:docs/marketing/content/<post>.md=mon-loaf\nReason: x", t, v)
    assert e.value.code == "slug-exists"


# ---- the held-out shapes -------------------------------------------------------------------------------------

def test_shape_market_then_strategy(tmp_path):
    v = view(tmp_path, {"docs/business/notes.md": ""})
    r = C.compile(v, str(ROOT), ["preset:market-positioning", "doc:docs/brand/strategy.md"], name="pb-t1-1")
    assert node_pairs(r) == [("market", "biz-market-analysis"), ("positioning", "biz-icp-positioning"),
                             ("doc-1", "brand-strategy")]
    assert deps(r)["doc-1"] == ["positioning"]
    assert r["report"]["dependents"] == []
    assert r["report"]["predicted_interruptions"] == 2


def test_shape_colour_with_dependents(tmp_path):
    v = colour_view(tmp_path)
    r = C.compile(v, str(ROOT), ["doc:docs/brand/identity.md#Colours"], accept=["brand-guidelines", "design-system"],
                  name="pb-t2-1")
    assert node_pairs(r) == [("doc-1", "brand-identity"), ("dep-1", "brand-guidelines"), ("dep-2", "design-system")]
    assert deps(r)["dep-1"] == ["doc-1"] and deps(r)["dep-2"] == ["doc-1"]
    assert r["report"]["dependents"] == ["brand-guidelines", "design-system"]
    assert r["report"]["predicted_interruptions"] == 3   # design-system declares a side effect
    texts = {t["key"]: t["text"] for t in r["flow"]["tasks"]}
    assert texts["doc-1"].startswith('Update the section "## Colours" of docs/brand/identity.md')
    assert "docs/brand/identity.md, written by the earlier tasks of this request, changed." in texts["dep-1"]


def test_shape_build_feature(tmp_path):
    v = view(tmp_path, {"docs/product/backlog.md": "", "site/index.html": "<p>x</p>"})
    picks = ["preset:build-feature", "new:docs/product/specs/<feature>.md=wholesale"]
    r = C.compile(v, str(ROOT), picks, name="pb-t3-1")
    assert node_pairs(r) == [("spec", "product-feature-spec"), ("design", "eng-architecture"),
                             ("tests", "eng-unit-tests"), ("implement", "eng-implement"),
                             ("integration", "eng-integration-tests"), ("docs", "eng-docs"),
                             ("review", "eng-code-review"), ("pull-request", "ops-pull-request")]
    d = deps(r)
    assert "integration" in d["docs"] and "docs" in d["review"] and "review" in d["pull-request"]
    assert r["report"]["slug"] == "wholesale"
    # product-backlog reads the spec, but accepted it would be refused (a tracked writer no code task precedes): not offered
    assert r["report"]["dependents"] == [] and r["report"]["dependents_refused"] == ["product-backlog"]
    assert r["report"]["predicted_interruptions"] == 6
    fixes = json.loads((COMPILE_PY.parent / "preset_fixes.json").read_text(encoding="utf-8"))["build-feature"]["text"]
    texts = {t["key"]: t["text"] for t in r["flow"]["tasks"]}
    for key in ("docs", "review"):
        assert texts[key] == fixes[key].replace("<task>", "wholesale").replace("<change>", "wholesale")
    for t in r["flow"]["tasks"]:
        assert not any(token in t["text"] for token in ("<feature>", "<task>", "<change>"))


def test_shape_fix_bug(tmp_path):
    v = view(tmp_path, {"docs/product/backlog.md": "", "orders.py": "x = 1\n", "tests/test_orders.py": "x = 1\n"})
    r = C.compile(v, str(ROOT), ["preset:fix-bug"], name="pb-t4-1")
    assert node_pairs(r) == [("root-cause", "eng-root-cause"), ("tests", "eng-unit-tests"),
                             ("implement", "eng-implement"), ("review", "eng-code-review"),
                             ("pull-request", "ops-pull-request")]
    assert "review" in deps(r)["pull-request"]
    assert r["report"]["slug"] == "pb-t4-1"
    assert r["report"]["dependents"] == []
    assert r["report"]["predicted_interruptions"] == 4
    for t in r["flow"]["tasks"]:
        assert not any(token in t["text"] for token in ("<feature>", "<task>", "<change>"))


def test_shape_posts_chain(tmp_path):
    v = view(tmp_path, {"docs/marketing/calendar.md": "", "docs/brand/voice.md": ""})
    picks = [f"new:docs/marketing/content/<post>.md={s}" for s in ("mon-loaf", "tue-rye", "wed-bun", "thu-tart")]
    r = C.compile(v, str(ROOT), picks, name="pb-t5-1")
    assert node_pairs(r) == [(f"new-{i}", "mkt-social-copy") for i in range(1, 5)]
    d = deps(r)
    assert d["new-1"] == [] and d["new-2"] == ["new-1"]
    assert d["new-3"] == ["new-1", "new-2"] and d["new-4"] == ["new-1", "new-2", "new-3"]
    assert r["report"]["dependents"] == ["mkt-content-plan"]
    assert r["report"]["predicted_interruptions"] == 2


def test_shape_pull_strategy(tmp_path):
    v = view(tmp_path, {"docs/brand/voice.md": ""})
    r = C.compile(v, str(ROOT), ["doc:docs/brand/identity.md"], name="pb-t6-1")
    assert node_pairs(r)[:2] == [("pull-1", "brand-strategy"), ("doc-1", "brand-identity")]
    assert "pull-1" in deps(r)["doc-1"]


# ---- the refusals --------------------------------------------------------------------------------------------

SKILL = """---
name: {name}
description: A synthetic skill.
license: MIT
metadata:
  area: {area}
  kind: capability
  inputs: [{inputs}]
  outputs: [{outputs}]
  updates: [{updates}]
  requires: []
  side_effects: []
  version: "0.1.0"
---

# {name}

## Inputs

| Artifact | Required | If missing |
|----------|----------|------------|
{rows}
"""


def synth_root(tmp_path, skills):
    """skills: name -> (area, inputs, outputs, [(artifact, required)]) or, with a fifth item, the updates."""
    root = tmp_path / "synth"
    (root / "flows").mkdir(parents=True)
    for name, spec in skills.items():
        area, inputs, outputs, rows = spec[:4]
        updates = spec[4] if len(spec) > 4 else []
        folder = root / "skills" / name
        folder.mkdir(parents=True)
        body = "\n".join(f"| {a} | {r} | Stop. |" for a, r in rows)
        (folder / "SKILL.md").write_text(SKILL.format(name=name, area=area, inputs=", ".join(inputs),
                                                      outputs=", ".join(outputs), updates=", ".join(updates), rows=body), encoding="utf-8")
    return str(root)


def refusal(view_, root, picks, **kw):
    with pytest.raises(C.CompileError) as e:
        C.compile(view_, root, picks, **kw)
    assert e.value.code in C.CODES
    return e.value.code


def test_refusals(tmp_path):
    root = str(ROOT)
    v = view(tmp_path, {"docs/marketing/content/mon-loaf.md": "", "docs/brand/voice.md": ""}, name="a")
    assert refusal(v, root, []) == "no-picks"
    assert refusal(v, root, ["preset:brand", "preset:brand"]) == "duplicate-pick"
    assert refusal(v, root, ["doc:docs/none.md"]) == "not-a-member"
    assert refusal(v, root, ["new:docs/marketing/content/<post>.md=Bad_Slug"]) == "bad-slug"
    assert refusal(v, root, ["new:docs/marketing/content/<post>.md=mon-loaf"]) == "slug-exists"
    assert refusal(v, root, ["preset:build-feature", "preset:fix-bug"]) == "two-code-presets"
    two = ["preset:build-feature", "new:docs/product/specs/<feature>.md=alpha",
           "new:docs/product/specs/<feature>.md=beta"]
    assert refusal(v, root, two) == "two-slugs"
    tracked = view(tmp_path, {"docs/product/backlog.md": "", "orders.py": "x = 1\n"}, name="b")
    with pytest.raises(C.CompileError) as e:
        C.compile(tracked, root, ["preset:fix-bug", "doc:docs/product/backlog.md"])
    assert e.value.code == "document-before-code-writes-tracked" and e.value.args[0].startswith("doc-1 (product-backlog)")


def test_refusals_synthetic(tmp_path):
    empty = view(tmp_path, name="s")
    unmet = synth_root(tmp_path, {"sy-a": ("product", ["docs/x/needed.md"], ["docs/x/a.md"],
                                           [("docs/x/needed.md", "yes")])})
    assert refusal(empty, unmet, ["doc:docs/x/a.md"]) == "unmet-row"

    ordered = tmp_path / "ordered"
    ordered.mkdir()
    conflict = synth_root(ordered, {"sy-a": ("product", ["docs/x/b.md"], ["docs/x/a.md"], [("docs/x/b.md", "yes")]),
                                    "sy-b": ("product", ["docs/x/a.md"], ["docs/x/b.md"], [("docs/x/a.md", "yes")])})
    assert refusal(empty, conflict, ["doc:docs/x/a.md", "doc:docs/x/b.md"]) == "order-conflict"

    pr = tmp_path / "pr"
    pr.mkdir()
    no_review = synth_root(pr, {"ops-pull-request": ("delivery", [], ["docs/x/pr.md"], [])})
    assert refusal(empty, no_review, ["doc:docs/x/pr.md"]) == "pr-without-review"

    big = tmp_path / "big"
    big.mkdir()
    many = synth_root(big, {"sy-n": ("product", [], ["docs/x/<n>.md"], [])})
    picks = [f"new:docs/x/<n>.md=item-{i:02d}" for i in range(13)]
    assert refusal(empty, many, picks) == "too-large"
    assert C.MAX_NODES == 12
    ok = C.compile(empty, many, picks[:12], name="pb-x-1")
    assert len(ok["flow"]["tasks"]) == 12


# ---- the flow ------------------------------------------------------------------------------------------------

def all_shapes(tmp_path):
    out = []
    v = view(tmp_path, {"docs/business/notes.md": ""}, name="v1")
    out.append((v, ["preset:market-positioning", "doc:docs/brand/strategy.md"], [], "pb-t1-1"))
    out.append((colour_view(tmp_path), ["doc:docs/brand/identity.md#Colours"], ["brand-guidelines", "design-system"],
                "pb-t2-1"))
    v = view(tmp_path, {"docs/product/backlog.md": "", "site/index.html": "x"}, name="v3")
    out.append((v, ["preset:build-feature", "new:docs/product/specs/<feature>.md=wholesale"], [], "pb-t3-1"))
    v = view(tmp_path, {"docs/product/backlog.md": "", "orders.py": "x\n", "tests/test_orders.py": "x\n"}, name="v4")
    out.append((v, ["preset:fix-bug"], [], "pb-t4-1"))
    v = view(tmp_path, {"docs/marketing/calendar.md": "", "docs/brand/voice.md": ""}, name="v5")
    out.append((v, [f"new:docs/marketing/content/<post>.md={s}" for s in ("mon-loaf", "tue-rye")], [], "pb-t5-1"))
    out.append((view(tmp_path, {"docs/brand/voice.md": ""}, name="v6"), ["doc:docs/brand/identity.md"], [], "pb-t6-1"))
    return out


def test_flow_is_valid_and_stable(tmp_path):
    for v, picks, accept, name in all_shapes(tmp_path):
        a = C.compile(v, str(ROOT), picks, accept=accept, name=name)
        b = C.compile(v, str(ROOT), picks, accept=accept, name=name)
        assert flow_files.problems(a["flow"], name, str(ROOT)) == []
        assert a["flow"]["flow"] == name
        assert a["report"]["closure_sha256"] == b["report"]["closure_sha256"]
        assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
        for t in a["flow"]["tasks"]:
            assert flow_files.NAME.fullmatch(t["key"])
            assert t["max_cost_usd"] == 1.0 and t["timeout_seconds"] == 1800


def test_preset_fixes(tmp_path):
    raw = json.loads((ROOT / "flows" / "build-feature.json").read_text(encoding="utf-8"))
    fixes = json.loads((COMPILE_PY.parent / "preset_fixes.json").read_text(encoding="utf-8"))["build-feature"]
    by = {t["key"]: dict(t) for t in raw["tasks"]}
    for key, d in fixes["depends_on"].items():
        by[key]["depends_on"] = d
    for key, text in fixes["text"].items():
        by[key]["text"] = text
    fixed = {"flow": "build-feature", "title": raw["title"], "tasks": [by[k] for k in fixes["order"]]}
    assert flow_files.problems(fixed, "build-feature", str(ROOT)) == []
    assert by["pull-request"]["depends_on"] == ["review"] and by["review"]["depends_on"] == ["docs"]
    assert by["docs"]["depends_on"] == ["integration"]
    assert "reviewed" not in by["docs"]["text"]


def test_cli(tmp_path):
    project = make_project(tmp_path, {"docs/product/backlog.md": "", "site/index.html": "x"})
    picks = ["preset:build-feature", "new:docs/product/specs/<feature>.md=wholesale"]
    args = [sys.executable, str(COMPILE_PY), "--project", str(project), "--name", "pb-t3-1"]
    for p in picks:
        args += ["--pick", p]
    done = subprocess.run(args, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    expected = C.compile(C.view_of(str(project)), str(ROOT), picks, name="pb-t3-1")
    assert json.loads(done.stdout) == expected
    assert done.stdout == json.dumps(expected, indent=1, sort_keys=True) + "\n"
    bad = subprocess.run([sys.executable, str(COMPILE_PY), "--project", str(project), "--pick", "doc:docs/none.md"],
                         capture_output=True, text=True)
    assert bad.returncode == 3 and "Error: not-a-member:" in bad.stderr
    listing = subprocess.run([sys.executable, str(COMPILE_PY), "--project", str(project), "--targets"],
                             capture_output=True, text=True)
    assert json.loads(listing.stdout) == C.targets(C.view_of(str(project)), str(ROOT))
    prompt = subprocess.run([sys.executable, str(COMPILE_PY), "--project", str(project), "--prompt", "--request", "R"],
                            capture_output=True, text=True)
    assert prompt.stdout.startswith("You decide what a request changes")
    usage = subprocess.run([sys.executable, str(COMPILE_PY), "--prompt"], capture_output=True, text=True)
    assert usage.returncode == 2
    helped = subprocess.run([sys.executable, str(COMPILE_PY), "--help"], capture_output=True, text=True)
    assert helped.returncode == 0 and "--project" in helped.stdout


def test_view_of(tmp_path):
    project = make_project(tmp_path, {"docs/a.md": "# T\n## One\n### Deep\n## Two  \n", "notes.md": "## Outside\n",
                                      "docs/data.txt": "x"})
    os.symlink(project / "docs" / "a.md", project / "docs" / "link.md")
    (project / "untracked.txt").write_text("u", encoding="utf-8")
    v = C.view_of(str(project))
    assert not any(rel.startswith(".git/") for rel in v["files"])
    assert "untracked.txt" in v["files"] and "docs/link.md" not in v["files"]
    listed = subprocess.run(["git", "-C", str(project), "ls-files", "-z"], capture_output=True, text=True).stdout
    assert v["tracked"] == sorted(p for p in listed.split("\0") if p)
    assert "untracked.txt" not in v["tracked"]
    assert v["headings"]["docs/a.md"] == ["One", "Two"]
    assert "notes.md" not in v["headings"] and "docs/data.txt" not in v["headings"]
    assert "AGENTS.md" in v["headings"]
    assert list(v["files"]) == sorted(v["files"])
    assert re.fullmatch(r"[0-9a-f]{64}", v["files"]["AGENTS.md"])
    plain = tmp_path / "plain"
    plain.mkdir()
    (plain / "x.txt").write_text("x", encoding="utf-8")
    assert C.view_of(str(plain))["tracked"] == []


def test_no_model_no_runtime_ops():
    source = COMPILE_PY.read_text(encoding="utf-8")
    for banned in ("import ops", "import lab", "run_prompt", 'subprocess.run(["claude"', "http"):
        assert banned not in source, banned
    assert len(re.findall(r"subprocess\.(?:run|Popen|call|check_output)", source)) == 1
    assert '"ls-files"' in source


def test_tracked_writer_ordered_after_every_code_task(tmp_path):
    root = synth_root(tmp_path, {"sy-code": ("engineering", [], ["docs/x/c.md"], []),
                                 "sy-doc": ("product", ["docs/x/c.md"], ["docs/x/d.md"], []),
                                 "sy-free": ("product", [], ["docs/x/f.md"], [])})
    v = view(tmp_path, {"docs/x/d.md": "", "docs/x/f.md": ""}, name="t")
    ok = C.compile(v, root, ["doc:docs/x/c.md", "doc:docs/x/d.md"], name="pb-x-1")
    assert deps(ok)["doc-2"] == ["doc-1"]
    assert refusal(v, root, ["doc:docs/x/c.md", "doc:docs/x/f.md"]) == "document-before-code-writes-tracked"


# ---- the order of the picks decides nothing (REVIEW-GB2 #1) ----------------------------------------------------

PICK_ORDER_CASES = [
    ["doc:docs/brand/identity.md", "doc:docs/brand/strategy.md"],
    ["doc:docs/brand/guidelines.md", "doc:docs/brand/strategy.md", "doc:docs/brand/voice.md"],
    ["doc:docs/design/flows.md", "doc:docs/product/prd.md"],
    ["doc:docs/product/backlog.md", "new:docs/product/specs/<feature>.md=wholesale"],
    ["preset:website"],
]


@pytest.mark.parametrize("picks", PICK_ORDER_CASES)
def test_pick_order_decides_nothing(tmp_path, picks):
    v = view(tmp_path)
    forward = C.compile(v, str(ROOT), picks, name="pb-o-1")
    backward = C.compile(v, str(ROOT), list(reversed(picks)), name="pb-o-1")
    assert forward["report"]["closure_sha256"] == backward["report"]["closure_sha256"]
    keys = [t["key"] for t in forward["flow"]["tasks"]]
    for t in forward["flow"]["tasks"]:
        assert all(keys.index(d) < keys.index(t["key"]) for d in t["depends_on"])
    assert flow_files.problems(forward["flow"], "pb-o-1", str(ROOT)) == []


def test_strategy_is_ordered_before_identity(tmp_path):
    r = C.compile(view(tmp_path), str(ROOT), ["doc:docs/brand/identity.md", "doc:docs/brand/strategy.md"], name="pb-o-2")
    skills = [n["skill"] for n in r["report"]["nodes"]]
    assert skills.index("brand-strategy") < skills.index("brand-identity")


def test_unmet_row_when_the_owner_writes_another_file(tmp_path):
    picks = ["new:docs/product/specs/<feature>.md=alpha", "new:docs/engineering/designs/<feature>.md=beta"]
    assert refusal(view(tmp_path), str(ROOT), picks) == "unmet-row"


def test_agents_md_is_not_a_target(tmp_path):
    v = view(tmp_path)
    ids = [t["id"] for t in C.targets(v, str(ROOT))]
    assert not any(i.startswith(("doc:AGENTS.md", "new:AGENTS.md")) for i in ids)
    assert refusal(v, str(ROOT), ["doc:AGENTS.md#Commands"]) == "unknown-target"
    with pytest.raises(C.PickError) as e:
        C.parse_pick("Targets:\n- doc:AGENTS.md\nReason: x", C.targets(v, str(ROOT)), v)
    assert e.value.code == "unknown-target"


def test_a_dependent_that_would_be_refused_is_not_offered(tmp_path):
    v = view(tmp_path, {"docs/product/backlog.md": "", "site/index.html": "x"})
    picks = ["preset:build-feature", "new:docs/product/specs/<feature>.md=wholesale"]
    r = C.compile(v, str(ROOT), picks, accept=["product-backlog"], name="pb-d-1")
    assert r["report"]["dependents"] == []
    assert r["report"]["dependents_refused"] == ["product-backlog"]
    assert r["report"]["accept_ignored"] == ["product-backlog"]
    assert r["report"]["predicted_interruptions"] == 6


def test_a_fix_that_names_a_missing_key_is_an_error():
    with pytest.raises(AssertionError):
        C._fixed_tasks("build-feature", {"tasks": [{"key": "spec", "skill": "x", "title": "t", "text": "t"}]})


def test_a_heading_with_a_dash_round_trips(tmp_path):
    v = view(tmp_path, {"docs/brand/identity.md": ""}, {"docs/brand/identity.md": ["Colours — palette"]})
    t = C.targets(v, str(ROOT))
    assert any(x["id"] == "doc:docs/brand/identity.md#Colours — palette" for x in t)
    reply = "Targets:\n- doc:docs/brand/identity.md#Colours — palette\n- preset:brand — the brand\nReason: x"
    assert C.parse_pick(reply, t, v) == ["doc:docs/brand/identity.md#Colours — palette", "preset:brand"]
    r = C.compile(v, str(ROOT), ["doc:docs/brand/identity.md#Colours — palette"], name="pb-h-1")
    assert r["report"]["nodes"][-1]["skill"] == "brand-identity"


def test_two_presets_rename_keys_and_rewrite_edges(tmp_path):
    r = C.compile(view(tmp_path), str(ROOT), ["preset:market-positioning", "preset:brand"], name="pb-m-1")
    d = deps(r)
    assert d["market-positioning-positioning"] == ["market-positioning-market"]
    assert "brand-strategy" in d and all(k.count("-") >= 1 for k in d)
    assert flow_files.problems(r["flow"], "pb-m-1", str(ROOT)) == []


def test_a_doc_on_an_existing_placeholder_file_binds_its_writes(tmp_path):
    v = view(tmp_path, {"docs/product/specs/wholesale.md": "", "docs/product/backlog.md": ""})
    t = C.targets(v, str(ROOT))
    assert any(x["id"] == "doc:docs/product/specs/wholesale.md" and x["note"] == "exists" for x in t)
    r = C.compile(v, str(ROOT), ["doc:docs/product/specs/wholesale.md"], name="pb-p-1")
    assert "docs/product/specs/wholesale.md" in r["report"]["nodes"][-1]["writes"]
    assert not any("<feature>" in w for w in r["report"]["nodes"][-1]["writes"])


def test_accept_ignored_and_shadowed(tmp_path):
    flow = json.loads((ROOT / "flows" / "market-positioning.json").read_text(encoding="utf-8"))
    v = view(tmp_path, {"docs/workbench/flows/brand.json": json.dumps(dict(flow, flow="brand", title="Mine"))})
    r = C.compile(v, str(ROOT), ["doc:docs/brand/strategy.md"], accept=["not-offered"], name="pb-s-1")
    assert r["report"]["accept_ignored"] == ["not-offered"]
    assert r["report"]["shadowed"] == ["brand"]


# ---- round 3 -------------------------------------------------------------------------------------------------

def test_a_pulled_node_binds_the_slug_it_was_pulled_for(tmp_path):
    v = view(tmp_path)
    r = C.compile(v, str(ROOT), ["new:docs/engineering/designs/<feature>.md=zz-probe"])   # no name given: the default
    pulled = [n for n in r["report"]["nodes"] if n["tag"] == "pulled"]
    assert [n["skill"] for n in pulled] == ["product-feature-spec"]
    assert "docs/product/specs/zz-probe.md" in pulled[0]["writes"]
    text = {t["key"]: t["text"] for t in r["flow"]["tasks"]}[pulled[0]["key"]]
    assert "docs/product/specs/zz-probe.md" in text


def test_a_provider_that_would_close_a_circle_is_skipped(tmp_path):
    root = synth_root(tmp_path, {
        "sy-a": ("product", ["docs/x/b.md"], ["docs/x/a.md"], [("docs/x/b.md", "yes")], ["docs/x/x.md"]),
        "sy-b": ("product", ["docs/x/x.md"], ["docs/x/b.md"], [("docs/x/x.md", "yes")]),
        "sy-c": ("product", [], ["docs/x/x.md"], [])})
    v = view(tmp_path, name="g")
    r = C.compile(v, root, ["doc:docs/x/a.md", "doc:docs/x/b.md", "doc:docs/x/x.md"], name="pb-g-1")
    assert [n["skill"] for n in r["report"]["nodes"]] == ["sy-c", "sy-b", "sy-a"]


def test_every_offered_dependent_accepted_together_compiles(tmp_path):
    for v, picks, accept, name in all_shapes(tmp_path):
        offered = C.compile(v, str(ROOT), picks, name=name)["report"]["dependents"]
        r = C.compile(v, str(ROOT), picks, accept=offered, name=name)
        assert r["report"]["accepted"] == offered
        assert flow_files.problems(r["flow"], name, str(ROOT)) == []
