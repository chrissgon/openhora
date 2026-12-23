"""Tests of `language_set`, the optional key of a field evidence line (the reliability model, section 7; L1): its closed form,
the refusal of a line that gives a key twice, the split of the field columns, and, over the real repository, that the key
moves no score, band, cause, gate or signal. No model is called and nothing is written into the repository.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_field_language.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("test_bands_for_field_language", REPO / "evals" / "tests" / "test_bands.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
es, root, repo = B.es, B.root, B.repo  # the trees of evidence of test_bands (root and repo are its fixtures)


def saying(lines, value):
    return [dict(line, language_set=value) if value is not None else dict(line) for line in lines]


@pytest.mark.parametrize("value", [True, False])
def test_a_field_line_may_say_whether_a_language_was_chosen(value):
    for line in saying(B.use(1, "worked"), value):
        assert es.field_line_problems(line, {"s-model"}) == []


@pytest.mark.parametrize("bad", ["pt-BR", "true", 1, 0, None, [True], {"tag": "pt-BR"}])
def test_the_key_is_a_bool_and_the_refusal_never_repeats_the_value(bad):
    for line in B.use(1, "worked"):
        assert es.field_line_problems({**line, "language_set": bad}, {"s-model"}) == ["language_set must be true or false"]


def test_a_line_that_gives_a_key_twice_is_refused_without_naming_it(root):
    folder = B.skill(root)
    B.versions(folder, ("1.0.0", "new"))
    good = json.dumps(B.use(1)[0])
    data = (good + "\n" + good[:-1] + ', "language_set": "pt-BR", "language_set": true}\n').encode()
    path = folder / "evals" / "evidence" / f"field-{hashlib.sha256(data).hexdigest()[:12]}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    assert es.field_file_problems(str(path), str(root)) == ["line 2: a key is given twice"]


def figures(uses, judged, mean):
    return {"uses": uses, "judged": judged, "mean": mean}


def language(row):
    """The totals and the language split of a model's field columns (the other split is test_field_instructions')."""
    return {k: v for k, v in row["models"]["s-model"]["field"].items() if k != "instructions_present"}


def test_the_field_columns_are_split_by_the_key_and_the_three_groups_add_up(root, repo):
    B.field(repo, saying(B.use(1, "worked") + B.use(2), True) + saying(B.use(3, "failed"), False) + B.use(4, "corrected"))
    B.git(root, "add", "-A")
    B.git(root, "commit", "-q", "-m", "field")
    row = B.band(root, repo, authors=es.evidence_authors(str(root)))
    assert language(row) == {
        "uses": 4, "judged": 3, "mean": 0.5,
        "language_set": {"true": figures(2, 1, 1.0), "false": figures(1, 1, 0.0), "unknown": figures(1, 1, 0.5)}}


@pytest.mark.parametrize("newest", [True, False])
def test_the_split_is_of_the_capped_lines_of_each_contributor(root, repo, newest):
    """The cap keeps the newest lines whatever they say of the language."""
    old = [l for n in range(1, 11) for l in B.use(n, "failed", week="2030-W02")]
    new = [l for n in range(11, 31) for l in B.use(n, "worked")]
    B.field(repo, saying(old, not newest) + saying(new, newest))
    B.git(root, "add", "-A")
    B.git(root, "commit", "-q", "-m", "field", author="Ana <ana@mail.example>")
    row = B.band(root, repo, authors=es.evidence_authors(str(root)))
    empty = figures(0, 0, None)
    assert language(row) == {"uses": 20, "judged": 20, "mean": 1.0,
                             "language_set": {"true": empty, "false": empty, "unknown": empty,
                                              str(newest).lower(): figures(20, 20, 1.0)}}


# --- the real repository ----------------------------------------------------------------------------------------------

def write(base, skill, lines):
    """A field file of `skill` outside the repository, in the layout the checker reads the skill from."""
    data = "".join(json.dumps(line) + "\n" for line in lines).encode()
    path = base / "skills" / skill / "evals" / "evidence" / f"field-{hashlib.sha256(data).hexdigest()[:12]}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return str(path)


def without_key(value):
    """value without any "language_set" key."""
    if isinstance(value, dict):
        return {k: without_key(v) for k, v in value.items() if k != "language_set"}
    return [without_key(v) for v in value] if isinstance(value, list) else value


def bands(status):
    return {r["skill"]: (r["band"], r["kind"], r["score"], r["gate"], {m: f.get("band") for m, f in r["models"].items()})
            for r in status["skills"]}


def statuses(tmp_path, say=saying):
    """A function of (value, signal) giving the status of the real repository with every committed field line saying `value`
    (through `say`) and, with `signal`, three `failed` uses per skill that turn its field signal on."""
    authors, lead = es.evidence_authors(str(REPO)), es.subject_model(es.load_gate(str(REPO)))
    if authors is None:
        pytest.skip("no git history to read the contributors from")
    owner = next(who for path, who in authors.items() if os.path.basename(path).startswith("lab-"))
    real_files, committed, skills = es.field_files, {}, es.skill_names(str(REPO))
    for skill in skills:
        for path in real_files(str(REPO / "skills" / skill)):
            with open(path, encoding="utf-8") as f:
                committed.setdefault(skill, []).append((path, [json.loads(l) for l in f.read().splitlines()]))

    def status(value, signal):
        base, files, known = tmp_path / f"{value}-{signal}", {}, dict(authors)
        for skill in skills:
            found = [(authors.get(os.path.relpath(p, REPO).replace(os.sep, "/"), owner), say(lines, value))
                     for p, lines in committed.get(skill, [])]
            if signal:
                folder = str(REPO / "skills" / skill)
                version = es.skill_version(folder)
                digest = {l["version"]: l["content_sha256"] for l in es.read_versions(folder)[0]}[version]
                found.append((owner, say([{"record": "verdict", "skill": skill, "version": version, "content_sha256": digest,
                                          "model": lead, "adapter": "unknown", "use": f"{n:08x}", "week": "2099-W10",
                                          "score": 0, "judge": "user"} for n in range(1, 4)], value)))
            for who, lines in found:
                path = write(base, skill, lines)
                files.setdefault(skill, []).append(path)
                known[os.path.relpath(path, REPO).replace(os.sep, "/")] = who
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(es, "field_files", lambda skill_dir: files.get(os.path.basename(skill_dir), []))
            patch.setattr(es, "evidence_authors", lambda root=None: known)
            return es.all_status(str(REPO))

    return status


def test_the_key_moves_nothing_on_any_skill_of_the_repository(tmp_path):
    """Every skill gets three `failed` uses on the lead model after its newest lab event, by the owner, so that the field
    signal is on: the status is the same with the key absent, true and false, but for the split itself."""
    status, lead, skills = statuses(tmp_path), es.subject_model(es.load_gate(str(REPO))), es.skill_names(str(REPO))
    absent, true, false = (status(value, True) for value in (None, True, False))
    assert [r["skill"] for r in absent["skills"] if not r["field"]["on"]] == []
    assert without_key(absent) == without_key(true) == without_key(false)
    row = next(r for r in true["skills"] if r["skill"] == skills[0])["models"][lead]["field"]
    assert row["language_set"]["true"]["judged"] >= 3 and row["language_set"]["unknown"] == figures(0, 0, None)
    # The committed tree as it is: the same bands as with its own lines saying true, and every split adds up to its model's figures.
    plain = es.all_status(str(REPO))
    assert bands(plain) == bands(status(True, False))
    for r in plain["skills"]:
        for f in (m["field"] for m in r["models"].values() if "field" in m):
            groups = f["language_set"]
            assert sorted(groups) == ["false", "true", "unknown"]
            assert all(f[k] == sum(g[k] for g in groups.values()) for k in ("uses", "judged"))
