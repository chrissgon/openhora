"""core-critique and core-research run as tasks (#882): from the plan to the review on the stand-in adapter, with each
skill's own folder, its manifest included, and the document back in the project. Offline: no model, no container.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_critique_research_run.py
"""
from __future__ import annotations

import json
import shutil

import pytest

import standin_tree as st

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")

SKILLS = ("core-critique", "core-research")
STATE_ROW = 'echo "| $doc | $skill | draft | 2026-12-24 |" >> "$cwd/docs/workbench/state.md"'
BRANCH = r'''
if [ "$skill" = core-critique ]; then
  doc=docs/workbench/critiques/lantern-shop.md
  mkdir -p "$cwd/docs/workbench/critiques"; printf '# Critique: lantern-shop\n\n- Owner: core-critique\n' > "$cwd/$doc"
  ''' + STATE_ROW + r'''
  printf '## Critique: lantern-shop: approved with changes\n- File: %s\n' "$doc" > "$out/response.md"; exit 0
fi
if [ "$skill" = core-research ]; then
  doc=docs/workbench/research/lantern-prices.md
  mkdir -p "$cwd/docs/workbench/research"; printf '# Research: lantern prices\n\n- Owner: core-research\n' > "$cwd/$doc"
  echo '{"ok": true}' > "$cwd/docs/workbench/research/lantern-prices.check.json"
  ''' + STATE_ROW + r'''
  printf 'Search capability: full\n\n## Research: lantern prices\n- Brief: %s (Status: draft)\n' "$doc" > "$out/response.md"; exit 0
fi
'''


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    for name in SKILLS:
        shutil.copytree(st.REPO / "skills" / name, built["tree"] / "skills" / name,
                        ignore=shutil.ignore_patterns("evidence", "files", "tests", "__pycache__"))
        flow = {"flow": name, "title": name, "tasks": [{"key": "a", "skill": name, "title": "A", "text": "do it."}]}
        (built["tree"] / "flows" / f"{name}.json").write_text(json.dumps(flow), encoding="utf-8")
    text = st.ADAPTER.replace('echo "$skill $n"', 'for name in core-critique core-research; do '
                              '[ -d "$cwd/.h/skills/$name" ] && skill="$name"; done\necho "$skill $n"')
    (built["adapter"] / "run-prompt.sh").write_text(text.replace('case "$skill" in', BRANCH + 'case "$skill" in', 1),
                                                   encoding="utf-8")
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    monkeypatch.setattr(ops.plan, "pack_skills", lambda cfg, root: list(SKILLS))
    standing = lab.standing

    def measured(skill):      # as the checkout's own evidence says of core-research: measured with the web
        found = standing(skill)
        found["models"]["m"]["web_measured"] = True
        return found
    monkeypatch.setattr(lab, "standing", measured)
    project = built["project"]
    for rel in ("docs/marketing/idea.md", "notes/idea.md"):
        (project / rel).parent.mkdir(parents=True, exist_ok=True)
        (project / rel).write_text("# A lantern shop by post\n", encoding="utf-8")
    ops.accept_config(str(project), ops.project_config.load(str(project))["sha256"])
    return built


def ran(tree, skill: str, text: str) -> tuple:
    """A request planned with the skill's flow, approved, run and released: (the run, the files the copy held)."""
    path = str(tree["project"])
    planned = ops.route(path, ops.request(path, text, title="Lanterns")["request"], flow=skill)
    card = ops.pending(path, planned["pending_id"])
    assert card["kind"] == "plan" and [t["skill"] for t in card["payload"]["tasks"]] == [skill]
    ops.approve(path, card["id"], card["payload"]["plan_sha256"])
    out = ops.run_next(path)
    assert (out["status"], out["ending"], out["task_state"]) == ("ok", "done", "waiting"), out
    assert ops.pending(path, out["pending_id"])["kind"] == "review"
    held = (tree["adapter"].parent.parent.parent / "data").rglob("files.txt")
    [listed] = list(held)
    ops.release(path, out["pending_id"])
    store = ops_core.context(path)
    web = store["store"].task_run_get(store["conn"], out["run_id"])["web"]
    return out, listed.read_text(encoding="utf-8").splitlines(), web


def test_a_critique_runs_from_its_plan_to_its_review_and_the_critique_comes_back(tree):
    out, held, web = ran(tree, "core-critique", "Critique the plan in docs/marketing/idea.md.")
    assert "docs/workbench/critiques/lantern-shop.md" in [r["path"] for r in out["returned"]]
    assert (tree["project"] / "docs" / "workbench" / "critiques" / "lantern-shop.md").is_file()
    assert "./docs/marketing/idea.md" in held       # a proposal under docs/ is in the copy
    assert "./notes/idea.md" not in held            # one outside docs/ and outside git is not (L2)
    assert web == 0


def test_a_research_runs_from_its_plan_to_its_review_and_sees_no_undeclared_file(tree):
    out, held, web = ran(tree, "core-research", "What does a paper lantern cost by post?")
    returned = {r["path"]: r["class"] for r in out["returned"]}
    assert returned["docs/workbench/research/lantern-prices.md"] == "document"
    assert returned["docs/workbench/research/lantern-prices.check.json"] == "machine"
    assert (tree["project"] / "docs" / "workbench" / "research" / "lantern-prices.md").is_file()
    assert web == 1
    assert "./docs/marketing/idea.md" not in held and "./notes/idea.md" not in held      # the web: declared files alone (L3)
