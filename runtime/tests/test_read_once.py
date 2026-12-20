"""Tests of what one read of the local interface looks at once (package PERF): a pack's skills are resolved once while the
files they are read from are unchanged and again as soon as one changes; a `skills` read looks at the checkout's
measurement files and at the eval image once, and asks the secret store once for each model, whatever the number of
skills; and the answer is the one each skill's own lookups give. Offline; invented names.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_read_once.py
"""
from __future__ import annotations

import json
import os
import textwrap

import pytest

import standin_tree as st

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_models = st.load("ops_models")
plan = st.load("plan")

# --- a pack's skills: resolved once while its files are unchanged ------------------------------------------------------

RESOLVER = textwrap.dedent("""\
    import json, os, sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "runs.log"), "a") as f:
        f.write("run\\n")
    pack = sys.argv[sys.argv.index("--pack") + 1]
    path = os.path.join(root, "packs", pack + ".txt")
    if not os.path.isfile(path):
        print("pack " + pack + " not found", file=sys.stderr)
        sys.exit(1)
    wanted = [line.strip() for line in open(path) if line.strip()]
    print(json.dumps(sorted(n for n in os.listdir(os.path.join(root, "skills")) if n in wanted)))
    """)


@pytest.fixture
def bench(tmp_path):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "select_skills.py").write_text(RESOLVER, encoding="utf-8")
    (tmp_path / "scripts" / "validate.py").write_text("", encoding="utf-8")
    (tmp_path / "packs").mkdir()
    (tmp_path / "packs" / "biz.txt").write_text("demo-a\ndemo-b\n", encoding="utf-8")
    for name in ("demo-a", "demo-b"):
        (tmp_path / "skills" / name).mkdir(parents=True)
        (tmp_path / "skills" / name / "SKILL.md").write_text(f"# {name}\n", encoding="utf-8")
    return tmp_path


def runs(root) -> int:
    path = root / "runs.log"
    return len(path.read_text().splitlines()) if path.exists() else 0


def touch_later(path, text) -> None:
    """Write `text` and move the file's times on, so a change is seen even on a file system with coarse times."""
    path.write_text(text, encoding="utf-8")
    st_ = os.stat(path)
    os.utime(path, ns=(st_.st_atime_ns + 10**9, st_.st_mtime_ns + 10**9))


def test_a_pack_is_resolved_once_while_its_files_are_unchanged(bench):
    root = str(bench)
    assert [plan.resolve_pack("biz", root) for _ in range(4)] == [["demo-a", "demo-b"]] * 4
    assert runs(bench) == 1
    assert plan.agent_skills({"area_agents": {"business": {"pack": "biz"}}}, root) == {"business": ["demo-a", "demo-b"]}
    assert runs(bench) == 1


def test_a_changed_pack_file_or_skill_is_seen_at_the_next_read(bench):
    root = str(bench)
    assert plan.resolve_pack("biz", root) == ["demo-a", "demo-b"]
    touch_later(bench / "packs" / "biz.txt", "demo-a\n")             # a pack file changed
    assert plan.resolve_pack("biz", root) == ["demo-a"]
    touch_later(bench / "packs" / "biz.txt", "demo-a\ndemo-c\n")
    assert plan.resolve_pack("biz", root) == ["demo-a"]
    (bench / "skills" / "demo-c").mkdir()                          # a skill added
    (bench / "skills" / "demo-c" / "SKILL.md").write_text("# demo-c\n", encoding="utf-8")
    assert plan.resolve_pack("biz", root) == ["demo-a", "demo-c"]
    touch_later(bench / "skills" / "demo-a" / "SKILL.md", "# demo-a, changed\n")   # a skill's SKILL.md changed
    plan.resolve_pack("biz", root)
    os.remove(bench / "skills" / "demo-c" / "SKILL.md")           # a skill removed
    assert plan.resolve_pack("biz", root) == ["demo-a", "demo-c"]  # the folder is still there: the stub lists folders
    assert runs(bench) == 6


def test_a_refusal_is_never_kept(bench):
    root = str(bench)
    for _ in range(2):
        with pytest.raises(plan.PlanError, match="pack nowhere not found"):
            plan.resolve_pack("nowhere", root)
    assert runs(bench) == 2
    (bench / "packs" / "nowhere.txt").write_text("demo-b\n", encoding="utf-8")
    assert plan.resolve_pack("nowhere", root) == ["demo-b"]


# --- one `skills` read: the machine looked at once, each model's key asked once -------------------------------------------

PACKS = {"biz": ["demo-asks", "demo-writes"], "code": ["demo-code"]}


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: list(PACKS[pack]))
    st.set_models(monkeypatch, lab)
    path = built["project"] / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["area_agents"] = {"business": {"pack": "biz", "mode": "supervised"}, "engineering": {"pack": "code", "mode": "supervised"}}
    path.write_text(json.dumps(raw), encoding="utf-8")
    ops.accept_config(str(built["project"]), ops.project_config.load(str(built["project"]))["sha256"])
    return built


def counted(monkeypatch, module, name, seen: list):
    real = getattr(module, name)

    def wrapper(*args, **kwargs):
        seen.append(args)
        return real(*args, **kwargs)
    monkeypatch.setattr(module, name, wrapper)


def test_a_skills_read_looks_at_the_machine_once_and_asks_each_key_once(tree, monkeypatch):
    images, problems, keys = [], [], []
    counted(monkeypatch, lab, "image", images)
    counted(monkeypatch, lab, "measurement_problem", problems)
    counted(monkeypatch, ops_core, "_model_key", keys)
    found = ops.skills(str(tree["project"]))
    assert [s["name"] for s in found["skills"]] == ["demo-asks", "demo-code", "demo-writes"]
    assert (len(images), len(problems)) == (1, 1)
    assert sorted(k[0] for k in keys) == ["fm", "m"]   # one lookup per model for the whole read, not one per skill


def test_the_read_gives_what_each_skills_own_lookups_give(tree):
    ctx = ops_core.context(str(tree["project"]))
    machine, shared = (lab.measurement_problem(), lab.image()), ops_core._keys()
    for name in ("demo-asks", "demo-code", "demo-writes"):
        alone = ops_models.models_read(ctx, name)
        entry = st.load("proof").row(ctx["cfg"], name)
        assert ops_models.models_read(ctx, name, keys=shared, machine=machine, entry=entry) == alone


def test_a_run_s_own_choice_still_looks_at_the_machine(tree, monkeypatch):
    """proof.route without `machine` (the path a run's routing takes) asks the lab again on every call."""
    images = []
    counted(monkeypatch, lab, "image", images)
    proof = st.load("proof")
    ctx = ops_core.context(str(tree["project"]))
    meta = st.load("skill_meta").declared(os.path.join(str(tree["tree"]), "skills", "demo-asks"))
    for _ in range(3):
        proof.route(ctx["cfg"], "demo-asks", meta, model="auto")
    assert len(images) == 3
