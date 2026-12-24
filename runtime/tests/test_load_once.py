"""A file loaded by its path is loaded once, by one thread, and nobody is given it half made (issue #1393; runtime/load_once.py).

The slow module of these tests stops in the middle of its code on an event, so the second thread arrives while it is half made every
time, not by luck. Every wait between two threads has a limit: a deadlock of theirs is a failure, not a hang. Offline: invented files in a temporary folder.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_load_once.py
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import types
from pathlib import Path

import pytest

import standin_tree as st

load_once = st.load("load_once")
interpreter_route = st.load("interpreter_route")
lab = st.load("lab")
manifest = st.load("manifest")
ops_core = st.load("ops_core")
project_config = st.load("project_config")
sources = st.load("sources")
workcopy = st.load("workcopy")

LIMIT = 20          # seconds before a wait is a failure
ARRIVE = 0.3        # seconds the second thread gets to take a half-made module; when it is right it waits, however long this is
GATE = "load_once_test_gate"
SLOW = f"""
import sys
gate = sys.modules["{GATE}"]
gate.loads.append(__name__)
gate.started.set()
assert gate.go.wait({LIMIT})
if gate.fail:
    raise RuntimeError("invented failure")
class Refused(Exception):
    pass
def register_file(path):
    pass
def resolve_state(name):
    if gate.broken:
        raise RuntimeError("invented failure of a read")
    return type("Got", (), {{"state": "found", "value": "invented"}})()
done = True
"""


@pytest.fixture(autouse=True)
def a_lock_of_its_own(monkeypatch):
    """A test that ends in a deadlock leaves its lock held by a thread that never ends: the next test must fail or pass by itself."""
    monkeypatch.setattr(load_once, "_LOCK", type(load_once._LOCK)())


@pytest.fixture
def gate(monkeypatch):
    found = types.SimpleNamespace(started=threading.Event(), go=threading.Event(), loads=[], fail=False, broken=False)
    monkeypatch.setitem(sys.modules, GATE, found)
    yield found
    found.go.set()


class Place:
    """One place of the runtime that loads a file by path: the name it registers, the file, and the call. `good` says whether what the
    call gave is whole; it is asked in the calling thread, at once."""

    def __init__(self, name, file, call, good=lambda found: getattr(found, "done", False), missing=None, prepare=None):
        self.name, self.file, self.call, self.good, self.missing, self.prepare = name, file, call, good, missing, prepare


def of_lab(function):
    return lambda root: getattr(lab, function)()


def lab_root(monkeypatch, root):
    monkeypatch.setattr(lab, "ROOT", str(root))
    for kept in ("_IMPORT_TOOL", "_LOCK_MODULE"):
        monkeypatch.setattr(lab, kept, None, raising=False)


PLACES = {
    "project_config.resolver": Place("workbench_config_resolve", "providers/resolve.py", lambda root: project_config.resolver(str(root)),
                                     missing=project_config.ConfigError),
    "ops_core._load": Place("load_once_test_core", "one.py", lambda root: ops_core._load("load_once_test_core", str(root / "one.py"))),
    "sources._lazy": Place("load_once_test_sources", "one.py", lambda root: sources._lazy("load_once_test_sources", str(root / "one.py"))),
    "workcopy._redact": Place("workbench_runtime_redact", "scripts/redact.py", lambda root: workcopy._redact(),
                              prepare=lambda mp, root: mp.setattr(workcopy, "REDACT", str(root / "scripts" / "redact.py"))),
    "manifest._select_skills": Place("workbench_select_skills", "scripts/select_skills.py", lambda root: manifest._select_skills(str(root))),
    "interpreter_route._key": Place("workbench_secret_resolver_interpreter", "providers/secrets/resolver.py",
                                    lambda root: interpreter_route._key("EXAMPLE_KEY", str(root)), good=lambda found: found == "invented"),
    "lab._import_tool": Place("workbench_skill_import", "scripts/skill_import.py", of_lab("_import_tool"), missing=lab.LabError, prepare=lab_root),
    "lab._image_lock": Place("workbench_runtime_image_lock", "scripts/image_lock.py", of_lab("_image_lock"), missing=lab.LabError,
                             prepare=lab_root),
}


@pytest.fixture(params=sorted(PLACES))
def place(request, monkeypatch, tmp_path):
    found = PLACES[request.param]
    path = tmp_path / found.file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(SLOW, encoding="utf-8")
    absent(monkeypatch, found.name)
    if found.prepare:
        found.prepare(monkeypatch, tmp_path)
    return found


def absent(monkeypatch, name):
    """The name is not registered during the test, and what was registered before is back after it."""
    monkeypatch.setitem(sys.modules, name, None)
    del sys.modules[name]


def in_threads(*calls):
    """Start one thread for each call and give (threads, answers): an answer is what the call gave or the error it raised."""
    answers = [None] * len(calls)

    def run(i, call):
        try:
            answers[i] = call()
        except BaseException as e:  # noqa: BLE001 - the test reads it
            answers[i] = e
    threads = [threading.Thread(target=run, args=(i, call), daemon=True) for i, call in enumerate(calls)]
    return threads, answers


def ended(threads):
    for thread in threads:
        thread.join(LIMIT)
    assert not any(t.is_alive() for t in threads), "a thread still waits: a deadlock"


def test_a_second_thread_waits_for_the_module_and_the_file_runs_once(place, gate, tmp_path):
    given, arrived = [], threading.Semaphore(0)

    def call():
        arrived.release()
        found = place.call(tmp_path)
        given.append(found)
        return place.good(found)
    threads, answers = in_threads(call, call, call)
    threads[0].start()
    assert gate.started.wait(LIMIT)
    for thread in threads[1:]:
        thread.start()
    assert all(arrived.acquire(timeout=LIMIT) for _ in threads)      # each is running, so ARRIVE starts when they are at the call
    for thread in threads[1:]:
        thread.join(ARRIVE)
    gate.go.set()
    ended(threads)
    assert answers == [True, True, True]
    assert gate.loads == [place.name]
    assert all(found is given[0] or found == "invented" for found in given)


def test_a_load_that_fails_leaves_nothing_and_the_next_call_works(place, gate, tmp_path):
    gate.go.set()
    gate.fail = True
    threads, answers = in_threads(lambda: place.call(tmp_path))
    threads[0].start()
    ended(threads)
    assert answers[0] is None if place.name.endswith("_interpreter") else isinstance(answers[0], RuntimeError)
    assert place.name not in sys.modules
    gate.fail = False
    assert place.good(place.call(tmp_path))


def test_the_thread_that_waited_for_a_failed_load_makes_its_own(place, gate, tmp_path):
    gate.fail = True
    threads, answers = in_threads(lambda: place.good(place.call(tmp_path)), lambda: place.good(place.call(tmp_path)))
    threads[0].start()
    assert gate.started.wait(LIMIT)
    threads[1].start()
    threads[1].join(ARRIVE)
    real = gate.loads

    class Once(list):       # the second run of the file finds the failure gone
        def append(self, name):
            gate.fail = False
            real.append(name)
    gate.loads = Once()
    gate.go.set()
    ended(threads)
    assert answers[1] is True and real == [place.name, place.name]


def test_a_file_that_is_not_there_is_the_refusal_of_each_place(place, tmp_path):
    (tmp_path / place.file).unlink()
    if place.name.endswith("_interpreter"):
        assert place.call(tmp_path) is None
    else:
        with pytest.raises(place.missing or FileNotFoundError):
            place.call(tmp_path)
    assert place.name not in sys.modules


@pytest.mark.parametrize("which", ["project_config.resolver", "lab._import_tool", "lab._image_lock"])
def test_a_file_that_misses_another_file_is_not_told_as_missing_itself(monkeypatch, tmp_path, which):
    found = PLACES[which]
    absent(monkeypatch, found.name)
    if found.prepare:
        found.prepare(monkeypatch, tmp_path)
    (tmp_path / found.file).parent.mkdir()
    (tmp_path / found.file).write_text("open('no-such-file-of-the-test')\n", encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        found.call(tmp_path)


def test_the_real_resolver_answers_every_thread_at_its_first_use(monkeypatch):
    absent(monkeypatch, "workbench_config_resolve")
    line = threading.Barrier(8)

    def call():
        line.wait(LIMIT)
        module = project_config.resolver(str(st.REPO))
        return module, callable(module.call) and bool(module.implementations("store:runtime", root=str(st.REPO)))
    threads, answers = in_threads(*[call] * 8)
    for thread in threads:
        thread.start()
    ended(threads)
    assert [a[1] for a in answers] == [True] * 8 and len({id(a[0]) for a in answers}) == 1


def test_two_files_that_load_each_other_from_two_threads_do_not_hang(monkeypatch, tmp_path):
    names = ("load_once_test_a", "load_once_test_b")
    both = types.SimpleNamespace(line=threading.Barrier(2), load=load_once.load)
    monkeypatch.setitem(sys.modules, GATE, both)
    for name, other in (names, names[::-1]):
        absent(monkeypatch, name)
        # each file waits a moment for the other to be loading too: with a lock for each name both would be, and hang
        (tmp_path / (name + ".py")).write_text(
            f"import sys, threading\ngate = sys.modules['{GATE}']\n"
            f"try:\n    gate.line.wait({ARRIVE})\nexcept threading.BrokenBarrierError:\n    pass\n"
            f"other = gate.load('{other}', {str(tmp_path / (other + '.py'))!r})\ndone = True\n", encoding="utf-8")
    threads, answers = in_threads(*[lambda n=n: getattr(load_once.load(n, str(tmp_path / (n + ".py"))), "done", False) for n in names])
    for thread in threads:
        thread.start()
    ended(threads)
    assert answers == [True, True]
    assert sys.modules[names[0]].other is sys.modules[names[1]] and sys.modules[names[1]].other is sys.modules[names[0]]


def test_a_stand_in_under_the_name_is_the_answer(monkeypatch):
    standin = types.SimpleNamespace(call=1)
    monkeypatch.setitem(sys.modules, "load_once_test_standin", standin)
    assert load_once.load("load_once_test_standin", "/nowhere/one.py") is standin
    asked = types.SimpleNamespace(__file__="/nowhere/one.py")
    monkeypatch.setitem(sys.modules, "load_once_test_standin", asked)
    assert load_once.load("load_once_test_standin", "/nowhere/one.py", same_file=True) is asked


def test_a_stand_in_put_over_a_loaded_module_is_the_answer_and_the_module_comes_back(monkeypatch, tmp_path):
    name, path = "load_once_test_over", tmp_path / "one.py"
    path.write_text("done = True\n", encoding="utf-8")
    absent(monkeypatch, name)
    real = load_once.load(name, str(path))
    with monkeypatch.context() as mp:
        standin = types.SimpleNamespace()
        mp.setitem(sys.modules, name, standin)
        assert load_once.load(name, str(path)) is standin
    assert load_once.load(name, str(path)) is real


def test_with_same_file_another_folder_gets_its_own_module(monkeypatch, tmp_path):
    name = "load_once_test_folder"
    absent(monkeypatch, name)
    paths = []
    for folder in ("a", "b"):
        (tmp_path / folder).mkdir()
        paths.append(str(tmp_path / folder / "one.py"))
        Path(paths[-1]).write_text(f"folder = {folder!r}\n", encoding="utf-8")
    assert [load_once.load(name, p, same_file=True).folder for p in (*paths, paths[0])] == ["a", "b", "a"]
    assert load_once.load(name, paths[1]).folder == "a"


def test_forget_takes_only_the_module_it_is_given(monkeypatch, tmp_path):
    name, path = "load_once_test_forget", tmp_path / "one.py"
    path.write_text("done = True\n", encoding="utf-8")
    absent(monkeypatch, name)
    old = load_once.load(name, str(path))
    load_once.forget(name, old)
    assert name not in sys.modules
    new = load_once.load(name, str(path))
    assert new is not old
    load_once.forget(name, old)
    load_once.forget(name, None)
    assert load_once.load(name, str(path)) is new


def test_a_read_that_fails_after_the_load_does_not_keep_the_key_away(monkeypatch, gate, tmp_path):
    name = "workbench_secret_resolver_interpreter"
    path = tmp_path / "providers" / "secrets" / "resolver.py"
    path.parent.mkdir(parents=True)
    path.write_text(SLOW, encoding="utf-8")
    absent(monkeypatch, name)
    gate.go.set()
    gate.broken = True
    assert interpreter_route._key("EXAMPLE_KEY", str(tmp_path)) is None
    assert name not in sys.modules
    gate.broken = False
    assert interpreter_route._key("EXAMPLE_KEY", str(tmp_path)) == "invented"


def test_a_resolver_that_fails_after_its_load_is_given_up(monkeypatch):
    name = "workbench_secret_resolver_runtime"
    for call in (lambda: ops_core._own_key("EXAMPLE_KEY"), st.load("ops_reads")._secret_rows):
        def fails(*_):
            raise RuntimeError("invented failure of a read")
        bad = types.SimpleNamespace(register_file=fails)
        monkeypatch.setitem(sys.modules, name, bad)
        call()
        assert sys.modules.get(name) is not bad


def test_an_error_of_one_request_leaves_the_resolver_another_has_just_loaded(monkeypatch, gate, tmp_path):
    """The three callers that give a resolver up after an error: each had an older copy, and a good new one is registered by then."""
    path = tmp_path / "resolver.py"
    path.write_text("done = True\n", encoding="utf-8")
    for name, call in (("workbench_secret_resolver_interpreter", lambda: interpreter_route._key("EXAMPLE_KEY", str(tmp_path))),
                       ("workbench_secret_resolver_runtime", lambda: ops_core._own_key("EXAMPLE_KEY")),
                       ("workbench_secret_resolver_runtime", st.load("ops_reads")._secret_rows)):
        new = types.SimpleNamespace(done=True)

        def fails(*_):
            sys.modules[name] = new
            raise RuntimeError("invented failure of a read")
        monkeypatch.setitem(sys.modules, name, types.SimpleNamespace(register_file=fails))
        call()
        assert sys.modules.get(name) is new


# --- what the one lock rests on ------------------------------------------------------------------------------------------------------

BY_PATH = ("providers/resolve.py", "providers/secrets/resolver.py", "scripts/redact.py", "scripts/select_skills.py", "scripts/image_lock.py",
           "scripts/skill_import.py", "evals/execution.py")
CALLERS = {"interpreter_route.py", "lab.py", "manifest.py", "ops_core.py", "project_config.py", "sources.py", "workcopy.py"}
THROUGH = {"workbench_provider_resolve", "workbench_store_", "workbench_secret_resolver_runtime", "workbench_sources_resolve"}   # by ops_core._load and sources._lazy
PROOF = """
import importlib, importlib.util, json, os, subprocess, sys, threading
repo, runtime, by_path = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
sys.path.insert(0, runtime)
import load_once
seen, now = [], ["?"]
def watch(owner, name, what):
    real = getattr(owner, name)
    def call(*args, **kwargs):
        seen.append(f"{now[0]}: {what}")
        return real(*args, **kwargs)
    setattr(owner, name, call)
watch(load_once, "load", "load_once.load")
watch(load_once, "forget", "load_once.forget")
watch(threading.Thread, "start", "a thread")
watch(subprocess.Popen, "__init__", "a process")
watch(os, "fork", "a fork")
watch(os, "system", "a process")
count = 0
for file in by_path:
    now[0], name = file, "proof_" + str(count)
    spec = importlib.util.spec_from_file_location(name, os.path.join(repo, file))
    sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sys.modules[name])
    count += 1
for file in sorted(os.listdir(runtime)):
    if file.endswith(".py"):
        now[0] = file
        importlib.import_module(file[:-3])
        count += 1
print(json.dumps({"seen": seen, "count": count}))
"""


def test_nothing_loads_starts_a_thread_or_starts_a_process_while_it_is_imported():
    """Run, not read: every module of runtime/ and every file the runtime loads by path is imported in a process of its own, where the
    helper, a thread and a process are watched, so a call through any number of functions is seen too."""
    stores = [str(p.relative_to(st.REPO)) for p in sorted((st.REPO / "providers" / "store").glob("*.py"))]
    done = subprocess.run([sys.executable, "-c", PROOF, str(st.REPO), str(st.RUNTIME), json.dumps([*BY_PATH, *stores])], capture_output=True,
                          text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]
    found = json.loads(done.stdout.splitlines()[-1])
    assert found["seen"] == [] and stores and found["count"] > 200


def test_the_callers_of_the_helper_are_the_ones_whose_files_are_proved_above():
    """A new caller loads a new file: add the file to BY_PATH, then the caller here, or its name to THROUGH when it goes through one of
    the two wrappers. Nothing of the runtime forks, so no child process is born with the lock held by a thread it does not have."""
    texts = {p.name: p.read_text(encoding="utf-8") for p in st.RUNTIME.glob("*.py")}
    assert {name for name, text in texts.items() if "load_once.load(" in text} == CALLERS
    wrapped = [m for text in texts.values() for m in re.findall(r'\b(?:core\._load|sources\._lazy)\((.*)', text)]
    wrapped += re.findall(r"(?<!def )\b_load\((.*)", texts["ops_core.py"]) + re.findall(r"(?<!def )\b_lazy\((.*)", texts["sources.py"])
    assert {re.match(r'"([a-z_]+)"', found).group(1) for found in wrapped} == THROUGH      # a name that is no plain text fails here too
    scripts = re.findall(r"(?<!def )\b_script\((.*)", texts["lab.py"])
    assert scripts and all("scripts/" + re.search(r', "([a-z_]+\.py)"\)', found).group(1) in BY_PATH for found in scripts)
    assert [name for name, text in texts.items() if re.search(r"os\.fork|forkpty|import multiprocessing|ProcessPoolExecutor|preexec_fn", text)] == []
