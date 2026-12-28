"""Tests of the runtime manifest of a skill (runtime/manifest.py): every skill of a pack in use has a well-formed
one, a manifest that is not well formed is refused with every problem named, a skill without one does not
run, and the manifest stays outside the skill's content hash and outside every run. Offline: the real
repository for the manifests of the packs in use, the stand-in tree (runtime/tests/standin_tree.py) for runs.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_runtime_manifest.py
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path

import pytest

import standin_tree as st

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
manifest = st.load("manifest")
skill_meta = st.load("skill_meta")

REPO = st.REPO


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    project = str(built["project"])
    ops.accept_config(project, ops.project_config.load(project)["sha256"])  # the person accepted the configuration
    return built


def test_every_skill_of_a_pack_in_use_has_a_runtime_manifest_that_is_well_formed():
    names = manifest.skills_in_use(str(REPO))
    assert names, "no skill is in a pack in use"
    for name in names:
        assert manifest.load(str(REPO), name)["skill"] == name


def test_every_skill_a_flow_file_names_is_in_a_pack_in_use():
    in_use = set(manifest.skills_in_use(str(REPO)))
    named = {task["skill"] for flow in sorted((REPO / "flows").glob("*.json"))
             for task in json.loads(flow.read_text(encoding="utf-8"))["tasks"] if "skill" in task}
    assert named and named <= in_use, sorted(named - in_use)


SIDE_EFFECT_FREE = "biz-market-analysis"


def _good() -> dict:
    return json.loads(Path(manifest.path(str(REPO), SIDE_EFFECT_FREE)).read_text(encoding="utf-8"))


def _missing_key(m):
    del m["machine_files"]


def _unknown_key(m):
    m["web"] = True


def _wrong_skill(m):
    m["skill"] = "biz-icp-positioning"


def _not_an_output(m):
    m["documents"][0]["path"] = "docs/business/icp.md"


def _not_a_script(m):
    m["documents"][0]["checks"] = [["../lint_market.py", "--file", "{path}"]]


def _platform(m):
    m["documents"][0]["platform"] = "both"


def _gate(m):
    m["gate"] = {"effect": "publish", "payload_file": "docs/x.md"}


CHANGES = [(_missing_key, "machine_files"), (_unknown_key, "`web`"), (_wrong_skill, "biz-icp-positioning"),
           (_not_an_output, "docs/business/icp.md"), (_not_a_script, "../lint_market.py"), (_platform, "both"),
           (_gate, "`gate`")]


@pytest.mark.parametrize("change, named", CHANGES, ids=[c[0].__name__.strip("_") for c in CHANGES])
def test_a_manifest_that_is_not_well_formed_is_refused_with_every_problem_named(change, named):
    skill_dir = str(REPO / "skills" / SIDE_EFFECT_FREE)
    declared = skill_meta.declared(skill_dir)
    assert manifest.problems(_good(), declared, skill_dir) == []
    data = _good()
    change(data)
    found = manifest.problems(data, declared, skill_dir)
    assert len(found) == 1 and named in found[0], found
    # Two changes at once: both are named.
    other = _platform if change is not _platform else _unknown_key
    both = _good()
    change(both)
    other(both)
    assert len(manifest.problems(both, declared, skill_dir)) == 2


def test_a_skill_without_a_manifest_does_not_run(tree):
    path = str(tree["project"])
    os.remove(manifest.path(str(tree["tree"]), "demo-asks"))
    ops.request(path, "Tell me which market to go after first.", "demo")
    with pytest.raises(ops.OpsError) as raised:
        ops.run_next(path)
    assert "runtime manifest" in str(raised.value)
    task = ops.status(path)["requests"][0]["tasks"][0]
    assert task["state"] == "failed" and task["note"].startswith("the run could not start:")
    assert st.calls(tree["adapter"]) == []


def _bad_phrases(m):
    m["reply_phrases"] = {"missing_input": ["writes it"], "question_intros": [], "gate_questions": "Proceed?"}


def _unknown_phrase_kind(m):
    m["reply_phrases"] = {"endings": ["done"]}


def _phrases_not_an_object(m):
    m["reply_phrases"] = ["writes it"]


@pytest.mark.parametrize("change, named", [(_bad_phrases, "`gate_questions` is not a list"),
                                           (_unknown_phrase_kind, "unknown key `endings`"),
                                           (_phrases_not_an_object, "`reply_phrases` is not an object")])
def test_the_reply_phrases_of_a_manifest_are_checked_for_their_shape(change, named):
    skill_dir = str(REPO / "skills" / SIDE_EFFECT_FREE)
    declared = skill_meta.declared(skill_dir)
    data = _good()
    data["reply_phrases"] = {"missing_input": ["writes it"], "question_intros": ["Open questions"], "gate_questions": []}
    assert manifest.problems(data, declared, skill_dir) == []   # the key is optional, and any of its keys too
    change(data)
    found = manifest.problems(data, declared, skill_dir)
    assert len(found) == 1 and named in found[0], found


TWO_OUTPUTS = "eng-codebase-map"   # two declared outputs, of which a run writes one
FIRST, SECOND = "docs/engineering/architecture.md", "docs/engineering/codebase-map.md"


@pytest.mark.parametrize("groups", [[], [[FIRST, SECOND]]], ids=["none", "one group"])
def test_a_group_of_declared_outputs_of_which_one_is_enough_is_well_formed(groups):
    skill_dir = str(REPO / "skills" / TWO_OUTPUTS)
    data = json.loads(Path(manifest.path(str(REPO), TWO_OUTPUTS)).read_text(encoding="utf-8"))
    data["one_of_outputs"] = groups
    assert manifest.problems(data, skill_meta.declared(skill_dir), skill_dir) == []


@pytest.mark.parametrize("groups", [
    "docs", [FIRST, SECOND], [[FIRST]], [[FIRST, FIRST]], [[FIRST, "docs/engineering/other.md"]], [[FIRST, 2]],
], ids=["not a list", "not a list of groups", "one path", "the same path twice", "not an output", "not a text"])
def test_any_other_form_of_the_groups_is_named(groups):
    skill_dir = str(REPO / "skills" / TWO_OUTPUTS)
    data = json.loads(Path(manifest.path(str(REPO), TWO_OUTPUTS)).read_text(encoding="utf-8"))
    data["one_of_outputs"] = groups
    found = manifest.problems(data, skill_meta.declared(skill_dir), skill_dir)
    assert len(found) == 1 and "one_of_outputs" in found[0], found


def test_an_output_with_a_placeholder_is_in_no_group():
    skill_dir = str(REPO / "skills" / "core-research")
    declared = skill_meta.declared(skill_dir)
    data = json.loads(Path(manifest.path(str(REPO), "core-research")).read_text(encoding="utf-8"))
    held = [p for p in declared["outputs"] if "<" in p]
    assert held
    data["one_of_outputs"] = [[held[0], "docs/workbench/state.md"]]
    found = manifest.problems(data, dict(declared, outputs=declared["outputs"] + ["docs/workbench/state.md"]), skill_dir)
    assert len(found) == 1 and "one_of_outputs" in found[0], found


def test_the_facts_of_a_skill_carry_its_groups_and_none_is_an_empty_list():
    assert manifest.ending_facts(str(REPO), TWO_OUTPUTS)["one_of_outputs"] == [[FIRST, SECOND]]
    assert manifest.ending_facts(str(REPO), SIDE_EFFECT_FREE)["one_of_outputs"] == []


PARTIAL = "core-agents-md"   # a skill of no pack in use, with a manifest of its reply phrases alone (design-brief had one until WP-9: its manifest is whole now)


def test_a_skill_outside_the_packs_in_use_may_have_a_partial_manifest_that_the_classifier_reads():
    assert PARTIAL not in manifest.skills_in_use(str(REPO)) and not manifest.in_use(str(REPO), PARTIAL)
    data = json.loads(Path(manifest.path(str(REPO), PARTIAL)).read_text(encoding="utf-8"))
    assert set(data) == {"skill", "reply_phrases"}
    skill_dir = str(REPO / "skills" / PARTIAL)
    declared = skill_meta.declared(skill_dir)
    assert manifest.problems(data, declared, skill_dir, in_use=False) == []
    assert any("missing key `documents`" in p for p in manifest.problems(data, declared, skill_dir, in_use=True))
    assert manifest.problems({"skill": "other"}, declared, skill_dir, in_use=False) == [
        f"`skill` is 'other', and the folder is {PARTIAL!r}"]
    assert manifest.problems({"documents": []}, declared, skill_dir, in_use=False) == ["missing key `skill`"]
    facts = manifest.ending_facts(str(REPO), PARTIAL)
    assert facts["reply_phrases"] == {"missing_input": [], "question_intros": ["Decisions needed"], "gate_questions": []}
    assert facts["asking_openings"] == manifest.asking_openings_of((REPO / "skills" / PARTIAL / "SKILL.md").read_text("utf-8"))


def test_every_manifest_outside_the_packs_in_use_is_well_formed_though_partial():
    out = subprocess_check()
    assert out["problems"] == {}


def subprocess_check() -> dict:
    import subprocess
    import sys
    done = subprocess.run([sys.executable, str(REPO / "runtime" / "manifest.py"), "--check"], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    return json.loads(done.stdout)


def test_the_runtime_refuses_to_run_a_skill_whose_manifest_is_partial(tree):
    path = str(tree["project"])
    file = Path(manifest.path(str(tree["tree"]), "demo-asks"))
    file.write_text(json.dumps({"skill": "demo-asks", "reply_phrases": {"missing_input": ["writes them"]}}), encoding="utf-8")
    with pytest.raises(manifest.ManifestError) as raised:
        manifest.load(str(tree["tree"]), "demo-asks")
    assert "missing key `documents`" in str(raised.value)
    with pytest.raises(ops.OpsError) as refused:       # the flow's task would run it: the request is refused whole
        ops.request(path, "Tell me which market to go after first.", "demo")
    assert "missing key `documents`" in str(refused.value)
    assert st.calls(tree["adapter"]) == []


def test_the_asking_openings_of_a_manifest_are_the_first_line_of_the_skills_asking_template():
    for name in manifest.skills_in_use(str(REPO)):
        text = (REPO / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        assert manifest.load(str(REPO), name)["asking_openings"] == manifest.asking_openings_of(text), name


def test_every_checker_a_manifest_names_is_a_script_of_the_skill_and_is_named_in_its_text():
    for name in manifest.skills_in_use(str(REPO)):
        folder = REPO / "skills" / name
        text = (folder / "SKILL.md").read_text(encoding="utf-8")
        for document in manifest.load(str(REPO), name)["documents"]:
            for check in document["checks"]:
                assert (folder / "scripts" / check[0]).is_file(), (name, check)
                assert check[0] in text, (name, check)


def test_the_manifest_is_outside_the_content_hash_and_never_enters_a_run(tree):
    before = lab.skill_identity("demo-asks")["content_sha256"]
    file = Path(manifest.path(str(tree["tree"]), "demo-asks"))
    data = json.loads(file.read_text(encoding="utf-8"))
    changed = copy.deepcopy(data)
    changed["asking_openings"] = ["Nothing was decided yet"]
    file.write_text(json.dumps(changed), encoding="utf-8")
    assert lab.skill_identity("demo-asks")["content_sha256"] == before
    path = str(tree["project"])
    ops.request(path, "Tell me which market to go after first.", "demo")
    out = ops.run_next(path)
    assert out["status"] == "ok"
    cwd = os.path.join(out["run_dir"], "cwd")
    found = [os.path.join(folder, n) for folder, _, names in os.walk(cwd) for n in names if n == "runtime-manifest.json"]
    assert found == []


def _imported_folder(tmp_path, manifest_data):
    """An imported skill's folder outside the tree: SKILL.md with a manifest written as given (None: no manifest)."""
    folder = tmp_path / "outside" / "ops-tidy-notes"
    (folder / "evals").mkdir(parents=True)
    (folder / "SKILL.md").write_text(
        "---\nname: ops-tidy-notes\ndescription: invented\nlicense: MIT\nmetadata:\n  area: delivery\n  kind: capability\n"
        "  inputs: []\n  outputs: [docs/notes/tidy.md]\n  updates: []\n  requires: []\n  side_effects: []\n  version: \"0.1.0\"\n---\n# x\n",
        encoding="utf-8")
    if manifest_data is not None:
        (folder / "evals" / "runtime-manifest.json").write_text(json.dumps(manifest_data), encoding="utf-8")
    return folder


WHOLE = {"skill": "ops-tidy-notes", "documents": [], "machine_files": [], "mandatory_milestone": False,
         "asking_openings": ["Nothing was tidied yet"], "gate": None}


def test_load_dir_reads_a_folder_and_load_still_reads_a_skill_of_the_tree(tmp_path):
    folder = _imported_folder(tmp_path, WHOLE)
    assert manifest.load_dir(str(folder))["skill"] == "ops-tidy-notes"
    assert manifest.path_in(str(folder)).endswith("evals/runtime-manifest.json")
    assert manifest.load(str(REPO), SIDE_EFFECT_FREE) == manifest.load_dir(str(REPO / "skills" / SIDE_EFFECT_FREE))
    with pytest.raises(manifest.ManifestError, match="no runtime manifest"):
        manifest.load_dir(str(_imported_folder(tmp_path / "other", None)))


def test_check_with_a_skill_dir_accepts_a_whole_manifest_and_rejects_a_partial_one(tmp_path, capsys):
    whole = _imported_folder(tmp_path / "a", WHOLE)
    assert manifest.main(["--check", "--skill-dir", str(whole)]) == 0
    assert json.loads(capsys.readouterr().out) == {"skills": 1, "problems": {}}
    partial = _imported_folder(tmp_path / "b", {"skill": "ops-tidy-notes", "reply_phrases": {"missing_input": ["x"]}})
    assert manifest.main(["--check", "--skill-dir", str(partial)]) == 1
    found = json.loads(capsys.readouterr().out)
    assert found["skills"] == 1 and "missing key" in found["problems"]["ops-tidy-notes"][0]


def test_ending_facts_with_a_skill_dir_reads_that_folder_and_lists_the_tree_skills(tmp_path):
    folder = _imported_folder(tmp_path, WHOLE)
    facts = manifest.ending_facts(str(REPO), "ops-tidy-notes", skill_dir=str(folder))
    assert facts["asking_openings"] == ["Nothing was tidied yet"] and facts["fixed_output"] is True
    assert SIDE_EFFECT_FREE in facts["skills"] and "ops-tidy-notes" not in facts["skills"]
