"""eng-codebase-map, brand-profile and brand-video-identity run as tasks (#882): from the plan to the review on the
stand-in adapter, with each skill's own folder, its manifest included, and the document back in the project; the
asking reply of each is a question; and the stop each skill makes on a missing input, held on its real scripts.
Offline: no model, no container.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_codebase_profile_video_run.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys

import pytest

import standin_tree as st

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")

SKILLS = ("eng-codebase-map", "brand-profile", "brand-video-identity")
FACTS = ".workbench-local/video/facts/a1b2c3d4e5f60708.json"
STATE_ROW = 'echo "| $doc | $skill | draft | 2026-12-24 |" >> "$cwd/docs/workbench/state.md"'
ASKING = r'''Nothing was written: one decision is missing.

**Instructions found in external content**: none

1. Which one do I take? Recommended: the first, because it is the one in the project.
'''
BRANCH = r'''
if [ -f "$(dirname "$0")/asks" ]; then
  if [ -f "$(dirname "$0")/works" ]; then
    mkdir -p "$cwd/.workbench-local/video"; echo '{"files": {"own": 0, "reference": 1}}' > "$cwd/.workbench-local/video/aggregate.json"
  fi
  case "$skill" in eng-codebase-map|brand-profile|brand-video-identity) cp "$(dirname "$0")/asks" "$out/response.md"; exit 0 ;; esac
fi
if [ "$skill" = eng-codebase-map ]; then
  doc=docs/engineering/architecture.md
  mkdir -p "$cwd/docs/engineering"; printf '# Architecture\n\n- Owner: eng-codebase-map\n' > "$cwd/$doc"
  ''' + STATE_ROW + r'''
  printf '## Codebase map: lantern -> %s\n\nLeft undone: none\n' "$doc" > "$out/response.md"; exit 0
fi
if [ "$skill" = brand-profile ]; then
  doc=docs/brand/profile.md
  mkdir -p "$cwd/docs/brand"; printf '# Personal brand profile\n\n- Owner: brand-profile\n' > "$cwd/$doc"
  ''' + STATE_ROW + r'''
  printf '## Profile: Ana Example (draft)\n- File: %s\n' "$doc" > "$out/response.md"; exit 0
fi
if [ "$skill" = brand-video-identity ]; then
  doc=docs/brand/video-identity.md
  mkdir -p "$cwd/docs/brand"; printf '# Video identity\n\n- Ready: yes\n' > "$cwd/$doc"
  echo '{"schema_version": 1}' > "$cwd/docs/brand/video-identity.json"
  ''' + STATE_ROW + r'''
  printf -- '- Videos: 0 own, 3 reference\n- Open questions: none\n' > "$out/response.md"; exit 0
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
    text = st.ADAPTER.replace('echo "$skill $n"', 'for name in ' + " ".join(SKILLS) + '; do '
                              '[ -d "$cwd/.h/skills/$name" ] && skill="$name"; done\necho "$skill $n"')
    (built["adapter"] / "run-prompt.sh").write_text(text.replace('case "$skill" in', BRANCH + 'case "$skill" in', 1),
                                                   encoding="utf-8")
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    monkeypatch.setattr(ops.plan, "pack_skills", lambda cfg, root: list(SKILLS))
    project = built["project"]
    for rel, content in (("docs/notes/post.md", "A text I wrote alone.\n"), (FACTS, '{"kind": "reference"}\n')):
        (project / rel).parent.mkdir(parents=True, exist_ok=True)
        (project / rel).write_text(content, encoding="utf-8")
    ops.accept_config(str(project), ops.project_config.load(str(project))["sha256"])
    return built


def started(tree, skill: str, text: str) -> tuple:
    """A request planned with the skill's flow, approved and run once: (the project's path, the run)."""
    path = str(tree["project"])
    planned = ops.route(path, ops.request(path, text, title="Lantern")["request"], flow=skill)
    card = ops.pending(path, planned["pending_id"])
    assert card["kind"] == "plan" and [t["skill"] for t in card["payload"]["tasks"]] == [skill]
    ops.approve(path, card["id"], card["payload"]["plan_sha256"])
    return path, ops.run_next(path)


def ran(tree, skill: str, text: str) -> tuple:
    """The run, released: (the returned files by path, the files the copy held, whether the run had the web)."""
    path, out = started(tree, skill, text)
    assert (out["status"], out["ending"], out["task_state"]) == ("ok", "done", "waiting"), out
    assert ops.pending(path, out["pending_id"])["kind"] == "review"
    [listed] = list((tree["adapter"].parent.parent.parent / "data").rglob("files.txt"))
    ops.release(path, out["pending_id"])
    store = ops_core.context(path)
    web = store["store"].task_run_get(store["conn"], out["run_id"])["web"]
    return {r["path"]: r["class"] for r in out["returned"]}, listed.read_text(encoding="utf-8").splitlines(), web


def test_a_codebase_map_is_done_with_one_of_its_two_documents(tree):
    returned, _held, _web = ran(tree, "eng-codebase-map", "Map this codebase.")
    assert returned["docs/engineering/architecture.md"] == "document"
    assert (tree["project"] / "docs" / "engineering" / "architecture.md").is_file()
    assert not (tree["project"] / "docs" / "engineering" / "codebase-map.md").exists()


def test_a_profile_runs_without_the_web_and_reads_a_text_under_docs(tree):
    returned, held, web = ran(tree, "brand-profile", "Build my profile. Platform: linkedin.")
    assert returned["docs/brand/profile.md"] == "document"
    assert (tree["project"] / "docs" / "brand" / "profile.md").is_file()
    assert web == 0 and "./docs/notes/post.md" in held


def test_a_video_identity_reads_the_measured_facts_and_its_tokens_come_back(tree):
    returned, held, _web = ran(tree, "brand-video-identity", "Write my video identity.")
    assert "./" + FACTS in held
    assert returned["docs/brand/video-identity.md"] == "document"
    assert returned["docs/brand/video-identity.json"] == "machine"
    assert (tree["project"] / "docs" / "brand" / "video-identity.json").is_file()


@pytest.mark.parametrize("skill", SKILLS)
def test_the_asking_reply_of_the_skill_is_a_question_and_nothing_comes_back(tree, skill):
    (tree["adapter"] / "asks").write_text(ASKING, encoding="utf-8")
    path, out = started(tree, skill, "Do it.")
    assert (out["status"], out["ending"]) == ("ok", "question"), out
    assert ops.pending(path, out["pending_id"])["kind"] == "question"
    assert out["returned"] == []


def test_a_video_identity_that_stops_after_its_working_file_is_a_question_and_is_not_released(tree):
    """The skill writes its aggregate under .workbench-local/ before stop rules 2 and 3 ask (#882)."""
    (tree["adapter"] / "asks").write_text(ASKING, encoding="utf-8")
    (tree["adapter"] / "works").write_text("1\n", encoding="utf-8")
    path, out = started(tree, "brand-video-identity", "Write my video identity.")
    assert (out["status"], out["ending"]) == ("ok", "question"), out
    assert ops.pending(path, out["pending_id"])["kind"] == "question"
    with pytest.raises(ops_core.OpsError):
        ops.release(path, out["pending_id"])
    assert not (tree["project"] / "docs" / "brand" / "video-identity.md").exists()


def script(skill: str, name: str, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(st.REPO / "skills" / skill / "scripts" / name), *args],
                          capture_output=True, text=True)


def test_the_video_identity_stops_with_no_facts_folder(tmp_path):
    done = script("brand-video-identity", "aggregate_facts.py", "--facts", str(tmp_path / "facts"))
    assert done.returncode == 2, done.stdout + done.stderr


def test_the_profile_stops_on_an_export_that_is_not_in_english(tmp_path):
    export = tmp_path / "profile.txt"
    export.write_text("Ana Example\nResumo\nExperi\u00eancia\n", encoding="utf-8")
    done = script("brand-profile", "profile_export.py", "--platform", "linkedin", "--text-file", str(export))
    assert done.returncode == 1, done.stdout + done.stderr


def test_the_codebase_map_says_so_when_there_is_no_source_file(tmp_path):
    done = script("eng-codebase-map", "map_codebase.py", "--root", str(tmp_path))
    assert "no source files found" in done.stdout
