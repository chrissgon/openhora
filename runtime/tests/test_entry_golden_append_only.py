"""The goldens of the entry replay are append-only against the base of the change (issue 969).

The replay proves that the tree does what the golden says; it cannot see a golden that was edited to say what the tree does. So, against the base that the validator reads
(`resolve_base` of evals/eval_status.py), every golden file of the base is still there, its header's `changes` keeps every entry, unedited and in order, and each of its rows is unchanged unless a new,
well-formed entry of the same file names its id. New rows and new files are appended and pass. Row order is the replay's to hold. Offline; the planted repositories hold invented rows.
"""
from __future__ import annotations

import fnmatch
import importlib.util
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

import entry_kit as ek
# Also what makes scripts/select_tests.py run this file when a golden changes: a file of entry_ext/ (a removed one too) selects the tests of DATA_FOLDERS by exact name, the replay among them,
# and the selector then follows the importers of a selected test. Without this import a change to an ext golden would not select this check.
import test_entry_replay  # noqa: F401

REPO = Path(__file__).resolve().parents[2]
BASE_GOLDEN = "runtime/tests/entry_golden.jsonl"
EXT_FOLDER = "runtime/tests/entry_ext"
MAX_IDS = 12
ADVICE = ("Record a reviewed change with runtime/tests/entry_corpus_build.py --re-record or --record-package and a --cause, and name the decision in the pull request body; "
          "a removed row has no command, so its entry is written by hand.")


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


es = load("eval_status_golden_append_only", "evals/eval_status.py")


def is_golden(rel):
    folder, _, name = rel.rpartition("/")
    return rel == BASE_GOLDEN or (folder == EXT_FOLDER and fnmatch.fnmatchcase(name, "*.golden.jsonl"))


def working_goldens(root):
    """{path from the root: text} of the golden files of the working tree. Line ends are read as `base_text` reads them, so a checkout with CRLF is not a change."""
    found = {}
    for path in [Path(root) / BASE_GOLDEN, *(Path(root) / EXT_FOLDER).glob("*")]:
        rel = path.relative_to(root).as_posix()
        if is_golden(rel) and path.is_file():
            found[rel] = path.read_text(encoding="utf-8")
    return found


def parsed(line):
    try:
        value = json.loads(line)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def split_golden(text):
    """(header, row lines). Split on "\\n" only: a row may hold U+2028, which splitlines() would break it on."""
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    return (lines[0] if lines else ""), lines[1:]


def row_id(line):
    value = (parsed(line) or {}).get("id")
    return value if isinstance(value, str) else None


def well_formed(entry):
    if not isinstance(entry, dict):
        return False
    commit, ids, cause = entry.get("commit"), entry.get("ids"), entry.get("cause")
    return (isinstance(commit, str) and re.fullmatch(r"[0-9a-fA-F]{7,}", commit) is not None
            and isinstance(ids, list) and bool(ids) and all(isinstance(i, str) for i in ids)
            and isinstance(cause, str) and bool(cause.strip()))


def shown(ids):
    ids = [str(i) for i in ids]
    return ", ".join(ids[:MAX_IDS]) + (f" and {len(ids) - MAX_IDS} more" if len(ids) > MAX_IDS else "")


def file_problems(rel, base, current):
    """What is wrong with one golden of the base, against its text in the working tree (None when it is not there)."""
    base_header, base_rows = split_golden(base)
    base_ids = [row_id(line) or "(a row without an id)" for line in base_rows]
    if current is None:
        return [f"{rel}: the file was removed or renamed (its marker goes with it), ids {shown(base_ids)}"]
    header, rows = split_golden(current)
    problems = []

    old, now = (parsed(base_header) or {}).get("changes", []), (parsed(header) or {}).get("changes", [])
    added = []
    if parsed(header) is None or not isinstance(now, list):
        problems.append(f"{rel}: the header is not a JSON object with a list as `changes`")
    elif [e for e in now if e in old] != old:
        problems.append(f"{rel}: an entry of the header's `changes` that the base has was edited, removed, repeated or moved")
    else:      # a new entry may stand before an old one: main and an integration branch may each have merged one, and no single order would be at the end of both
        added = [e for e in now if e not in old]
    excused = set()
    for entry in added:
        if well_formed(entry):
            excused.update(entry["ids"])
        else:
            problems.append(f"{rel}: a new entry of `changes` is malformed and excuses nothing (a hex `commit` of 7 or more, a list `ids`, a `cause`): {entry!r}")

    by_id, twice, bad = {}, [], []
    for number, line in enumerate(rows, 2):
        ident = row_id(line)
        if ident is None:
            bad.append(number)
        elif ident in by_id:
            twice.append(ident)
        by_id[ident] = line
    if bad:
        problems.append(f"{rel}: not a JSON object with a string id, lines {shown(bad)}")
    if twice:
        problems.append(f"{rel}: an id occurs twice (readers keep the last row), ids {shown(twice)}")

    present, changed, removed = set(rows), [], []
    for line, ident in zip(base_rows, base_ids):
        if line not in present and ident not in excused:
            (changed if ident in by_id else removed).append(ident)
    for what, ids in (("changed", changed), ("removed", removed)):
        if ids:
            problems.append(f"{rel}: rows {what} with no new entry of `changes` naming them, ids {shown(ids)}")
    return problems


def check_goldens(root):
    """("pass" | "fail" | "skip", text) for the checkout at `root`: the one decision, which the live test maps onto pytest's outcomes."""
    commit, source, error = es.resolve_base(str(root))
    if error:
        return "fail", error
    if commit is None:
        if es.git_out(str(root), "rev-parse", "--is-inside-work-tree") is None:
            return "skip", "not a git checkout: there is no base to read the goldens from"
        return "fail", ("the append-only check of the goldens did not run: this checkout has no base (a shallow clone with no merge base, or no default branch). "
                        "Fetch it (git fetch --unshallow, or git fetch origin main:refs/remotes/origin/main with the history) or set WB_BASE_REF to the base.")
    where = f"base {commit} ({source})"
    listing = es.git_out(str(root), "ls-tree", "-z", "--name-only", commit, "--", "runtime/tests/", EXT_FOLDER + "/")
    listed = sorted(rel for rel in (listing or "").split("\0") if is_golden(rel))
    if BASE_GOLDEN not in listed:
        return "fail", f"{where}: it has no {BASE_GOLDEN}"
    base = {rel: es.base_text(str(root), commit, rel) for rel in listed}
    unread = [rel for rel, text in base.items() if text is None]
    if unread:
        return "fail", f"{where}: cannot read {shown(unread)}"
    current = working_goldens(root)
    head = (es.git_out(str(root), "rev-parse", "HEAD") or "").strip()
    if head == commit and current == base:
        return "skip", f"nothing to compare: {where} is HEAD and the goldens equal it (not a pass)"
    problems = [p for rel in listed for p in file_problems(rel, base[rel], current.get(rel))]
    if problems:
        return "fail", "\n".join([f"the goldens of the entry replay are append-only; against {where}:", *problems, ADVICE])
    return "pass", where


def pull_request_base(env):
    """The WB_BASE_REF that the resolver is to read: the caller's, else in a pull request's CI job the branch it goes into (GitHub sets GITHUB_BASE_REF on every step, and only the validate job
    sets WB_BASE_REF). Without it a pull request into an integration branch would be compared with main, and a row merged only there could change unseen."""
    given, branch = env.get("WB_BASE_REF", "").strip(), env.get("GITHUB_BASE_REF", "").strip()
    return given or (f"origin/{branch}" if branch else "")


def check_this_change(root, monkeypatch):
    monkeypatch.setenv("WB_BASE_REF", pull_request_base(os.environ))
    return check_goldens(root)


@pytest.mark.skipif(os.environ.get("WB_SKIP_JS_ONLY_TESTS") == "1", reason="the Python 3.9 job (runtime/tests/conftest.py): the comparison reads files, which a Python version does not change. "
                    "The main shards of the same run make it, with the history; the nightly's 3.9 checkout has none")
def test_the_goldens_of_this_checkout_are_append_only(monkeypatch):
    state, text = check_this_change(REPO, monkeypatch)
    if state == "skip":
        pytest.skip(text)
    if state == "fail":
        pytest.fail(text, pytrace=False)


def test_the_check_lists_the_goldens_that_the_replay_reads():
    expected = [ek.GOLDEN_FILE, *(ek.EXT_DIR / f"{package}.golden.jsonl" for package in ek.ext_packages())]
    assert sorted(working_goldens(REPO)) == sorted(path.relative_to(REPO).as_posix() for path in expected)


# --- the selector runs this check ---------------------------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def selector():
    module = load("select_tests_golden_append_only", "scripts/select_tests.py")
    return module, module.Repo(str(REPO))


@pytest.mark.parametrize("rel", [BASE_GOLDEN, f"{EXT_FOLDER}/tt-2.golden.jsonl", f"{EXT_FOLDER}/zz-removed.golden.jsonl"])
def test_a_changed_golden_selects_this_check(selector, rel):
    assert (REPO / rel).is_file() != ("zz-removed" in rel)
    module, repo = selector
    targets = module.select(repo, [rel]).result()
    assert {"runtime/tests/" + Path(__file__).name, "runtime/tests"} & set(targets), targets


# --- planted repositories -----------------------------------------------------------------------------------------------------------------------------

EXT = f"{EXT_FOLDER}/zz-pack.golden.jsonl"


def dumps(value):
    return json.dumps(value, ensure_ascii=False)


def entry(*ids, **over):
    return {"commit": "abc1234", "ids": list(ids), "cause": "an invented decision", **over}


OLD = [entry("zz.a", commit="1111111"), entry("zz.b", commit="2222222")]


def planted():
    """{path: lines}: the goldens of the base of a planted repository."""
    return {BASE_GOLDEN: [dumps({"header": True, "changes": OLD}), dumps({"id": "zz.a", "outcome": 1}), dumps({"id": "zz.b", "outcome": 2}),
                          dumps({"id": "zz.c", "outcome": "before\u2028after"})],
            EXT: [dumps({"header": True, "package": "zz-pack"}), dumps({"id": "zz-pack.a", "outcome": 1}), dumps({"id": "zz-pack.b", "outcome": 2})]}


def write(root, files):
    for rel, lines in files.items():
        path = Path(root) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes("".join(line + "\n" for line in lines).encode("utf-8"))


def git(root, *args):
    command = ["git", "-C", str(root), "-c", "user.name=Invented", "-c", "user.email=invented@x.example", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def commit_all(root, message):
    git(root, "add", "-A")
    git(root, "commit", "-q", "--allow-empty", "-m", message)


@pytest.fixture
def planting(monkeypatch):
    """A planted repository reads no base of the run it is in. Never autouse: the live test must see the caller's base."""
    for name in ("WB_BASE_REF", "GITHUB_BASE_REF", "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(name, raising=False)


def repository(tmp_path, files=None, branch="main"):
    """A repository whose `branch` holds the planted goldens."""
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "symbolic-ref", "HEAD", f"refs/heads/{branch}")
    write(root, planted() if files is None else files)
    commit_all(root, "the base")
    return root


def change(root, edit):
    """Apply `edit` to the planted goldens and write them; a path that `edit` drops is removed."""
    files = planted()
    edit(files)
    for rel in set(planted()) - set(files):
        (root / rel).unlink()
    write(root, files)


def row(rel, number, **value):
    """Replace line `number` of `rel` (1 is the first row) by a row with these fields."""
    return lambda files: files[rel].__setitem__(number, dumps(value))


def header(rel, changes):
    return lambda files: files[rel].__setitem__(0, dumps({**json.loads(files[rel][0]), "changes": changes}))


def edits(*steps):
    return lambda files: [step(files) for step in steps]


CHANGE_A = row(BASE_GOLDEN, 1, id="zz.a", outcome=9)
CHANGE_EXT = row(EXT, 1, id="zz-pack.a", outcome=9)
PASSING = {
    "an appended row": lambda files: files[BASE_GOLDEN].append(dumps({"id": "zz.d", "outcome": 4})),
    "a new package file": lambda files: files.update({f"{EXT_FOLDER}/zz-new.golden.jsonl": [dumps({"header": True}), dumps({"id": "zz-new.a", "outcome": 1})]}),
    "a marked correction of the base golden": edits(CHANGE_A, header(BASE_GOLDEN, OLD + [entry("zz.a", answers_sha256={"from": "x", "to": "y"})])),
    "a new entry before an old one, merged from another branch": edits(CHANGE_A, header(BASE_GOLDEN, [OLD[0], entry("zz.a"), OLD[1]])),
    "a marked correction of an ext golden": edits(CHANGE_EXT, header(EXT, [entry("zz-pack.a")])),
    "a checkout with CRLF line ends": lambda files: files.update({rel: [line + "\r" for line in lines] for rel, lines in files.items()}),
    "a marked removal": edits(lambda files: files[BASE_GOLDEN].pop(2), header(BASE_GOLDEN, OLD + [entry("zz.b")])),
    "a marked correction of the row with U+2028": edits(row(BASE_GOLDEN, 3, id="zz.c", outcome="other"), header(BASE_GOLDEN, OLD + [entry("zz.c")])),
}
CHANGED, REMOVED, HISTORY, MALFORMED = "rows changed", "rows removed", "edited, removed, repeated or moved", "malformed and excuses nothing"
FAILING = {
    "a changed row": (CHANGE_A, [BASE_GOLDEN, CHANGED, "zz.a", "--re-record", "pull request body"]),
    "a removed row": (lambda files: files[EXT].pop(2), [EXT, REMOVED, "zz-pack.b"]),
    "a removed ext file": (lambda files: files.pop(EXT), [EXT, "removed or renamed", "zz-pack.a, zz-pack.b"]),
    "a renamed ext file": (lambda files: files.update({f"{EXT_FOLDER}/zz-moved.golden.jsonl": files.pop(EXT)}), [EXT, "removed or renamed"]),
    "a removed base golden": (lambda files: files.pop(BASE_GOLDEN), [BASE_GOLDEN, "removed or renamed"]),
    "an id only in the base's changes": (row(BASE_GOLDEN, 2, id="zz.b", outcome=9), [CHANGED, "zz.b"]),
    "an old entry edited": (header(BASE_GOLDEN, [OLD[0], {**OLD[1], "cause": "rewritten"}]), [HISTORY]),
    "an old entry removed": (header(BASE_GOLDEN, OLD[:1]), [HISTORY]),
    "old entries reordered": (header(BASE_GOLDEN, OLD[::-1]), [HISTORY]),
    "an old entry repeated as if new": (edits(CHANGE_A, header(BASE_GOLDEN, OLD + OLD[:1])), [HISTORY, CHANGED]),
    "an old entry edited to name one more row": (edits(CHANGE_A, header(BASE_GOLDEN, [OLD[0], {**OLD[1], "ids": ["zz.b", "zz.a"]}])), [HISTORY, CHANGED]),
    "a blank cause": (edits(CHANGE_A, header(BASE_GOLDEN, OLD + [entry("zz.a", cause="  ")])), [MALFORMED, CHANGED]),
    "no ids": (edits(CHANGE_A, header(BASE_GOLDEN, OLD + [entry()])), [MALFORMED, CHANGED]),
    "an id that is not a string": (edits(CHANGE_A, header(BASE_GOLDEN, OLD + [entry("zz.a", 7)])), [MALFORMED, CHANGED]),
    "a short commit": (edits(CHANGE_A, header(BASE_GOLDEN, OLD + [entry("zz.a", commit="abc123")])), [MALFORMED, CHANGED]),
    "a commit that is not hex": (edits(CHANGE_A, header(BASE_GOLDEN, OLD + [entry("zz.a", commit="zzzzzzz")])), [MALFORMED, CHANGED]),
    "a duplicate id": (lambda files: files[BASE_GOLDEN].insert(1, dumps({"id": "zz.a", "outcome": 9})), ["occurs twice", "zz.a"]),
    "a line that is no row": (lambda files: files[EXT].append('["zz-pack.c"]'), ["string id", "lines 4"]),
    "a whitespace-only change": (lambda files: files[BASE_GOLDEN].__setitem__(1, files[BASE_GOLDEN][1] + " "), [CHANGED, "zz.a"]),
    "a change after U+2028": (row(BASE_GOLDEN, 3, id="zz.c", outcome="before\u2028other"), [CHANGED, "zz.c"]),
    "a marker in another file": (edits(CHANGE_EXT, header(BASE_GOLDEN, OLD + [entry("zz-pack.a")])), [EXT, CHANGED, "zz-pack.a"]),
}


@pytest.mark.usefixtures("planting")
@pytest.mark.parametrize("name", PASSING)
def test_a_planted_change_passes(tmp_path, name):
    root = repository(tmp_path)
    git(root, "checkout", "-q", "-b", "topic")
    change(root, PASSING[name])
    commit_all(root, name)
    state, text = check_goldens(root)
    assert state == "pass", text


@pytest.mark.usefixtures("planting")
@pytest.mark.parametrize("name", FAILING)
def test_a_planted_change_fails(tmp_path, name):
    edit, words = FAILING[name]
    root = repository(tmp_path)
    git(root, "checkout", "-q", "-b", "topic")
    change(root, edit)
    commit_all(root, name)
    state, text = check_goldens(root)
    assert state == "fail", text
    for word in words + ["the merge base with the default branch"]:
        assert word in text


@pytest.mark.usefixtures("planting")
def test_a_long_list_of_ids_is_cut(tmp_path):
    lines = [dumps({"header": True})] + [dumps({"id": f"zz.{n:02d}"}) for n in range(14)]
    root = repository(tmp_path, {BASE_GOLDEN: lines})
    write(root, {BASE_GOLDEN: lines[:1]})
    state, text = check_goldens(root)
    assert state == "fail" and "zz.11 and 2 more" in text and "zz.12" not in text, text


@pytest.mark.usefixtures("planting")
def test_an_uncommitted_change_is_seen_after_a_commit_on_the_branch(tmp_path):
    root = repository(tmp_path)
    git(root, "checkout", "-q", "-b", "topic")
    commit_all(root, "a commit of the branch")
    change(root, CHANGE_A)
    assert check_goldens(root)[0] == "fail"


# --- the states of the base ---------------------------------------------------------------------------------------------------------------------------


@pytest.mark.usefixtures("planting")
def test_not_a_git_checkout_is_a_skip(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    write(tmp_path, planted())
    state, text = check_goldens(tmp_path)
    assert state == "skip" and "not a git checkout" in text


@pytest.mark.usefixtures("planting")
def test_a_checkout_without_a_base_fails(tmp_path):
    state, text = check_goldens(repository(tmp_path, branch="topic"))
    assert state == "fail" and "did not run" in text and "WB_BASE_REF" in text, text


@pytest.mark.usefixtures("planting")
def test_a_base_ref_that_resolves_to_nothing_fails(tmp_path, monkeypatch):
    monkeypatch.setenv("WB_BASE_REF", "origin/zz-nowhere")
    state, text = check_goldens(repository(tmp_path))
    assert state == "fail" and "origin/zz-nowhere" in text, text


@pytest.mark.usefixtures("planting")
def test_a_shallow_clone_without_the_base_fails(tmp_path):
    origin = repository(tmp_path)
    git(origin, "checkout", "-q", "-b", "topic")
    change(origin, CHANGE_A)
    commit_all(origin, "an unmarked change")
    git(origin, "checkout", "-q", "main")
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", "--depth", "1", "--branch", "topic", origin.as_uri(), str(clone))
    assert git(clone, "rev-parse", "--is-shallow-repository").strip() == "true"
    state, text = check_goldens(clone)
    assert state == "fail" and "did not run" in text, text


@pytest.mark.usefixtures("planting")
def test_the_base_at_head_with_clean_goldens_is_nothing_to_compare(tmp_path):
    state, text = check_goldens(repository(tmp_path))
    assert state == "skip" and "nothing to compare" in text, text


@pytest.mark.usefixtures("planting")
@pytest.mark.parametrize("edit,state", [(CHANGE_A, "fail"), (PASSING["an appended row"], "pass"), (PASSING["a new package file"], "pass")],
                         ids=["a changed row", "an appended row", "a new package file"])
def test_the_base_at_head_with_changed_goldens_is_compared(tmp_path, edit, state):
    root = repository(tmp_path)
    change(root, edit)
    assert check_goldens(root)[0] == state


@pytest.mark.usefixtures("planting")
def test_a_base_without_the_base_golden_fails(tmp_path):
    root = repository(tmp_path, {EXT: planted()[EXT]})
    state, text = check_goldens(root)
    assert state == "fail" and f"has no {BASE_GOLDEN}" in text, text


@pytest.mark.usefixtures("planting")
def test_a_golden_that_cannot_be_read_at_the_base_fails(tmp_path, monkeypatch):
    root = repository(tmp_path)
    monkeypatch.setattr(es, "base_text", lambda *args: None)
    state, text = check_goldens(root)
    assert state == "fail" and "cannot read" in text and EXT in text, text


# --- the base of a pull request -----------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("env,base", [({}, ""), ({"GITHUB_BASE_REF": ""}, ""), ({"GITHUB_BASE_REF": "integration"}, "origin/integration"),
                                      ({"GITHUB_BASE_REF": "integration", "WB_BASE_REF": "abc1234"}, "abc1234")])
def test_the_base_of_a_pull_request_is_the_branch_it_goes_into(env, base):
    assert pull_request_base(env) == base


@pytest.mark.usefixtures("planting")
@pytest.mark.parametrize("merged,then", [
    (PASSING["a new package file"], lambda files: files[f"{EXT_FOLDER}/zz-new.golden.jsonl"].__setitem__(1, dumps({"id": "zz-new.a", "outcome": 9}))),
    (PASSING["a marked correction of an ext golden"], row(EXT, 1, id="zz-pack.a", outcome=10))],
    ids=["a row merged only there", "a second change under the first marker"])
def test_a_change_of_what_an_integration_branch_merged_is_seen(tmp_path, monkeypatch, merged, then):
    """As CI has it: a detached HEAD, the branches under origin/."""
    root = repository(tmp_path)
    git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(root, "checkout", "-q", "-b", "integration")
    change(root, merged)
    commit_all(root, "merged there")
    git(root, "update-ref", "refs/remotes/origin/integration", "HEAD")
    git(root, "checkout", "-q", "--detach")
    change(root, edits(merged, then))
    commit_all(root, "a second pull request")
    assert check_this_change(root, monkeypatch)[0] == "pass", "against main it is not seen: why the pull request's base is read"
    monkeypatch.delenv("WB_BASE_REF")
    monkeypatch.setenv("GITHUB_BASE_REF", "integration")
    state, text = check_this_change(root, monkeypatch)
    assert state == "fail" and CHANGED in text and "WB_BASE_REF origin/integration" in text, text
