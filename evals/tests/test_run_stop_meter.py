"""A stopped run leaves what it spent (evals/execution.py): on every stop, the key proxy's count of each run in progress
is in <out>/meter.json before the run's folder is moved or the process exits. Docker is the stand-in of stop_standin.py;
each order of two threads is forced by an event, not hoped for. No model, no container."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import threading
import time
from pathlib import Path

import pytest

import stop_standin as s


@pytest.fixture
def kit():
    """A fresh copy of the kit for each test: its own run folders, locks and stopping flag."""
    spec = importlib.util.spec_from_file_location("workbench_eval_execution_meter_probe", s.EVALS / "execution.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait_for(path):
    end = time.monotonic() + s.WAIT
    while not Path(path).exists():
        assert time.monotonic() < end, f"{path} never appeared"
        time.sleep(0.01)


class Run:
    """One contained run on a thread of its own, from a run folder that goes back to <tmp>/<name>."""

    def __init__(self, kit, tmp_path, name="dest"):
        self.kit, self.dest = kit, tmp_path / name
        self.root = kit.new_run_root(str(self.dest))
        self.error = None
        self.thread = threading.Thread(target=self.go, daemon=True)

    def go(self):
        try:
            s.start(self.kit, self.root)
        except OSError as e:  # the run's folder was moved by the stop while the run was still reporting its end
            self.error = e

    def meter(self):
        path = self.dest / "outputs" / "meter.json"
        return json.loads(path.read_text()) if path.is_file() else None


def stop(kit):
    """The order of every stop: runtime/lab.py session() and stop_runs(), evals/eval_run.py main()."""
    kit.stop_all_groups(grace=2.0)
    kit.return_all_runs()


def hold_the_run_thread(docker, run, until):
    """The run's own thread waits at its first step after the process ended, so that the stop goes first."""
    docker.hooks["remove"] = lambda name: threading.current_thread() is run.thread and until.wait(s.WAIT)


def test_a_stop_from_another_thread_leaves_the_final_count(kit, tmp_path):
    docker = s.install(kit, tmp_path)
    run, stopped = Run(kit, tmp_path), threading.Event()
    hold_the_run_thread(docker, run, stopped)
    run.thread.start()
    wait_for(s.ready(tmp_path, run.root))
    stop(kit)
    meter = run.meter()  # before the run's thread goes on: a process that exits here has kept it
    stopped.set()
    run.thread.join(s.WAIT)
    assert meter == s.AT_STOP and run.meter() == s.AT_STOP and not os.path.exists(run.root)


def test_the_run_that_ends_first_writes_it_and_the_stop_leaves_it(kit, tmp_path):
    """The other order: the run's thread goes past its own end while the stop waits to move the folders."""
    s.install(kit, tmp_path)
    run = Run(kit, tmp_path)
    run.thread.start()
    wait_for(s.ready(tmp_path, run.root))
    kit.stop_all_groups(grace=2.0)
    run.thread.join(s.WAIT)
    kit.return_all_runs()
    assert run.meter() == s.AT_STOP


def test_two_runs_at_once_each_keep_their_own_count(kit, tmp_path):
    docker = s.install(kit, tmp_path)
    runs, stopped = [Run(kit, tmp_path, f"dest{i}") for i in range(2)], threading.Event()
    docker.hooks["remove"] = lambda name: threading.current_thread() in [r.thread for r in runs] and stopped.wait(s.WAIT)
    for run in runs:
        run.thread.start()
        wait_for(s.ready(tmp_path, run.root))
    stop(kit)
    found = [run.meter() for run in runs]
    stopped.set()
    for run in runs:
        run.thread.join(s.WAIT)
    assert found == [s.AT_STOP, s.AT_STOP]


def test_a_stop_while_the_folder_is_being_moved_keeps_the_count(kit, tmp_path, monkeypatch):
    docker = s.install(kit, tmp_path)
    run = Run(kit, tmp_path)
    inside, go, real_move = threading.Event(), threading.Event(), shutil.move

    def paused_move(src, target, *a, **k):
        if os.path.basename(src) == "out":
            inside.set()
            assert go.wait(s.WAIT)
        return real_move(src, target, *a, **k)

    def run_and_return():
        s.start(kit, run.root)
        kit.return_run(run.root)
    monkeypatch.setattr(kit.shutil, "move", paused_move)
    run.thread = threading.Thread(target=run_and_return, daemon=True)
    run.thread.start()
    wait_for(s.ready(tmp_path, run.root))
    os.killpg(next(iter(kit.GROUPS)), 9)  # the run ends by itself, and its thread goes on to return the folder
    assert inside.wait(s.WAIT)
    stopper = threading.Thread(target=stop, args=(kit,), daemon=True)
    stopper.start()
    go.set()
    stopper.join(s.WAIT)
    run.thread.join(s.WAIT)
    assert run.meter() == s.AT_STOP


@pytest.mark.parametrize("held", [True, False], ids=["with a key proxy", "without one"])
def test_a_meter_the_run_wrote_is_never_the_meter(kit, tmp_path, held):
    docker = s.install(kit, tmp_path, held=held)
    run, stopped = Run(kit, tmp_path), threading.Event()
    hold_the_run_thread(docker, run, stopped)
    run.thread.start()
    wait_for(s.ready(tmp_path, run.root))
    Path(run.root, "out", "meter.json").write_text('{"input": 1, "output": 1, "forged": true}')
    stop(kit)
    meter = run.meter()
    stopped.set()
    run.thread.join(s.WAIT)
    assert meter == (s.AT_STOP if held else None) and run.meter() == meter


def stopped_while_starting(kit, tmp_path, hook, before=None):
    """A stop that arrives while the key proxy is being started, at the step `hook`."""
    docker = s.install(kit, tmp_path)
    run, here, stopped = Run(kit, tmp_path), threading.Event(), threading.Event()

    def pause(run_id):
        here.set()
        assert stopped.wait(s.WAIT)
    docker.hooks[hook] = pause
    run.thread.start()
    assert here.wait(s.WAIT)
    if before:
        before(docker)
    stop(kit)
    meter = run.meter()
    stopped.set()
    run.thread.join(s.WAIT)
    assert run.meter() == meter
    return meter


def test_a_stop_before_the_key_proxy_has_a_meter_says_nothing_was_spent(kit, tmp_path):
    meter = stopped_while_starting(kit, tmp_path, "hold_before")
    assert meter == {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "unknown_responses": 0,
                     "proxy": "not_started"}


def test_a_count_that_was_lost_is_told_apart(kit, tmp_path):
    def spoil(docker):
        path = next(iter(docker.meters.values()))
        docker.meters.clear()
        Path(path).write_text("not a meter")
    assert stopped_while_starting(kit, tmp_path, "hold_after", spoil) == {"lost": True}


def test_a_run_with_no_key_proxy_has_no_meter_file(kit, tmp_path):
    docker = s.install(kit, tmp_path, held=False)
    run = Run(kit, tmp_path)
    run.thread.start()
    wait_for(s.ready(tmp_path, run.root))
    stop(kit)
    run.thread.join(s.WAIT)
    assert run.meter() is None and (run.dest / "outputs").is_dir()


def free(lock):
    """True when another thread can take the lock now."""
    got = []

    def take():
        if lock.acquire(timeout=s.WAIT / 4):
            lock.release()
            got.append(True)
    thread = threading.Thread(target=take, daemon=True)
    thread.start()
    thread.join(s.WAIT)
    return bool(got)


def test_a_stop_while_the_run_is_inside_its_own_finally_keeps_one_whole_count(kit, tmp_path):
    """The run's thread has begun to undo its run (it is releasing the key proxy) when the stop comes and goes first."""
    docker = s.install(kit, tmp_path)
    run, inside, stopped = Run(kit, tmp_path), threading.Event(), threading.Event()

    def release(run_id):
        if threading.current_thread() is run.thread:
            inside.set()
            assert stopped.wait(s.WAIT)
    docker.hooks["release"] = release
    run.thread.start()
    wait_for(s.ready(tmp_path, run.root))
    os.killpg(next(iter(kit.GROUPS)), 9)
    assert inside.wait(s.WAIT)
    stop(kit)
    meter = run.meter()
    stopped.set()
    run.thread.join(s.WAIT)
    assert meter is not None and "lost" not in meter and run.meter() == meter


def test_the_locks_are_never_held_across_docker_or_each_other(kit, tmp_path, monkeypatch):
    docker = s.install(kit, tmp_path)
    run, seen, real = Run(kit, tmp_path), [], kit.place_meter
    docker.hooks["remove"] = docker.hooks["release"] = lambda _: seen.append(("docker", free(kit.RUN_ROOTS_LOCK)))

    def writing(out, meter):
        seen.append(("write", free(kit.GROUPS_LOCK)))
        real(out, meter)
    monkeypatch.setattr(kit, "place_meter", writing)
    run.thread.start()
    wait_for(s.ready(tmp_path, run.root))
    stop(kit)
    run.thread.join(s.WAIT)
    assert {kind for kind, _ in seen} == {"docker", "write"} and all(ok for _, ok in seen), seen


def test_a_write_does_not_wait_for_the_groups_lock(kit, tmp_path):
    docker = s.install(kit, tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    path = tmp_path / "meter-of-the-proxy.json"
    path.write_text(json.dumps(s.AT_STOP))
    kit.PENDING["x"] = {"out": str(out), "box": {}, "meter": str(path), "keyed": True, "held": True, "read": docker.read_meter}
    with kit.GROUPS_LOCK:
        writer = threading.Thread(target=kit.settle_meter, args=("x",), daemon=True)
        writer.start()
        writer.join(s.WAIT)
        assert not writer.is_alive()
    assert json.loads((out / "meter.json").read_text()) == s.AT_STOP


def placed(kit, out):
    kit.place_meter(str(out), s.AT_STOP)
    path = out / "meter.json"
    assert path.is_file() and not path.is_symlink() and json.loads(path.read_text()) == s.AT_STOP


@pytest.mark.parametrize("plant", ["link", "dangling link", "folder", "fifo"])
def test_what_a_run_left_at_the_name_does_not_stop_the_write(kit, tmp_path, plant):
    out, elsewhere = tmp_path / "out", tmp_path / "elsewhere"
    out.mkdir()
    path = out / "meter.json"
    if plant == "link":
        elsewhere.write_text("the host's own")
        path.symlink_to(elsewhere)
    elif plant == "dangling link":
        path.symlink_to(elsewhere)
    elif plant == "folder":
        (path / "deep").mkdir(parents=True)
    else:
        os.mkfifo(path)
    placed(kit, out)
    assert not elsewhere.exists() or elsewhere.read_text() == "the host's own"


def test_an_out_folder_the_run_replaced_by_a_link_is_not_followed(kit, tmp_path):
    out, elsewhere = tmp_path / "out", tmp_path / "elsewhere"
    elsewhere.mkdir()
    out.symlink_to(elsewhere)
    placed(kit, out)
    assert not out.is_symlink() and list(elsewhere.iterdir()) == []


def test_a_write_that_fails_leaves_a_count_that_reads_as_lost(kit, tmp_path, monkeypatch):
    out = tmp_path / "out"
    out.mkdir()

    def full(*a, **k):
        raise OSError(28, "no space left on device")
    monkeypatch.setattr(kit.json, "dump", full)
    kit.place_meter(str(out), s.AT_STOP)
    assert (out / "meter.json").read_text() == ""


def test_a_stop_before_the_meter_path_is_known_says_nothing_was_spent(kit, tmp_path, monkeypatch):
    docker = s.install(kit, tmp_path)
    run, here, stopped, real = Run(kit, tmp_path), threading.Event(), threading.Event(), docker.meter_folder

    def meter_folder(base=None):
        here.set()
        assert stopped.wait(s.WAIT)
        return real(base)
    monkeypatch.setattr(docker, "meter_folder", meter_folder)
    run.thread.start()
    assert here.wait(s.WAIT)
    stop(kit)
    meter = run.meter()
    stopped.set()
    run.thread.join(s.WAIT)
    assert meter == kit.NOT_STARTED and run.meter() == meter


def test_a_meter_file_that_vanished_after_the_proxy_started_is_lost(kit, tmp_path):
    docker = s.install(kit, tmp_path)
    run = Run(kit, tmp_path)
    run.thread.start()
    wait_for(s.ready(tmp_path, run.root))
    path = docker.meters.pop(next(iter(docker.meters)))
    os.remove(path)
    stop(kit)
    run.thread.join(s.WAIT)
    assert run.meter() == {"lost": True}


def test_a_signal_between_the_claim_and_the_write_still_keeps_the_count(kit, tmp_path, monkeypatch):
    """A handler that lands as the meter is about to be written: the entry is still there, so the handler writes it."""
    docker = s.install(kit, tmp_path)
    run, real, calls = Run(kit, tmp_path), kit.place_meter, []
    meter_file = tmp_path / "proxy.json"
    meter_file.write_text(json.dumps(s.AT_STOP))
    Path(run.root, "out").mkdir(exist_ok=True)
    kit.PENDING["x"] = {"out": os.path.join(run.root, "out"), "box": {}, "meter": str(meter_file), "keyed": True,
                        "held": True, "read": docker.read_meter}

    def interrupted(out, meter):
        if not calls:
            calls.append("signal")
            stop(kit)
        real(out, meter)
    monkeypatch.setattr(kit, "place_meter", interrupted)
    kit.settle_meter("x")
    assert calls and run.meter() == s.AT_STOP and not os.path.exists(run.root)


class Watched:
    """A re-entrant lock that says who holds it."""

    def __init__(self, name, held, nested):
        self.name, self.held, self.nested, self.lock = name, held, nested, threading.RLock()

    def __enter__(self):
        mine = self.held.setdefault(threading.get_ident(), [])
        if mine and self.name not in mine:
            self.nested.append((mine[-1], self.name))
        self.lock.acquire()
        mine.append(self.name)
        return self

    def __exit__(self, *exc):
        self.held[threading.get_ident()].pop()
        self.lock.release()


def test_neither_lock_is_taken_while_the_other_is_held(kit, tmp_path):
    s.install(kit, tmp_path)
    held, nested = {}, []
    kit.GROUPS_LOCK = Watched("groups", held, nested)
    kit.RUN_ROOTS_LOCK = Watched("roots", held, nested)
    run = Run(kit, tmp_path)
    run.thread.start()
    wait_for(s.ready(tmp_path, run.root))
    stop(kit)
    run.thread.join(s.WAIT)
    assert run.meter() == s.AT_STOP and nested == []


def refused(*a, **k):
    raise PermissionError("not allowed")


@pytest.mark.parametrize("broken", [("remove",), ("remove", "open")], ids=["not removed", "not removed or emptied"])
@pytest.mark.parametrize("meter", [s.AT_STOP, None], ids=["counted", "no key proxy"])
def test_a_forged_meter_that_cannot_be_removed_is_not_the_count(kit, tmp_path, monkeypatch, broken, meter):
    out = tmp_path / "out"
    out.mkdir()
    (out / "meter.json").write_text('{"input": 1, "forged": true}')
    real_open = os.open

    def no_emptying(path, flags, *a, **k):
        if flags & os.O_TRUNC and not flags & os.O_CREAT:
            refused()
        return real_open(path, flags, *a, **k)
    for name in broken:
        monkeypatch.setattr(kit.os, name, refused if name == "remove" else no_emptying)
    kit.place_meter(str(out), meter)
    monkeypatch.undo()
    path = out / "meter.json"
    text = path.read_text() if path.exists() else ""
    assert "forged" not in text and (meter is None or json.loads(text) == meter)


def test_a_link_at_a_temporary_name_is_not_followed(kit, tmp_path, monkeypatch):
    out, elsewhere = tmp_path / "out", tmp_path / "elsewhere"
    out.mkdir()
    elsewhere.write_text("the host's own")
    for name in ("meter.json.tmp", ".meter-planted", "meter.tmp"):
        (out / name).symlink_to(elsewhere)
    monkeypatch.setattr(kit.tempfile, "_get_candidate_names", lambda: iter(["planted", "free"]))
    placed(kit, out)
    assert elsewhere.read_text() == "the host's own"


def test_an_out_folder_the_run_closed_is_opened_again(kit, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    out.chmod(0)
    kit.place_meter(str(out), s.AT_STOP)
    mode = out.stat().st_mode
    out.chmod(0o700)
    assert mode & 0o700 == 0o700 and json.loads((out / "meter.json").read_text()) == s.AT_STOP
