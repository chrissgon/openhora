"""A stand-in for Docker and the key proxy, for the tests of a stopped run: the parts of evals/executor.py that
evals/execution.py run_group calls, with no container. The "run" is a real process (so a stop ends a real group) that
makes a ready file and then waits; the "key proxy" writes its meter file when it starts and again when it is stopped,
as evals/container/keyproxy/keyproxy.py does. Imported by the tests and by their child processes."""
import importlib.util
import json
import os
import sys
import tempfile
import threading
import types
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1]
WAIT = 20  # every wait of a test has this deadline

AT_START = {"input": 100, "output": 10, "cache_read": 0, "cache_write": 0, "unknown_responses": 0, "in_flight": 1}
AT_STOP = {"input": 100, "output": 10, "cache_read": 0, "cache_write": 0, "unknown_responses": 1, "in_flight": 0}
RUN = "import sys, time; open(sys.argv[1], 'w').close(); time.sleep(120)"


def executor_module():
    spec = importlib.util.spec_from_file_location("stop_standin_real_executor", EVALS / "executor.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Docker:
    """One per test. `folder` holds what the stand-in makes. hooks: "hold_before", "hold_after", "remove" and
    "release", each a function of the run id (or container name) run at that step."""

    ExecutorError = type("ExecutorError", (Exception,), {})

    def __init__(self, folder, held=True):
        self.folder, self.held, self.hooks, self.ids = Path(folder), held, {}, 0
        self.lock = threading.Lock()
        self.meters = {}
        self.read_meter = executor_module().read_meter

    def hook(self, name, value):
        if name in self.hooks:
            self.hooks[name](value)

    def held_route(self, *a, **k):
        return "standin" if self.held else None

    def route(self, *a, **k):
        return {"timeout_seconds": 5}

    def new_run_id(self):
        with self.lock:
            self.ids += 1
            return f"{self.ids:016x}"

    def meter_folder(self, base=None):
        return tempfile.mkdtemp(prefix="wb-meter-", dir=self.folder)

    def hold(self, run_id, model, env, network, meter_dir=None):
        self.hook("hold_before", run_id)
        path = os.path.join(meter_dir, f"{run_id}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(AT_START, f)
        self.meters[run_id] = path
        self.hook("hold_after", run_id)
        return {"meter": path, "route": "standin"}

    def command(self, cmd, root, run_id=None, **k):
        return [sys.executable, "-c", RUN, str(self.folder / f"ready-{Path(root).name}")], f"wb-eval-run-{run_id}"

    def remove(self, name, env=None):
        self.hook("remove", name)

    def release(self, run_id, env=None):
        self.hook("release", run_id)
        path = self.meters.pop(run_id, None)
        if path and os.path.isdir(os.path.dirname(path)):
            with open(path, "w", encoding="utf-8") as f:
                json.dump(AT_STOP, f)

    def release_local(self, run_id, env=None):
        pass


def install(kit, folder, held=True):
    """Put the stand-in in the place of Docker for a loaded kit, and its run folders under `folder`."""
    docker = Docker(folder, held)
    kit.EXECUTOR = "container"
    kit.load_executor = lambda: docker
    kit.temp_base = lambda names=(): str(folder)
    return docker


def start(kit, root):
    """One run_failure as a contained run makes it, from the run folder `root`."""
    out, cwd = os.path.join(root, "out"), os.path.join(root, "case")
    box = {"root": root, "runner": None, "pass": ["KEY"], "network": "proxy"}
    return kit.run_failure("runner", os.path.join(root, "prompt.md"), cwd, "model", out, {"PATH": os.defpath}, 100, box=box)


def ready(folder, root):
    return Path(folder) / f"ready-{Path(root).name}"
