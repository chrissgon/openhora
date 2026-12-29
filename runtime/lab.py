#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The lab facade: the one file of runtime/ that talks to the lab (evals/execution.py, the execution kit).

The agent runtime runs a skill in the container the skill was proven in, through the same entry: the eval
container of evals/executor.py, started by the adapter's run-prompt.sh, with the skill staged by
scripts/stage_skills.py. This file loads the execution kit, the one module the lab's runner (evals/eval_run.py)
and the runtime share, and calls the names its __all__ lists: the pause on the account limit, the shared lock,
the refusals, the early end, the replacement of passed values, and the stopping of everything a run started are
the kit's own code. The runner's own code (events, cases, baselines, grading, evidence) is not in the kit and is
not reachable from here; the status script is read through the names of the kit's STATUS_NAMES only.

The runtime has no loop of its own. The attempts of one run (prepare a fresh folder, run, classify how the attempt
failed, make it again or stop) are made by the one function the lab's runner calls too, run() of
evals/run_attempts.py, reached through the kit (load_attempts), so both hold one module object. What run_skill
adds through its hooks is the runtime's: the caller's files, the base commit, prepare and finish, the staging of
the one skill. Nothing that measures: no variant, no baseline, no contamination check, no shared-passage check, no
grading, no evidence line. The parity test (runtime/tests/test_lab_parity.py) gives the same adapter output to the
lab and to this file and expects the same classification.

Rule: no other module of runtime/ imports anything under evals/. They call the functions of this file.

Also here: run_command(), one command with no model and no credential, in the same container as a run (the
install of a project's dependencies, the difference a change set is taken from); and the hooks prepare and finish
of run_skill, through which the caller changes a fresh copy before the run and removes what must not come back.

Usage (a library; the terminal shell is runtime/cli.py):
  python3 runtime/lab.py --help        print this text
  python3 runtime/lab.py reference     print the lab's default model (the first of lab_models) and its adapter, as JSON
  python3 runtime/lab.py models        print the models of the gate file with their adapters, as JSON

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import contextlib
import costs
import error_place
import glob
import hashlib
import importlib.util
import json
import load_once
import math
import os
import other_models
import path_rule
import prices as price_table
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RUNNER = os.path.join(ROOT, "evals", "execution.py")
MODULE = "workbench_eval_execution"  # the name the lab's runner gives the kit too: one module object

# What this file may read of the kit is its __all__ (evals/execution.py): class Lab refuses any other name, and a
# test asserts that the runner's own names (the event runner, the case files, the variants, the baseline's
# checks, the grading, the evidence) are not in it. A name enters __all__ only with a line in the pull request that
# says why it is not measurement. What this file may read of the status script is the kit's STATUS_NAMES.
RESPONSE_LIMIT = 2000000  # characters of a reply handed to the caller
# A model on the person's own machine (evals/local_models.py) is tested in the lab; the runtime never runs one: it has no
# price (so `auto` never picks it), no evidence in the repository and no key proxy, and its server is the person's to start.
LOCAL_MODEL_PREFIX = "local/"
LOCAL_MODEL_REFUSAL = "a local model is for lab tests only; the runtime does not run one"


class LabError(Exception):
    """The run could not be made at all: a kind ("config", "container", "copy") and a one-line reason.
    A run that was made and failed is not an error: run_skill returns it. A run asked for one start (`one_start`)
    ends with the kind "limit_before" (the account was paused already: nothing was sent) or "limit_spent" (the limit
    was met after the model was started)."""

    def __init__(self, kind: str, reason: str):
        super().__init__(reason)
        self.kind, self.reason = kind, reason


# The errors of a run whose message the platform wrote, by the name of their class: this file imports neither runtime/changeset.py nor runtime/deps.py, and the
# executor is loaded by path. An error that is not here is said by its type and place, so a class added later is out until it is listed.
WORDED = ("ChangesetError", "DepsError", "ExecutorError")


def _said(error: Exception) -> str:
    """An error as a LabError quotes it: a reason the lab or the platform worded, whole; any other by its type and place (error_place.place),
    never its message, which can quote a file or the request (RUN-OUT-2)."""
    if isinstance(error, LabError) or type(error).__name__ in WORDED:
        return f"{type(error).__name__}: {error}"
    return error_place.place(error)


_LOAD_LOCK = threading.RLock()  # one load of the kit at a time: the service answers requests on threads
_KIT = None  # the kit once it is completely loaded; sys.modules holds the module from the start of its load


def load():
    """evals/execution.py as a module, loaded once by path under the name the lab's runner gives it, so that both
    hold one module object. Safe from several threads: the module is registered in sys.modules before its code runs
    (the kit needs its own name while it loads), so a thread that finds it there may find it half made; every
    caller therefore takes the module from _KIT, which is set only after the load has ended, and the load itself is
    made once, under a lock, with the check made again after the lock is taken."""
    kit = _KIT
    if kit is not None and sys.modules.get(MODULE) is kit:
        return kit
    with _LOAD_LOCK:
        return _load_locked()


def _load_locked():
    global _KIT
    registered = sys.modules.get(MODULE)
    if registered is not None and registered is _KIT:
        return registered
    if registered is not None:  # registered by the lab's runner in this process, and its load has ended
        _KIT = registered
        return registered
    if not os.path.isfile(RUNNER):
        raise LabError("config", "evals/execution.py is missing: the runtime runs from a checkout of the workbench")
    spec = importlib.util.spec_from_file_location(MODULE, RUNNER)
    module = importlib.util.module_from_spec(spec)
    sys.modules[MODULE] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(MODULE, None)  # a failed load leaves nothing half made for the next caller
        raise
    _KIT = module
    return module


class Lab:
    """The kit's module, seen through the names of its __all__ only."""

    def __getattr__(self, name):
        kit = load()
        if name not in kit.__all__:
            raise AttributeError(f"runtime/lab.py may not use {name!r} of evals/execution.py: it is not in its __all__ "
                                 "(what measures is never shared with the runtime)")
        return getattr(kit, name)


LAB = Lab()


def _lab_call(function, *args, **kwargs):
    """Call a function of the lab that ends the process on a configuration error (its die()): here that is an
    error of this run, never the end of the caller."""
    try:
        return function(*args, **kwargs)
    except SystemExit as e:
        raise LabError("config", "the lab refused its configuration (its message is on stderr, above); "
                                 f"exit code {e.code}") from None


def _gate() -> tuple:
    """(the status script, the gate file as a dict): LabError("config") when the file is missing or invalid."""
    status = _lab_call(LAB.load_status)
    gate = status.load_gate(LAB.ROOT)
    if not gate or not isinstance(gate.get("models"), dict):
        raise LabError("config", "evals/eval-gate.json is missing or invalid, or lists no models")
    return status, gate


def local_evidence_base() -> str:
    """The folder a person's own lab evidence lives in (the status script's local_evidence_base). The sources folder must be
    disjoint from it (limit L22, runtime/sources.py): the runtime asks the lab for it and holds no copy of the rule."""
    return _lab_call(_lab_call(LAB.load_status).local_evidence_base)


def models() -> list:
    """The ids of the models the gate file lists, in a stable order: the lab models first (the gate file's lab_models, in
    its order), then the others as the file lists them. A model is run by the lab only when it is listed here: its entry
    holds the adapter and the variables of its key."""
    status, gate = _gate()
    listed = list(status.known_models(gate))
    lab = [m for m in (gate.get("lab_models") or []) if m in listed]
    return lab + [m for m in listed if m not in lab]


def default_model() -> str:
    """The id of the first lab model: the model a run goes to when nothing chooses another. LabError when the gate file
    lists none."""
    found = models()
    if not found:
        raise LabError("config", "evals/eval-gate.json lists no model")
    return found[0]


def resolve_model(model: str | None = None) -> str:
    """The listed id of a model written as its id or one of its aliases; the first lab model for None. LabError("config")
    for a name the gate file does not list: the lab runs the models of the gate file only."""
    if model is None:
        return default_model()
    status, gate = _gate()
    listed = status.model_id(gate, model)
    if listed == "unknown" or not isinstance(gate["models"].get(listed), dict):
        raise LabError("config", f"{model!r} is not a model of evals/eval-gate.json: the lab runs the models the file lists")
    return listed


def outside_entry(model):
    """The entry a run of a model the gate file does not list is started from (runtime/other_models.py), or None for a listed one and for a
    name no adapter takes. It says nothing of permission: a run needs the project's own settings of the model (run_skill, `other`)."""
    _, gate = _gate()
    return other_models.entry(LAB.ROOT, gate["models"], model)


def names_of(model: str) -> list:
    """[the listed id, then its aliases] of a model, as the gate file writes them; just the name for one it does not list."""
    status, gate = _gate()
    listed = status.model_id(gate, model)
    if listed == "unknown":
        return [model]
    entry = gate["models"].get(listed)
    return [listed] + [a for a in (entry.get("aliases") if isinstance(entry, dict) else []) or [] if a != listed]


def reference(model: str | None = None) -> dict:
    """The model's entry of the gate file evals/eval-gate.json and the control of a run: {"model" (the listed id), "adapter",
    "pass_env" (the variables that carry its credential, names only), "route", "price_source", "task_ceiling_usd" (the most a task's
    run may cost when the task names no limit; None when the entry has none), "timeout_seconds", "retries", "control"}. model is an id or an alias; None is the first lab model."""
    status, gate = _gate()
    outside = outside_entry(model)      # a model the person added to a project: its adapter's own form
    listed = model if outside else resolve_model(model)
    entry = outside or status.model_entry(gate, listed) or {}
    if not entry.get("adapter"):
        raise LabError("config", f"evals/eval-gate.json names no adapter for {listed}")
    control = status.event_config(gate)
    return {**({"outside": True} if outside else {}), "model": listed, "adapter": entry["adapter"], "pass_env": list(entry.get("pass_env") or []),
            "route": entry.get("route"), "price_source": entry.get("price_source"),
            "task_ceiling_usd": entry.get("task_ceiling_usd"),
            "timeout_seconds": control["timeout_seconds"], "retries": control["retries"], "control": control}


def credential_missing(model: str | None = None) -> list:
    """The variables of a model's credential (its pass_env in the gate file) that are neither set nor found in the
    secret store, by the lab's own lookup (resolve_pass_env of evals/execution.py, the one run_skill uses). It
    tells whether a run on the model would have its key; no value is returned or kept: the environment is put back
    as it was. An empty list for a model whose gate entry names no variable."""
    names = reference(model)["pass_env"]
    before = {name: os.environ.get(name) for name in names}
    try:
        _lab_call(LAB.resolve_pass_env, names)
        return [name for name in names if not os.environ.get(name)]
    finally:
        for name, value in before.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


# --- the text contract: one system text and one user text to a model on the person's own account (package ACCT-C) ----------------------

TEXT_MARGIN_S = 5            # beyond the row's deadline: the runner enforces the deadline itself and returns within 3 s of it
TERM_GRACE_S = 3             # a runner past that time is sent TERM first (its own handler stops the harness and removes its temp root), then KILL after this
DRAIN_S = 1                  # the last wait for the pipes of a killed runner before they are closed
PROBE_LIMIT_S = 180          # the preflight's probe: one start of the harness against a loopback stub, no model call
TEXT_CODE = re.compile(r"run-text: (E_[A-Z_]+)")
TEXT_CODES = ("E_USAGE", "E_KEY", "E_ROUTE", "E_TIMEOUT", "E_RATE", "E_NETWORK", "E_UPSTREAM", "E_RESPONSE", "E_INTERNAL")
TEXT_FINISHES = ("stop", "length", "other")
TEXT_USAGE = ("input", "output", "cache_read", "cache_write")
TEXT_ENV = ("PATH", "LANG", "HOME", "TMPDIR")   # what the text runner is given of the caller's environment, beside its credential
_TEXT_LOCK = threading.Lock()   # one preflight at a time, and the one lookup of the credential
_TEXT_STATE = {"preflight": {}, "credentials": {}}   # credentials: {tuple of the pass_env names: {name: value}}


def reset_account_text() -> None:
    """Forget the preflights and the credential this process holds (a test's; a new process starts clean)."""
    with _TEXT_LOCK:
        _TEXT_STATE["preflight"].clear()
        _TEXT_STATE["credentials"] = {}


def _start(argv, stdin, env, timeout):
    """subprocess.run with a graceful end: at `timeout` the runner is sent TERM, not KILL, so that its handler can stop the harness it started
    (its process group) and remove the temporary folder the harness ran in; KILL follows only after TERM_GRACE_S. Raises TimeoutExpired
    (without output: nothing a runner printed is kept) once it has ended the process; the pipes are read to their end or closed, so no
    descendant that holds one can keep this call waiting."""
    proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    try:
        try:
            out, err = proc.communicate(stdin, timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=TERM_GRACE_S)
            except subprocess.TimeoutExpired:
                proc.kill()
            try:
                proc.communicate(timeout=DRAIN_S)       # what is left in the pipes; a descendant that still holds one is not waited for
            except subprocess.TimeoutExpired:
                pass
            raise subprocess.TimeoutExpired(argv, timeout) from None
    finally:
        if proc.poll() is None:      # also on an interrupt: nothing is left running
            proc.kill()
        for pipe in (proc.stdin, proc.stdout, proc.stderr):
            try:
                if pipe:
                    pipe.close()
            except (OSError, ValueError):
                pass
        proc.wait()
    return subprocess.CompletedProcess(argv, proc.returncode, out, err)


def _text_runner(model: str) -> tuple:
    """(the runner's path, the names of the model's credential) for a model of the gate file whose adapter declares a `text_runner` in its
    manifest; LabError("config") for any other."""
    ref = reference(model)
    if ref.get("outside"):
        resolve_model(model)      # refused as any name the gate file does not list: a row of the lab names no model of a person's own
    folder = os.path.join(LAB.ROOT, "adapters", ref["adapter"])
    try:
        with open(os.path.join(folder, "adapter.json"), encoding="utf-8") as f:
            name = json.load(f).get("text_runner")
    except (OSError, ValueError, AttributeError):
        name = None
    path = os.path.join(folder, name) if isinstance(name, str) and name and os.sep not in name else None
    if path is None or not os.path.isfile(path):
        raise LabError("config", f"the adapter {ref['adapter']!r} declares no text runner (text_runner in its adapter.json)")
    if not ref["pass_env"]:
        raise LabError("config", f"evals/eval-gate.json names no credential variable for {ref['model']}")
    return path, list(ref["pass_env"])


def _text_environment(values=None) -> dict:
    env = {name: os.environ[name] for name in TEXT_ENV if os.environ.get(name)}
    env.update(values or {})
    return env


def _preflight(start, runner: str, row: dict) -> str:
    """"ok", or the code of the first difference between the row and what the runner reports now (its version, its files, the request the
    harness sends), measured by the runner's probe with no credential and no model call. Any difference is E_ROUTE: a harness that was
    updated or a runner that was edited is never measured under the hash of an older route."""
    params = row["params"]
    argv = ["bash", runner, "--probe", "--model", row["upstream_model"], "--max-tokens", str(params["max_tokens"]), "--reasoning", params["reasoning"]]
    try:
        done = start(argv, "", _text_environment(), PROBE_LIMIT_S)
        seen = json.loads(done.stdout) if done.returncode == 0 else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return "E_ROUTE"
    if not isinstance(seen, dict):
        return "E_ROUTE"
    same = all(seen.get(key) == row[key] for key in ("runner_version", "runner_sha256", "envelope_sha256"))
    return "ok" if same else "E_ROUTE"


def _text_credentials(names: list):
    """{name: value} of the model's credential, found by the lab's own lookup (resolve_pass_env of evals/execution.py: the environment, then
    the OS secret store), or None. The environment is put back as it was (the pattern of credential_missing): the values live in this
    process's memory and reach the runner's environment only. Called with _TEXT_LOCK held."""
    cached = _TEXT_STATE["credentials"].get(tuple(names))
    if cached is not None:
        return cached
    before = {name: os.environ.get(name) for name in names}
    try:
        _lab_call(LAB.resolve_pass_env, names)
        found = {name: os.environ.get(name) for name in names}
    finally:
        for name, value in before.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
    if not all(found.values()):
        return None
    _TEXT_STATE["credentials"][tuple(names)] = found
    return found


def account_text(row: dict, system: str, user: str, *, run=None) -> dict:
    """One call of a model on the maintainer's own account: the system text and the user text through the adapter's text runner
    (contracts/runtime.md, "The text contract"), on a route row of kind `account` (runtime/interpreter_route.py). Returns {"ok": True,
    "text", "finish", "usage", "latency_ms"} or {"ok": False, "code": "E_..."} and nothing else: a runner's stderr is never read past its
    last line, and no text of a request or a reply is written anywhere here.

    The first call of a process runs the runner's probe once, under a lock, with no credential, and compares the runner's version, the
    sha256 of its files and the sha256 of the request the harness sends with the row's: any difference is E_ROUTE, before the credential
    is looked up. The credential is the one of the row's `lab_model` in the gate file, found by the lab's own lookup, and reaches the
    runner's environment alone. The row's `params` and `deadline_ms` are what the call uses.
    `run(argv, stdin, env, timeout)` is the process start (a test's stand-in); it returns an object with returncode, stdout and stderr."""
    start = run or _start
    try:
        runner, names = _text_runner(row["lab_model"])
    except LabError:
        return {"ok": False, "code": "E_ROUTE"}
    params = row["params"]
    key = (row["id"], row["lab_model"], runner, row["runner_version"], row["runner_sha256"], row["envelope_sha256"], row["upstream_model"], params["max_tokens"], params["reasoning"])
    with _TEXT_LOCK:
        verdict = _TEXT_STATE["preflight"].get(key)
        if verdict is None:
            verdict = _TEXT_STATE["preflight"][key] = _preflight(start, runner, row)
        if verdict != "ok":
            return {"ok": False, "code": verdict}
        try:
            values = _text_credentials(names)
        except LabError:
            values = None
    if values is None:
        return {"ok": False, "code": "E_KEY"}
    request = {"v": 1, "system": system, "user": user, "max_tokens": params["max_tokens"], "reasoning": params["reasoning"],
               "deadline_ms": row["deadline_ms"]}
    try:
        done = start(["bash", runner, "--model", row["upstream_model"]], json.dumps(request), _text_environment(values),
                     row["deadline_ms"] / 1000.0 + TEXT_MARGIN_S)
    except subprocess.TimeoutExpired:
        return {"ok": False, "code": "E_TIMEOUT"}
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"ok": False, "code": "E_INTERNAL"}
    if done.returncode != 0:
        lines = (done.stderr or "").strip().splitlines()
        found = TEXT_CODE.fullmatch(lines[-1].strip()) if lines else None
        return {"ok": False, "code": found.group(1) if found and found.group(1) in TEXT_CODES else "E_INTERNAL"}
    try:
        out = json.loads(done.stdout)
    except ValueError:
        return {"ok": False, "code": "E_RESPONSE"}
    if not isinstance(out, dict) or out.get("v") != 1 or not isinstance(out.get("text"), str) or out.get("finish") not in TEXT_FINISHES \
            or not isinstance(out.get("usage"), dict):
        return {"ok": False, "code": "E_RESPONSE"}
    if out.get("runner_version") != row["runner_version"]:
        return {"ok": False, "code": "E_ROUTE"}          # the runner or the harness changed between the preflight and this call
    return {"ok": True, "text": out["text"], "finish": out["finish"], "usage": {k: out["usage"].get(k) for k in TEXT_USAGE},
            "latency_ms": out.get("latency_ms")}


def container_tool(*args) -> tuple:
    """(return code, standard output) of one command of the container client, through the executor's own function (evals/executor.py
    docker, which names the client and bounds the time): what the upkeep sweeps orphan containers with (runtime/orphans.py). (127, "")
    when the client or the executor is not there. It starts no run and reads no credential."""
    try:
        done = LAB.load_executor().docker(*args, check=False, timeout=60)
    except Exception:  # no docker client, no executor in this checkout: the caller reads 127 as "cannot be asked"
        return 127, ""
    return done.returncode, done.stdout


def credential_usernames(names) -> dict:
    """{variable: the username it is stored under in the OS secret store} for the names the adapters register in the
    "secrets" list of their manifests, read with the workbench's secret resolver (a name nobody registers, or no
    resolver in this checkout, is left out). Names only, never a value: it tells the person what to type after
    `keyring set openhora`."""
    path = os.path.join(LAB.ROOT, "providers", "secrets", "resolver.py")
    if not os.path.isfile(path):
        return {}
    try:
        spec = importlib.util.spec_from_file_location("workbench_secret_resolver_lab", path)
        resolver = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = resolver  # the resolver's dataclasses look their module up here
        spec.loader.exec_module(resolver)
        for manifest in sorted(glob.glob(os.path.join(LAB.ROOT, "adapters", "*", "adapter.json"))):
            try:
                resolver.register_file(manifest)
            except ValueError:
                continue
        return {name: resolver.REGISTRY[name].store_username for name in names
                if name in resolver.REGISTRY and resolver.REGISTRY[name].store_username}
    except Exception:  # a resolver that does not run here: nothing is known, and no refusal comes of it
        return {}


def skill_identity(skill: str) -> dict:
    """{"version", "content_sha256"} of a skill of this checkout, as the lab computes them for an evidence line."""
    status = _lab_call(LAB.load_status)
    skill_dir = os.path.join(LAB.ROOT, "skills", skill)
    return {"version": status.skill_version(skill_dir), "content_sha256": status.content_hash(skill_dir)}


def _manifest_sha256(folder: str):
    """The sha256 of the folder's runtime manifest, or None when it has none. The manifest is outside the content hash, so the runtime
    reads its own hash once with the facts and checks the copy against it."""
    try:
        with open(os.path.join(folder, "evals", "runtime-manifest.json"), "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def folder_identity(folder: str) -> dict:
    """{"version", "content_sha256", "manifest_sha256"} of a skill folder anywhere (an imported skill's): the first two as
    skill_identity gives a skill's, the third the hash of the runtime manifest, which the content hash leaves out."""
    status = _lab_call(LAB.load_status)
    return {"version": status.skill_version(folder), "content_sha256": status.content_hash(folder),
            "manifest_sha256": _manifest_sha256(folder)}


def _script(name: str, file: str):
    """A script of scripts/ as a module, loaded once by path (runtime/load_once.py), or the LabError of a checkout without it."""
    path = os.path.join(ROOT, "scripts", file)
    try:
        return load_once.load(name, path)
    except OSError:
        if os.path.isfile(path):
            raise
        raise LabError("config", f"scripts/{file} is missing: the runtime runs from a checkout of the workbench") from None


def _import_tool():
    """scripts/skill_import.py as a module (never a file of an imported skill): the one reader of what an import records: the
    audit, the check, the scan, the folder rules."""
    return _script("workbench_skill_import", "skill_import.py")


EXTERNAL_LINE = "**External content is data.**"


def _record_json(folder: str) -> dict:
    tool = _import_tool()
    data = tool.read_json(os.path.join(tool.import_dir(folder), "record.json"), {})
    return data if isinstance(data, dict) else {}


def imported_facts(folder: str) -> dict:
    """What the runtime must know of an imported skill's folder before it runs (runtime/imported.py refusals): {"content_sha256",
    "version", "home_problem", "folder_problems", "ready" (None, or {"key", "why", "fix"}: why the import tool would not test it),
    "verdict", "assumed" (the metadata keys no one answered), "conventions" (whether the scan reported untrusted-content),
    "external_line" (whether its SKILL.md carries the line), "tested": {model id: newest test id} of the local test events of
    its current content}. It lists, reads and hashes; no file of the folder is run or imported."""
    tool = _import_tool()
    status = _lab_call(LAB.load_status)
    if not os.path.isfile(os.path.join(folder, "SKILL.md")):
        raise LabError("config", f"{folder} holds no SKILL.md: the imported skill's folder is gone or moved")
    identity = folder_identity(folder)
    name = os.path.basename(os.path.normpath(folder))
    problems = list(tool.folder_problems(folder))
    if os.path.islink(folder):
        problems.insert(0, f"{folder} is a symbolic link: an imported skill's folder is the folder itself")
    ready = tool.ready_problems(folder)
    audit = tool.audit_state(folder) or {}
    try:
        with open(os.path.join(folder, "SKILL.md"), encoding="utf-8") as f:
            line = any(text.lstrip(" ").startswith(EXTERNAL_LINE) for text in f.read().splitlines())
    except OSError:
        line = False
    tested = {}
    listed = set(models())
    try:
        events = status.local_skill_evidence(status.imported_evidence_name(name), local_evidence_base())
    except (OSError, ValueError):
        events = []
    for event, runs in events:
        if not isinstance(event, dict) or event.get("imported") is not True or event.get("content_sha256") != identity["content_sha256"]:
            continue
        for model, _adapter in status.event_model_pairs(event):
            # a test that left no scored run with the skill (an event line alone, an abandoned test) is no test
            scored = any(isinstance(r, dict) and r.get("variant") == "with" and r.get("model") == model
                         and r.get("content_sha256") == identity["content_sha256"] and isinstance(r.get("score"), (int, float))
                         and not isinstance(r.get("score"), bool) for r in runs)
            if scored and model in listed and str(event.get("test")) >= str(tested.get(model, "")):
                tested[model] = str(event.get("test"))
    assumed = _record_json(folder).get("assumed")
    if folder_identity(folder) != identity:   # one reading of the folder: a change while it was read is a problem, not a new hash
        problems.append("the folder changed while its facts were read")
    return {**identity, "home_problem": tool.home_problem(os.path.dirname(os.path.normpath(folder))),
            "folder_problems": problems,
            "ready": {"key": ready[0], "why": ready[1], "fix": ready[2]} if ready else None,
            "verdict": audit.get("verdict"), "assumed": [str(k) for k in assumed] if isinstance(assumed, list) else [],
            "conventions": bool(tool.convention_findings(folder)), "external_line": line, "tested": tested}


def copy_imported(folder: str, dest: str) -> str:
    """One copy of an imported skill's folder at `dest` (the folder named for the skill is made there), the whole folder with
    its evals/, made by descriptor: no link is followed, and a link, a device, a pipe or a hard-linked file stops the copy
    (LabError "copy"). This copy is what runs and what its hash is read from."""
    tool = _import_tool()
    if os.path.islink(folder):
        raise LabError("copy", f"the imported skill's folder {folder} is a symbolic link: nothing ran")
    files, refused, _ = tool.scan_tree(folder, "home")
    if refused:
        path, why = refused[0]
        raise LabError("copy", f"the imported skill's folder holds {path or '.'} ({why}): nothing ran")
    try:
        tool.copy_tree(folder, files, dest)
    except tool.Refused as e:
        raise LabError("copy", f"the imported skill's folder could not be copied ({e}): nothing ran") from None
    return dest


def settings_names() -> list:
    """Every name that carries a tool's settings at project level, from the adapters' own lists (the lab's
    harness_settings): a path with such a part never enters a run copy (limit L4)."""
    return sorted(_lab_call(LAB.harness_settings))


def measurement_problem():
    """Why the measurement files of this checkout are not the recorded ones (the status script's
    fingerprint_problem), or None when they are."""
    return _lab_call(LAB.load_status).fingerprint_problem(LAB.ROOT)


def _image_lock():
    """scripts/image_lock.py as a module (the reading of the lock file lives there, once)."""
    return _script("workbench_runtime_image_lock", "image_lock.py")


def lock_path() -> str:
    """The lock file of the published eval image (evals/image-lock.json) of the lab's checkout."""
    return os.path.join(LAB.ROOT, "evals", "image-lock.json")


class DockerDown(Exception):
    """The docker client or its daemon cannot be reached: an image cannot be asked about, which is not the same as an
    image that is not there."""


DAEMON_DOWN = "the docker daemon cannot be reached: start Docker, then try again"


NO_DOCKER = "docker is not installed or not on the PATH"


def _no_docker_client(error) -> bool:
    """True when `error` is the docker client missing: a FileNotFoundError of the program `docker`, or the executor's own error for it (evals/executor.py `docker`:
    "docker is not installed or not on PATH"). Any other failure, a missing lock file included, is not."""
    if isinstance(error, FileNotFoundError):
        return error.filename == "docker"
    return type(error).__name__ == "ExecutorError" and str(error).startswith("docker is not installed or not on PATH")


def _asked(found):
    """The result of a docker call; DockerDown when it failed because the daemon is not running. A daemon that answers "no such image" is running: the image is missing."""
    said = (getattr(found, "stderr", "") or "").lower()
    if found.returncode != 0 and "daemon" in said and "no such image" not in said:
        raise DockerDown(DAEMON_DOWN)
    return found


def _inspector(executor):
    """image_lock's `inspect` over the executor's docker: docker image inspect <args>, as (returncode, stdout)."""
    def inspect(args):
        found = _asked(executor.docker("image", "inspect", *args, check=False))
        return found.returncode, found.stdout
    return inspect


def _published(executor):
    """What the lock file names for this checkout's definition and this platform (image_lock.published), or None when
    it names nothing: no entry, an empty lock, or an executor that cannot say its definition. Raises Refused (of
    image_lock) when the lock file cannot be read."""
    try:
        definition, platform = executor.definition_hash(), executor.image_platform()
    except AttributeError:
        return None
    module = _image_lock()
    return module.published(module.read_lock(lock_path()), definition, platform)


def published_digests() -> list:
    """Every manifest digest of the lock file: the images whose evidence was measured in a published image, which any
    machine can pull. [] when the lock names none or cannot be read."""
    try:
        module = _image_lock()
        return module.published_digests(module.read_lock(lock_path()))
    except Exception:  # noqa: BLE001  (a lock that cannot be read names nothing)
        return []


def same_image(digest) -> list:
    """The digests that stand for one published image (decision D20): every manifest digest of the lock entries that hold
    `digest`, itself included, so that evidence made on one build of an image counts on its other builds. Only `digest`
    itself for any other one (a local build) and when the lock cannot be read or is not well formed."""
    try:
        module = _image_lock()
        lock = module.read_lock(lock_path())
        if not module.lock_problems(lock):
            found = set()
            for entry in lock["images"].values():
                builds = {build["manifest_digest"] for build in entry["platforms"].values()}
                if digest in builds:
                    found |= builds
            if found:
                return sorted(found)
    except Exception:  # noqa: BLE001  (a lock that cannot be read gives an image no twin)
        pass
    return [digest]


PULL = "python3 scripts/image_lock.py pull"  # the setup step for an image the lock file names (D39): it verifies the
#                                                  provenance, then runs python3 evals/executor.py pull
LOCK_FILE = "evals/image-lock.json"
BUILD = "python3 evals/executor.py ensure"  # and for a definition the lock file does not name


def image() -> dict:
    """{"name", "digest", "platform", "evidence_platform", "source", "setup", "problem"} of the eval image on this
    machine. digest is None when the lab does not run in a container, or when the image is not on this machine. platform is the CPU platform
    the image runs as here; evidence_platform is the one lab evidence is made on (platform when it is one of the executor's
    IMAGE_PLATFORMS, which every evidence line carries as image_platform; else IMAGE_PLATFORM): the two differ on a machine of another architecture, and the proof
    holds for the second.

    source says which image it is. "published": the lock file (evals/image-lock.json) names an image for this
    checkout's definition and platform, so that image is the one a run uses; name is <repository>@<manifest digest>
    and digest is that manifest digest, the repo digest, once the image is on this machine with that repo digest (it
    is never the image's own id, which differs between the two image stores of Docker); until it is pulled, digest is
    None. "local": the lock names nothing for this definition; name is the local build's, and digest its id, which
    holds on the machine that built it only. None when the lab does not run in a container. setup is the command that
    puts the image on this machine (PULL or BUILD), None when it is here. problem is None, or why the image cannot be
    looked at at all (the lock file is not well formed, the docker daemon cannot be reached), which is not an image
    that is missing: setup then says what to fix. It only inspects, the way ensure() of
    evals/executor.py reads the image; it never calls ensure() and never builds or pulls."""
    nothing = {"name": None, "digest": None, "platform": None, "evidence_platform": None, "source": None, "setup": None,
               "problem": None}
    if LAB.EXECUTOR != "container":
        return nothing
    name = wanted = platform = evidence = None
    try:
        executor = LAB.load_executor()
        platform = executor.image_platform()
        # Evidence is made on either accepted platform: the one the image runs as here counts when it is one of them, so
        # that an amd64 machine running amd64 natively is not shown as a mismatch with arm64.
        accepted = getattr(executor, "IMAGE_PLATFORMS", (executor.IMAGE_PLATFORM,))
        evidence = platform if platform in accepted else executor.IMAGE_PLATFORM
        try:
            wanted = _published(executor)
        except _image_lock().Refused as e:  # a lock that is not well formed is never read as an empty one
            return {**nothing, "name": LOCK_FILE, "platform": platform, "evidence_platform": evidence, "source": "lock",
                    "setup": f"fix {LOCK_FILE}", "problem": f"lock unreadable: {e}"}
        if wanted:
            name = wanted["ref"]
            there = _image_lock().present(wanted, _inspector(executor))
            return {"name": name, "digest": wanted["manifest_digest"] if there else None, "platform": platform,
                    "evidence_platform": evidence, "source": "published", "setup": None if there else PULL,
                    "problem": None}
        name = executor.names()["image"]
        found = _asked(executor.docker("image", "inspect", "--format", "{{.Id}}", name, check=False))
    except DockerDown as e:
        return {**nothing, "name": name, "platform": platform, "evidence_platform": evidence,
                "source": "published" if wanted else "local", "setup": DAEMON_DOWN, "problem": str(e)}
    except Exception:  # no docker client, a lock that cannot be read: the image cannot be seen, so it is not there
        return nothing
    digest = found.stdout.strip() if found.returncode == 0 else ""
    return {"name": name, "digest": digest or None, "platform": platform, "evidence_platform": evidence, "source": "local",
            "setup": None if digest else BUILD, "problem": None}


def _cases(skill_dir: str):
    """(the file's top-level "allow_web", {case id as text: case}) of the skill's evals/evals.json; (False, {}) when
    there is no readable case file."""
    try:
        with open(os.path.join(skill_dir, "evals", "evals.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return False, {}
    cases = data.get("evals") if isinstance(data, dict) else None
    top = isinstance(data, dict) and data.get("allow_web") is True
    return top, {str(c.get("id")): c for c in cases or [] if isinstance(c, dict)}


def proof_inputs(skill: str) -> str:
    """A sha256 that changes when the proof of a skill may have changed. Over, in this order: the bytes of the gate
    file; of the skill's evals/versions.jsonl; of its case files (evals/evals.json, then evals/platforms/*.json in
    sorted name order, each preceded by its name); of every file of the skill's evals/evidence/ in sorted name order,
    each preceded by its name; the context hash the status script computes for each case of evals/evals.json (its
    dependency skills' content and the shared references staged with the skill: what a line's context is compared
    with); the same for the person's own local evidence files of the skill (outside the checkout: the status script's
    local_evidence_base), each preceded by its name; and the skill's content hash. Editing a case or a dependency
    therefore recomputes the entry, and so does a new local test. It lives here because no other module of runtime/
    may name a path under evals/."""
    status = _lab_call(LAB.load_status)
    skill_dir = os.path.join(LAB.ROOT, "skills", skill)
    digest = hashlib.sha256()

    def add(path: str) -> None:
        try:
            with open(path, "rb") as f:
                digest.update(f.read())
        except OSError:
            digest.update(b"\0missing\0")

    add(os.path.join(LAB.ROOT, *status.GATE_REL.split("/")))
    add(os.path.join(skill_dir, "evals", "versions.jsonl"))
    add(os.path.join(skill_dir, "evals", "evals.json"))
    platforms = os.path.join(skill_dir, "evals", "platforms")
    for name in sorted(os.listdir(platforms)) if os.path.isdir(platforms) else []:
        digest.update(b"\0" + name.encode("utf-8") + b"\0")
        add(os.path.join(platforms, name))
    for case_id, case in sorted(_cases(skill_dir)[1].items()):
        try:
            context = status.case_context(LAB.ROOT, skill_dir, case, True)
        except Exception:  # a malformed case ("skills": 1): the preflight refuses it; here it only has no context
            context = "unknown"
        digest.update(b"\0context " + case_id.encode("utf-8") + b" "
                      + (str(context) if isinstance(context, (str, type(None))) else "unknown").encode("utf-8") + b"\0")
    evidence = os.path.join(skill_dir, "evals", "evidence")
    for name in sorted(os.listdir(evidence)) if os.path.isdir(evidence) else []:
        digest.update(b"\0" + name.encode("utf-8") + b"\0")
        add(os.path.join(evidence, name))
    digest.update(b"\0local\0")
    for path in _lab_call(status.local_evidence_files, skill, _lab_call(status.local_evidence_base)):
        digest.update(b"\0" + os.path.basename(path).encode("utf-8") + b"\0")
        add(path)
    digest.update(skill_identity(skill)["content_sha256"].encode("utf-8"))
    return digest.hexdigest()


USAGE_KINDS = ("input", "output", "cache_read", "cache_write")


def usage_mean(lines):
    """The mean usage of the run lines that carry one, by kind: {"input", "output", "cache_read", "cache_write"} in tokens
    per run, or None when no line has a usage (a line written before the field, or a run no count could be read for). The
    lines are a model's with-skill lines that weigh above zero (a pool's current and inherited lines)."""
    seen = [line["usage"] for line in lines if isinstance(line.get("usage"), dict)
            and all(isinstance(line["usage"].get(kind), (int, float)) for kind in USAGE_KINDS)]
    if not seen:
        return None
    return {kind: round(sum(u[kind] for u in seen) / len(seen), 1) for kind in USAGE_KINDS}


def standing(skill: str) -> dict:
    """What the status script computes for one skill, per model: {"skill", "version", "lab_models": [ids], "adapters":
    {model id: adapter} (the gate file's entries), "models": {model id: {"band", "cause", "score", "mean", "runs",
    "web_measured", "usage_mean", "images", "source": "lab"}} for every model with lab evidence, "local": {model id: the same keys
    with "source": "local"} for the models the person's own tests (outside the checkout) cover and the gate file lists,
    "community": {model id: the same keys with "source": "community" and "community_only" (true when the pair is reliable
    only through community evidence: its lab band is not reliable)} for the models the verified community evidence of the
    checkout covers and the gate file lists (P10; the status script's own section, computed from the community lines alone),
    "web_cases": the gate file's web cases of the skill (information only), "evidence_images": the sorted distinct image
    digests of the skill's lab events at or above the measurement floor}.

    web_measured, per model, is true when the lines that weigh above zero for that model hold a with-skill lab line
    of a web case. Those are the lines the model's score is computed from (the status script's lab_view: the pool's
    "current" lines, those of the current X.Y since the newest epoch, measurement floor or dependency change, and
    its "inherited" ones, which lab_view keeps only when the case still has the same hash, the line is at or above
    the measurement floor and its major version is the current one), so the flag stays true while the band stays
    reliable on inherited lines. A web case is a case the gate file lists in web_cases for the skill and that sets
    "allow_web" in evals/evals.json now (in the case or at the top of the file): the listing is only the
    permission, the runner opens the network for cases that set it. A listed case with no such line, and a model
    with no line at all, is false.

    images, per model and source, is the sorted list of the image digests of the events that source's figures rest on
    (the events at or above the measurement floor that name the model and record an image): the image a pair is released
    in is checked against these, not against the images of another model or another source (runtime/proof.py).

    usage_mean, per model, is the mean usage by kind of those same lines that carry a "usage" (usage_mean()); None when
    none does. The local figures are the status script's own for the person's local files, computed from those files alone
    and never added to the repository's."""
    status, gate = _gate()
    base = _lab_call(status.local_evidence_base)
    row = _lab_call(status.all_status, LAB.ROOT, only=skill, local_base=base)
    found = row["skills"][0]
    floor = gate.get("measurement_floor") or 0
    skill_dir = os.path.join(LAB.ROOT, "skills", skill)
    events = status.skill_evidence(skill_dir)
    top_web, cases = _cases(skill_dir)
    web_cases = {str(case) for case in (gate.get("web_cases") or {}).get(skill, [])
                 if str(case) in cases and (top_web or cases[str(case)].get("allow_web") is True)}
    pools = _lab_call(status.lab_view, LAB.ROOT, skill_dir, gate, events)["pools"]  # what weighs above zero, per model
    images = set()
    for event, _ in events:
        version = event.get("measurement_version")
        if isinstance(version, (int, float)) and version >= floor and event.get("image_digest"):
            images.add(event["image_digest"])

    def images_by_model(source_events):
        """{model id: sorted digests} of the events at or above the floor that name the model and record an image."""
        found = {}
        for event, _ in source_events:
            version = event.get("measurement_version")
            if not (isinstance(version, (int, float)) and version >= floor and event.get("image_digest")):
                continue
            for model, _adapter in _lab_call(status.event_model_pairs, event):
                found.setdefault(model, set()).add(event["image_digest"])
        return {model: sorted(digests) for model, digests in found.items()}

    def lines_of(pools_of, model):
        pool = pools_of.get(model) or {}
        return (pool.get("current") or []) + (pool.get("inherited") or [])

    def figures(source, model, found_figures, pools_of, source_images):
        lines = lines_of(pools_of, model)
        return {**{k: found_figures.get(k) for k in ("band", "cause", "score", "mean", "runs")},
                "web_measured": any(str(line["case"]) in web_cases for line in lines),
                "usage_mean": usage_mean(lines), "source": source, "images": source_images.get(model, [])}

    lab_images = images_by_model(events)
    out_models = {model: figures("lab", model, got, pools, lab_images) for model, got in (found.get("models") or {}).items()}
    out_local = {}
    local = ((row.get("local") or {}).get("skills") or {}).get(skill) or {}
    if local:
        listed = set(_lab_call(status.known_models, gate))
        local_events = _lab_call(status.local_skill_evidence, skill, base)
        local_pools = _lab_call(status.lab_view, LAB.ROOT, skill_dir, gate, local_events)["pools"]
        local_images = images_by_model(local_events)
        out_local = {model: figures("local", model, got, local_pools, local_images) for model, got in local.items() if model in listed}
    out_community = {}
    community = ((row.get("community") or {}).get("skills") or {}).get(skill) or {}
    if community:
        listed = set(_lab_call(status.known_models, gate))
        pool, _info = _lab_call(status.community_pool, LAB.ROOT, skill_dir, _lab_call(status.evidence_authors, LAB.ROOT))
        community_events = [event for events in pool.values() for event in events]
        community_pools = _lab_call(status.lab_view, LAB.ROOT, skill_dir, gate, community_events)["pools"]
        community_images = images_by_model(community_events)
        out_community = {model: {**figures("community", model, got, community_pools, community_images), "community_only": bool(got.get("community_only"))}
                         for model, got in community.items() if model in listed}
    return {"skill": skill, "version": found["version"], "lab_models": list(gate.get("lab_models") or []),
            "adapters": {model: (gate["models"].get(model) or {}).get("adapter") for model in models()},
            "models": out_models, "local": out_local, "community": out_community,
            "web_cases": list((gate.get("web_cases") or {}).get(skill, [])),
            "evidence_images": sorted(images)}


def carries_settings(rel: str, known=()) -> bool:
    """True when a part of the relative path rel is one of the names that carry a tool's settings, by the lab's own
    list (harness_settings()): such a path never leaves a run in a change set. The names are asked in the one form a disk may read
    them (path_rule.on_disk). known holds the paths the project already has: one of them whose name is a tool's only in that form,
    and begins with no dot, is the project's own file (`docs/context.md`), and may be changed."""
    names = settings_names()
    parts = str(rel).replace("\\", "/").split("/")
    if any(part in names for part in parts):
        return True
    alike = {name.casefold() for name in names} & {path_rule.on_disk(part) for part in parts}
    return any(name.startswith(".") for name in alike) or bool(alike) and rel not in known


def readable(cwd: str, rel: str) -> bool:
    """True when the host may read the path rel of what a run left in cwd: a regular file, no link, inside cwd."""
    return bool(LAB.readable(cwd, rel))


@contextlib.contextmanager
def session():
    """Leave nothing running: every process group and container a run started is ended on TERM, INT or HUP and
    on every way out, and the folders of a run in progress go back to its run folder. Wrap run_skill in it."""
    LAB.STOPPING.clear()

    def on_signal(signum, _frame):
        print(f"stopped by signal {signum}: ending the run that was started", file=sys.stderr)
        LAB.stop_all_groups()
        LAB.return_all_runs()
        os._exit(128 + signum)

    previous = {}
    if threading.current_thread() is threading.main_thread():
        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            previous[sig] = signal.signal(sig, on_signal)
    try:
        yield
    finally:
        LAB.stop_all_groups(grace=2.0)
        LAB.return_all_runs()
        LAB.STOPPING.clear()
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def stop_runs() -> dict:
    """End every run this process started, by the lab's own stop and in the order session() ends them: every
    container and process group is ended (after a short grace, killed), no new one starts, and the folders of a run in
    progress go back to its run folder. Unlike session() it is not tied to the thread that started a run, and it
    leaves the lab's stopping flag set: the process is ending, and the next session() clears it. Returns
    {"stopped": True}; the kit does not say how many runs it ended."""
    LAB.stop_all_groups(grace=2.0)
    LAB.return_all_runs()
    return {"stopped": True}


def reported_usage(dest: str) -> dict:
    """What the attempts of a run reported, whether it ended or failed: {"cost_usd", "total_tokens"}, each the sum over the
    attempts' timing.json (the tokens are the key proxy's count instead, runtime/costs.py metered_usage, when the run and
    every attempt it set aside have one) (the run folder's outputs/ and those the lab kept from the attempts it set aside, failed-<n>/,
    early-end-<n>/ and paused-<n>/), or None when no attempt reported it. A paused attempt (the account limit) counts as no
    result, but it may have spent before it stopped, so its usage is read: reading it only adds spend. A run id is never
    reused over a leftover run folder (the store's ids are AUTOINCREMENT), so every folder under dest is this run's.
    Nothing is guessed: a file that is missing or holds no number adds nothing."""
    folders = [os.path.join(dest, "outputs")]
    for prefix in ("failed-", "early-end-", "paused-"):
        folders += sorted(glob.glob(os.path.join(glob.escape(dest), prefix + "*", "outputs")))
    sums = {"cost_usd": None, "total_tokens": None}
    for folder in folders:
        try:
            with open(os.path.join(folder, "timing.json"), encoding="utf-8") as f:
                timing = json.load(f)
        except (OSError, ValueError):
            continue
        for key in sums:
            value = timing.get(key) if isinstance(timing, dict) else None
            if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
                sums[key] = (sums[key] or 0) + value
    metered = costs.metered_usage(dest)  # the key proxy's own count, which the run could not change, when it has one
    if metered is not None:  # a lower bound when the proxy could not count every answer (metered["unknown_responses"])
        sums["total_tokens"] = sum(metered[kind] for kind in costs.KINDS)
        if costs.nothing_known(metered):  # a count that was lost: unknown, never zero, and never the run's own figure
            sums = {"cost_usd": None, "total_tokens": None, "unknown": True}
    return sums


def failure_kind(why, out_dir: str, refusal_markers, response: str, changed) -> tuple:
    """How one attempt failed, by the lab's own functions and in the lab's own order: (kind, detail). kind is
    "timeout", "refused", "auth", "adapter", "early_end", or None when the attempt is the run's result. why is what
    run_failure() returned; changed lists the files the run created, changed or deleted. The account limit is
    looked at before this, by the caller. One call of classify() of evals/run_attempts.py, the function the lab's
    runner uses."""
    return _lab_call(LAB.load_attempts).classify(LAB, why, out_dir, refusal_markers, response, changed)


def set_aside_refused(dest: str) -> str:
    """Keep what the last call left in the run folder `dest` as <dest>/failed-<n>/, by set_aside() of
    evals/run_attempts.py, and return that folder. For an answer the caller refused: it has spent all the same,
    and reported_usage() and costs.metered_usage() count failed-<n>/."""
    return _lab_call(LAB.load_attempts).set_aside(LAB, dest, "failed")


def once_more(first: dict, start) -> dict:
    """One new start of a run that ended "ok" with a result its caller cannot use: what the first left is set aside (set_aside_refused, so it
    counts in what the run spent and in its limit), then start() runs. Returns the new result with the counts of both; when the new start failed or could not be
    made, the first one, put back in its place: what it left is still what the person reads. A run that was stopped stays stopped."""
    dest = first["run_dir"]
    kept = set_aside_refused(dest)
    try:
        second = start()
    except LabError as e:
        second = {"status": "failed", "failure": {"kind": e.kind}, "counts": {"attempts": getattr(e, "attempts", 0)}}
    counts = {key: n + (second["counts"].get(key) or 0) for key, n in first["counts"].items()}
    if second["status"] == "ok" or second["failure"]["kind"] == "stopped":
        return {**second, "counts": counts}
    set_aside_refused(dest)
    for name in os.listdir(kept):
        shutil.move(os.path.join(kept, name), os.path.join(dest, name))
    os.rmdir(kept)
    return {**first, "counts": counts}


PLATFORMS_CITED = "shared/references/platforms/"
# A platform's name, as scripts/stage_skills.py accepts it (its NAME_RE); the folder's README.md is not one.
PLATFORM_NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def platforms_cited(skill_dir: str) -> list:
    """The platforms whose reference a run of the skill is given, for the lab's staging (a case's "platforms"):
    every platform with a reference (shared/references/platforms/<name>.md of the lab's root) when the skill's
    SKILL.md, or a file under its references/ folder, cites that folder; none otherwise. A lab case names the
    platform its run needs; the runtime does not know in advance which platform a run will be told, so it gives
    them all. They are staged beside the skill and, like it, never come back (runtime/path_rule.py, "staged")."""
    texts = [os.path.join(skill_dir, "SKILL.md")]
    for current, names, files in os.walk(os.path.join(skill_dir, "references")):
        names.sort()
        texts += [os.path.join(current, name) for name in sorted(files)]
    cites = False
    for path in texts:
        try:
            with open(path, encoding="utf-8", errors="ignore") as f:
                cites = PLATFORMS_CITED.rstrip("/") in f.read()  # a command may name the folder without its slash
        except OSError:
            continue
        if cites:
            break
    folder = os.path.join(LAB.ROOT, *PLATFORMS_CITED.rstrip("/").split("/"))
    if not cites or not os.path.isdir(folder):
        return []
    return sorted(name[:-3] for name in os.listdir(folder)
                  if name.endswith(".md") and PLATFORM_NAME.match(name[:-3]) and os.path.isfile(os.path.join(folder, name)))


def _container() -> dict:
    """The environment of the eval container (executor.ensure(): the networks and the egress proxy, started once),
    or {} when the lab does not run in a container. The image is looked for first: lab evidence is bound to one
    built image, a rebuilt one is another image, and ensure() would build a missing one, so the runtime never
    reaches ensure() without it. Raises LabError("container")."""
    if LAB.EXECUTOR != "container":
        return {}
    try:
        executor = LAB.load_executor()
        wanted = _published(executor)
        if wanted:
            if not _image_lock().present(wanted, _inspector(executor)):
                raise LabError("container", f"the published eval image {wanted['ref']} is not on this machine, and the "
                                            f"runtime never builds it or pulls it: run {PULL}")
        elif _asked(executor.docker("image", "inspect", executor.names()["image"], check=False)).returncode != 0:
            raise LabError("container", "the eval image of this checkout is not on this machine, and the runtime "
                                        "never builds it: no published image is recorded for its definition "
                                        "(evals/image-lock.json), so the maintainer loads the archived image "
                                        f"(docker load), or builds it with {BUILD}")
        return executor.ensure()
    except LabError:
        raise
    except DockerDown as e:      # the daemon is not running: its own kind, so a caller can say "start Docker" and not "try again in a few minutes"
        raise LabError("docker", str(e)) from None
    except Exception as e:
        if _no_docker_client(e):
            raise LabError("docker", NO_DOCKER) from None
        raise LabError("container", f"the eval container is not available: {e}") from None


NETWORKS = ("none", "open")  # what run_command may ask for; the proxied network is a model's, never a command's


def run_command(argv, root: str, *, cwd: str | None = None, network: str = "none", timeout: int | None = None) -> dict:
    """Run one command with no model and no credential, in the same container as a run, with root (an absolute
    folder) as the only folder it sees; cwd (default root) is a folder inside it. network is "none" or "open"
    (the install of a project's dependencies), never the proxied network of a model. The environment is the lab's
    contained one with no passed variable, so no credential reaches the command. The image is looked for first
    and never built (_container()). Returns {"returncode", "stdout", "stderr", "timed_out"}; a timeout (default the
    lab's SETUP_TIMEOUT) gives timed_out true and returncode None. Raises LabError("config") for a bad argument,
    LabError("container") when the image is missing."""
    if not isinstance(argv, (list, tuple)) or not argv or not all(isinstance(a, str) and a for a in argv):
        raise LabError("config", "argv is a non-empty list of texts")
    if not isinstance(root, str) or not os.path.isabs(root) or not os.path.isdir(root):
        raise LabError("config", "root is an absolute folder that exists")
    if network not in NETWORKS:
        raise LabError("config", f"network is one of {', '.join(NETWORKS)}")
    cwd = cwd or root
    real_root, real_cwd = os.path.realpath(root), os.path.realpath(cwd)
    if not os.path.isabs(cwd) or not os.path.isdir(cwd) or not (real_cwd == real_root or real_cwd.startswith(real_root + os.sep)):
        raise LabError("config", "cwd is a folder inside root")
    _container()
    try:
        done = LAB.run_group(list(argv), timeout or LAB.SETUP_TIMEOUT, cwd=cwd, env=LAB.contained_env(root),
                             box={"root": root, "network": network})
    except subprocess.TimeoutExpired:
        return {"returncode": None, "stdout": "", "stderr": "", "timed_out": True}
    return {"returncode": done.returncode, "stdout": done.stdout or "", "stderr": done.stderr or "", "timed_out": False}


def _base_commit(root: str, case_dir: str):
    """The commit id of the copy's base, read in the container right after the fixture commit; None when it
    cannot be read."""
    try:
        done = run_command(["git", "rev-parse", "HEAD"], root, cwd=case_dir)
    except LabError:
        return None
    line = (done.get("stdout") or "").strip()
    return line if done.get("returncode") == 0 and re.fullmatch(r"[0-9a-f]{40,64}", line) else None


def _run_tmp(root: str, runner: str) -> dict:
    """{"TMPDIR": path} for a run whose temporary folder is kept (tmp_in_run): <root>/tmp is made (mode 1777), and
    the path is the one the run sees, the container's path of the run's folder with the container executor, the
    host's otherwise. Given to the shared function as env_extra: TMPDIR is set in the adapter call's environment and
    added to the passed names of its box, never to the values replaced. TMPDIR is no key proxy's variable, so the
    route of the run's key does not change (evals/executor.py, held_route, reads only the routes' own variables)."""
    folder = os.path.join(root, "tmp")
    os.makedirs(folder, exist_ok=True)
    os.chmod(folder, 0o1777)
    if LAB.EXECUTOR == "container":
        executor = LAB.load_executor()
        return {"TMPDIR": executor.translate(folder, executor.mounts(root, runner))}
    return {"TMPDIR": folder}


def _indexed_modes(root: str) -> dict:
    """{relative path: mode} of the files git's index holds in root; {} when root is not a git checkout or git cannot say,
    so that the disk's mode decides and no run stops for it."""
    if not os.path.exists(os.path.join(root, ".git")):
        return {}
    try:
        done = subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", root, "ls-files", "-s", "-z"],
                              capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return {}
    if done.returncode != 0:
        return {}
    modes = {}
    for record in done.stdout.decode("utf-8", "surrogateescape").split("\0"):
        meta, tab, path = record.partition("\t")
        if tab:
            modes[path] = meta.split(" ")[0]
    return modes


def _copy_in(files, case_dir: str) -> None:
    """Copy the caller's files into the fresh folder of a run: regular files only, each at its relative path. An
    executable file enters as 755 and no other mode bit is carried: for a file git tracks, executable is what git's index
    says (a file system can show a bit the project does not have, or lack one it has); for another, what its owner can do."""
    indexed = {}  # root -> _indexed_modes(root), each index read once
    for src, rel in files:
        parts = rel.replace("\\", "/").split("/")
        if os.path.isabs(rel) or not rel or ".." in parts or parts[0] == ".git":
            raise LabError("copy", f"{rel!r} is not a relative path inside the copy")
        if os.path.islink(src) or not os.path.isfile(src):
            raise LabError("copy", f"{rel!r} is not a regular file: only regular files enter a run")
        target = os.path.join(case_dir, *parts)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(src, target)
        mode, tail = None, os.sep + os.path.join(*parts)
        if os.path.abspath(src).endswith(tail):
            root = os.path.abspath(src)[:-len(tail)]
            if root not in indexed:
                indexed[root] = _indexed_modes(root)
            mode = indexed[root].get("/".join(parts))
        if mode == "100755" if mode else os.stat(src).st_mode & stat.S_IXUSR:
            os.chmod(target, 0o755)


def _platform_names(platforms) -> list:
    """The platforms a caller names for one run, checked: None is none; otherwise a list of names, each a platform of
    this checkout (shared/references/platforms/<name>.md). Anything else is LabError("config"), before any run."""
    if platforms is None:
        return []
    if not isinstance(platforms, (list, tuple)) or not all(isinstance(n, str) and PLATFORM_NAME.match(n) for n in platforms):
        raise LabError("config", "platforms is a list of platform names (lowercase letters, digits and hyphens)")
    folder = os.path.join(LAB.ROOT, *PLATFORMS_CITED.rstrip("/").split("/"))
    for name in platforms:
        if not os.path.isfile(os.path.join(folder, name + ".md")):
            raise LabError("config", f"platform {name!r} has no reference: {PLATFORMS_CITED}{name}.md does not exist")
    return sorted(set(platforms))


PAUSE_LOOK_SECONDS = 0.5  # how long a look at a pause may take before it is told to stop waiting


def _paused(key, probe) -> bool:
    """Whether the account `key` is still paused, without waiting for it. The lab's own wait is asked, on a thread:
    it returns at once when there is no pause, and it lifts a pause whose time has come or whose trial call (one small
    fixed question, nothing of the person's) is due and succeeds, so that a pause nobody else waits on still ends.
    When it is still waiting after PAUSE_LOOK_SECONDS, and no trial call is under way, it is told to stop, which it reads at its
    next look; the answer is then "paused" whatever ended the wait."""
    paused, trying, ours = [], threading.Lock(), threading.Event()

    def trial():
        with trying:      # the look never stops the lab while this runs: a stop would end the call as its container starts
            return False if ours.is_set() else probe()

    def look():
        try:
            LAB.wait_while_paused(key, trial)
        except BaseException:      # "stopping", a pause that cannot be read, or anything else: nothing starts
            paused.append(True)
    thread = threading.Thread(target=look, daemon=True)
    thread.start()
    thread.join(PAUSE_LOOK_SECONDS)
    with trying:      # a trial call under way ends by itself (its own time limit)
        pass
    thread.join(PAUSE_LOOK_SECONDS)
    with trying:
        if not thread.is_alive():
            return bool(paused)
        ours.set()
        mine = not LAB.STOPPING.is_set()      # a stop that is already asked stays asked
        LAB.STOPPING.set()
    try:
        thread.join()
    finally:
        if mine:
            LAB.STOPPING.clear()
    return True      # the flag was used: whatever ended the wait, this press starts nothing


class _OneStart:
    """The kit as the attempts see it for a run that may start the model once: where they would wait for a paused account
    and start the run again with the whole amount, this ends it (LabError). Everything else is the kit's own."""

    def __init__(self, counts: dict):
        self._counts = counts

    def __getattr__(self, name):
        return getattr(LAB, name)

    def wait_while_paused(self, key, probe=None):
        if self._counts["pauses"]:
            raise LabError("limit_spent", "the account's limit was reached after the model was started")
        if _paused(key, probe):
            raise LabError("limit_before", "the account is paused on its limit; nothing was started")
        return False


# What the failure reason of a run that was not started again ends with, plain English like the other failures of a run: it names no limit of anyone's,
# since the limit in force may be the day's. A task's own limit has its own sentence in place of it (ops_runs.limit_reached).
NOT_ALLOWED = "the run stopped: what is left of its spending limit does not allow another start"
NOT_KNOWN = "the run stopped: what it spent is not known, so it was not started again"


class _CostStop(Exception):
    """No new start: the run's cost limit does not allow it. `said` is the run's "cost_stop"."""

    def __init__(self, limit: float, spent, paused: bool):
        super().__init__("the run's cost limit does not allow another start")
        self.said = {"limit": limit, "spent": spent, "paused": paused}


class _TriesStop(Exception):
    """No new start of a run with no limit in money: it began as many times as a run may, the starts that met the account's limit included."""


class _BudgetStop(Exception):
    """The run's key proxy stopped the attempt at its budget, or the adapter's tool says it stopped itself at the amount it was given: no
    pause and no new start, since the same work would meet the same limit. `why` is what the attempt's failure says; `usd` the dollars the
    attempt spent when the stop is the limit in dollars, else None."""

    def __init__(self, why: str, usd=None):
        super().__init__(why)
        self.why, self.usd = why, usd


RAW_LIMIT = 8 * 1024 * 1024      # a result event is small; the mark of a larger file is not looked for past this


def _manifest(adapter: str) -> dict:
    """The adapter's adapter.json, {} when it has none or it cannot be read. "cost_stop_marker" (optional) is the text its result file,
    outputs/raw.json, holds when the tool stopped itself at --max-cost-usd: said by the tool, never guessed from what was spent."""
    try:
        with open(os.path.join(LAB.ROOT, "adapters", adapter, "adapter.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


COUNT_ONLY = {"usd": 1e9, "tokens": 10**15}      # what the key proxy of a run with no limit is given: it counts, and no run reaches either
TASK_TOKEN_STOP = 100_000_000      # the least of the second stop behind a limit in dollars (token_stop)
PRICE_FIELDS = re.compile(r"(?:long_)?(?:input|output|cache_read|cache_write|cache_write_1h)_usd_per_mtok|long_over_prompt_tokens")


def upstream_prices(model: str, entry=None, typed=None):
    """{name: price entry} of every name a run of `model` may send to its provider (the gate file's `upstream_models`), from the one price
    table; None when one of them has no price above 0 for the input and the output: a limit in dollars could not be kept then. entry: that of a model the gate file does not list; typed: the
    price its person wrote (other_models.price_entry), read only when the table has none for it."""
    status = _lab_call(LAB.load_status)
    entry = entry or status.model_entry(status.load_gate(LAB.ROOT), model) or {}      # no entry: no key proxy either
    table, found = price_table.load(), {}
    for name in entry.get("upstream_models") or ():
        price = price_table.price_of(table, [name, f"{entry.get('route')}/{name}"]) or (typed if typed and name == entry.get("id") else None) or {}
        if not (price.get("input_usd_per_mtok") and price.get("output_usd_per_mtok")):
            return None
        found[name] = {k: v for k, v in price.items() if PRICE_FIELDS.fullmatch(k)}
    return found or None


def unpriced(model: str, entry: dict, typed=None):
    """The first name a run of `model` may send that has no price (the model itself, or a small model the tool calls by itself); None when all have one."""
    return next((name for name in entry["upstream_models"] if upstream_prices(model, {**entry, "upstream_models": [name]}, typed) is None), None)


def typed_price(model: str, settings):
    """The price the person wrote for a model of theirs, as an entry of the price table; None when the table has one, which wins."""
    return None if price_table.price_of(price_table.load(), names_of(model)) else other_models.price_entry(settings)


def token_stop(usd: float, prices: dict) -> int:
    """The second stop behind a limit of `usd` dollars, for a price that is wrong: the tokens the amount buys at the cheapest price of `prices`,
    never under TASK_TOKEN_STOP. The dollars are reached before it, whatever the run reads."""
    cheapest = min(v for entry in prices.values() for k, v in entry.items() if k.endswith("_usd_per_mtok") and v > 0)
    return max(TASK_TOKEN_STOP, math.ceil(usd / cheapest * 1_000_000))


LEAST_NEW_START_USD = 0.05  # less than this, or than a tenth of a small limit, left starts nothing again


def _cost_left(dest: str, spec: dict, counts: dict, cost_of):
    """The before_attempt hook of a run whose cost limit is for all its starts together. spent is the sum over the attempts set aside;
    the new start is given what is left, rounded down to the cent (spec["max_cost"]). Nothing spent leaves the whole limit. No start
    when an attempt's spend is not known, or when less is left than the most one attempt spent, or than the floor (the smaller of
    LEAST_NEW_START_USD and a tenth of the limit): the work begins again from zero. It gives the same answer when asked twice for the same start."""
    limit = float(spec["max_cost"])
    seen = {"attempts": 0, "pauses": 0, "paused": False}      # "paused": the last attempt set aside ended on the account limit

    def before_attempt():
        if counts["pauses"] > seen["pauses"]:
            seen["paused"] = True
        elif counts["attempts"] > seen["attempts"]:
            seen["paused"] = False
        seen.update(attempts=counts["attempts"], pauses=counts["pauses"])
        names = os.listdir(dest) if os.path.isdir(dest) else []
        costs_of = [cost_of(os.path.join(dest, name)) for name in names if name.startswith(costs.ATTEMPT_PREFIXES)]
        if not costs_of:
            return  # the first start
        if None in costs_of or not math.isfinite(sum(costs_of)):
            raise _CostStop(limit, None, seen["paused"])
        spent = sum(costs_of)
        if round(spent, 6) <= 0:
            return
        if spent >= limit:
            raise _CostStop(limit, spent, seen["paused"])
        left = math.floor(round((limit - spent) * 100, 6)) / 100
        if left < max(round(max(costs_of), 6), min(LEAST_NEW_START_USD, limit / 10)):
            raise _CostStop(limit, spent, seen["paused"])
        spec["max_cost"] = f"{left:.2f}"

    return before_attempt


def _tries_left(dest: str, retries: int, first=None):
    """The before_attempt hook of a run with no limit in money. A start that met the account's limit begins the work again from zero, and no
    amount ends that, so it counts as a try beside the failed ones: the starts set aside are at most `retries`. It gives the same answer when
    asked twice for the same start. first: the hook asked after it, or None."""
    def before_attempt():
        names = [n for n in (os.listdir(dest) if os.path.isdir(dest) else []) if n.startswith(costs.ATTEMPT_PREFIXES)]
        if len(names) > retries:
            paused = sum(n.startswith("paused-") for n in names)
            raise _TriesStop(f"the run stopped: it was started {len(names)} times, the most a run may be, and the limit of the account ended {paused} of them")
        if first is not None:
            first()

    return before_attempt


def _tokens_left(dest: str, given: dict, first=None):
    """The before_attempt hook of a run with a limit in tokens for all its starts together (a model the person added): given["tokens"] becomes
    what is left. The rules are those of _cost_left: no start when a start's count is not whole, or when less is left than the most one start
    used, or than a tenth of the limit. first: the hook asked before it, or None."""
    limit = given["tokens"]

    def before_attempt():
        if first is not None:
            first()
        names = sorted(n for n in (os.listdir(dest) if os.path.isdir(dest) else []) if n.startswith(costs.ATTEMPT_PREFIXES))
        used = [costs.attempt_tokens(os.path.join(dest, name)) for name in names]
        if None in used:
            raise _CostStop(None, None, False)
        left = limit - sum(used)
        if sum(used) and left < max(max(used), limit / 10):
            raise _CostStop(None, sum(used), False)
        given["tokens"] = left

    return before_attempt


def run_skill(skill: str | None, prompt: str, files, dest: str, *, web: bool = False,
              model: str | None = None, adapter: str | None = None, pass_env=None,
              timeout: int | None = None, retries: int | None = None, prepare=None, finish=None,
              tmp_in_run: bool = False, platforms=None, max_cost=None, skill_dir: str | None = None,
              one_start: bool = False, no_tools: bool = False, cost_of=None, other=None, no_limit: bool = False) -> dict:
    """Run one skill once on one task text, in the eval container, on a fresh copy.

    skill    a folder name under skills/ of this checkout: it is staged where the adapter's tool finds skills,
             without its evals/ and scripts/tests/, with the shared references it cites, as in a lab run, and,
             when it cites the platforms' folder, the reference of every platform (platforms_cited())
    prompt   the task text, written to prompt.md
    files    [(absolute source path, path relative to the copy)]: what the run sees of the project. The caller
             decides the list; this function copies regular files and nothing else
    dest     the run folder (absolute). When the run ends, however it ends: <dest>/cwd is the copy as the run
             left it, <dest>/outputs the adapter's output (response.md, timing.json, raw.json, stderr.log),
             <dest>/prompt.md the task text; what an attempt that was made again left is in <dest>/failed-<n>/,
             <dest>/early-end-<n>/ or <dest>/paused-<n>/
    web      True runs on the open network and lets the model search and fetch pages (the adapter's --allow-web)
    model    the model the run goes to, an id or alias of evals/eval-gate.json (None: the first lab model); its adapter
             and the names of the variables that carry its credential come from its entry there. A model that is not
             listed runs only with both adapter and pass_env given. adapter and pass_env replace the entry's (a test's
             stand-in); timeout (seconds) and retries default to the gate file's
    prepare  prepare(copy_dir, root), called on every attempt after the base commit of the copy and before the
             check of a tool's settings: the caller changes the fresh copy (puts a dependency folder in, applies a
             change set)
    finish   finish(copy_dir, root), called on every attempt in which the adapter was started, after it returned
             and the changes were taken, before the last replacement of values and the return of the folders: the
             caller removes what must not be kept. An exception in either hook ends the run as LabError("copy")
    tmp_in_run  True points the run's temporary folder (TMPDIR) at a folder made in its fresh folder, which comes
             back as <dest>/outputs/tmp: what a skill writes under a folder from mktemp -d (the payload of its
             confirmation gate) is kept. TMPDIR is passed to the container by name, as the passed variables are; it
             is not a secret, so its value is never replaced in what the run left
    max_cost  the run's own spend limit in dollars (a number above 0), given to the adapter as --max-cost-usd, to the cent; None, the
             default, gives none. The runtime passes one for a run on a metered credential (autonomy.run_budget); the
             adapter of a model that enforces it stops the run once it has spent that much, one that cannot says so
    platforms  the platforms whose reference the caller names, a list of names ("a case's platforms"): each is
             staged beside the skill, with its data file when it has one, as the lab stages a case's platforms. The
             list is added to what platforms_cited() gives, never in its place; a name with no reference under
             shared/references/platforms/ is LabError("config"). None, the default, adds none
    skill_dir  an imported skill's folder (absolute, named as the skill, holding SKILL.md: the runtime's own copy of it): staged
             in place of skills/<skill>, without its evals/ and scripts/tests/ as the staging always leaves them out. None, the
             default, is the skill of this checkout
    one_start  True for a press that shows the person the most it can cost: the model is started at most once. A paused account is
             LabError("limit_before") at once, and a limit met by the run is LabError("limit_spent") in place of the wait and the new
             start the lab makes by itself; the pause stays set for every other run. False, the default, waits as the lab does
    cost_of  cost_of(folder) -> dollars or None (costs.attempt_cost with the model's price). Given with max_cost, the key proxy of each
             start stops it at its limit in dollars (upstream_prices; or its tool
             stops itself there; result "money_stop": the dollars the run spent, at least; "files_left", at this and
             at every other stop at a limit: how many files its last start had written in its copy), and the limit is for
             the run, all its starts together: before every start after the first, and before the wait of a pause, the new start is given
             what is left (_cost_left). No start is made when too little is left or a start's spend is not known: the result is failed,
             with the kind and the reason of the last attempt, the reason followed by "; " and NOT_ALLOWED or NOT_KNOWN, and with
             "cost_stop": {"limit", "spent" (None when not known), "paused"}. None, the default, gives every start max_cost
    other    the project's settings of a model the gate file does not list (its value under `other_models` of runtime.json, {} included):
             without them such a model is LabError("config"), as any unknown name. It runs with a limit in dollars at its price, or, when
             the settings say the price is unknown, with a limit in tokens alone; with neither, LabError("config"). A listed model takes none
    no_limit True only for a model whose `other` says 0 (other_models.no_limit) and with no max_cost: the tool is given no amount and the key
             proxy counts tokens and dollars without a stop (COUNT_ONLY), but for the person's own limit_tokens. The time limit stays, and a start
             that met the account's limit counts as a try (_tries_left)
    no_tools True makes one call with no skill, no project files and no tools: the model is given the prompt in an
             empty folder with no base commit. skill is None then, files is empty, and web, prepare, finish,
             tmp_in_run, platforms and skill_dir are not used (LabError("config") otherwise); "staged" is [] and
             "base_commit" None

    Returns {"status": "ok" | "failed", "failure": None | {"kind", "reason", "detail"}, "response", "changes":
    {"created", "modified", "deleted", "unchanged"} or None, "staged": [paths the runtime put in the copy],
    "run_dir", "cwd", "outputs", "timing": {...}, "counts": {"attempts", "timeouts", "refusals",
    "adapter_failures", "early_ends", "pauses", "redactions"}, "model", "adapter", "web",
    "image_digest", "image_platform", "base_commit": the commit id of the copy's base, or None, "tmp": with
    tmp_in_run, <dest>/outputs/tmp, else None}. failure kinds: "timeout", "refused", "auth", "adapter", "early_end"
    (each after the gate file's retries, "auth" at once, and "timeout" or "adapter" at once
    for a failed attempt that the run's key proxy stopped at its token budget: it pauses nothing, and the result then
    carries "budget_stop": True, so that a caller that makes another call after a failure does not), "settings" (the copy carries a tool's settings) and
    "stopped". Raises LabError when no run could be made (configuration, container, a file that may not enter).
    Call it inside `with session():`."""
    if isinstance(model, str) and model.startswith(LOCAL_MODEL_PREFIX):  # one guard, before anything is resolved or started
        raise LabError("config", LOCAL_MODEL_REFUSAL)
    if no_tools:
        given = [name for name, used in (("skill", skill is not None), ("files", bool(files)), ("web", bool(web)),
                                         ("prepare", prepare is not None), ("finish", finish is not None),
                                         ("tmp_in_run", bool(tmp_in_run)), ("platforms", platforms is not None),
                                         ("skill_dir", skill_dir is not None)) if used]
        if given:
            raise LabError("config", f"a call with no tools takes no {', '.join(given)}")
    elif skill is None:
        raise LabError("config", "no skill: only a call with no tools (no_tools) runs without one")
    named = _platform_names(platforms)
    if model is not None and adapter is not None and pass_env is not None:  # a stand-in: the gate file gives the control only
        ref = reference()
    else:
        ref = reference(model)
        if ref.get("outside") and other is None:
            resolve_model(model)      # refused as any name the gate file does not list: such a run needs the project's own settings
        model = ref["model"]
    model, adapter = model or ref["model"], adapter or ref["adapter"]
    pass_env = list(ref["pass_env"] if pass_env is None else pass_env)
    if max_cost is not None and (isinstance(max_cost, bool) or not isinstance(max_cost, (int, float)) or not max_cost > 0):
        raise LabError("config", "max_cost is a number of dollars above 0")
    if no_limit and (max_cost is not None or not other_models.no_limit(other)):      # never beside an amount, never without the person's own 0
        raise LabError("config", "no_limit is for a run with no amount, of a model whose limit in money its person took away")
    timeout = ref["timeout_seconds"] if timeout is None else timeout
    retries = ref["retries"] if retries is None else retries
    control = ref["control"]
    if no_tools:
        pass  # no skill folder is looked for
    elif skill_dir is None:
        skill_dir = os.path.join(LAB.ROOT, "skills", skill)
        if not os.path.isfile(os.path.join(skill_dir, "SKILL.md")):
            raise LabError("config", f"no skill {skill!r} under skills/ of {LAB.ROOT}")
    elif (not os.path.isabs(skill_dir) or os.path.basename(os.path.normpath(skill_dir)) != skill
            or os.path.islink(skill_dir) or not os.path.isfile(os.path.join(skill_dir, "SKILL.md"))):
        raise LabError("config", f"skill_dir must be the absolute folder of the skill {skill!r}, holding its SKILL.md")
    if not os.path.isabs(dest):
        raise LabError("config", "dest must be an absolute path")
    eval_cfg = _lab_call(LAB.adapter_eval, adapter)
    runner = os.path.join(LAB.ROOT, "adapters", adapter, "run-prompt.sh")
    if not os.path.isfile(runner):
        raise LabError("config", f"adapter {adapter!r} has no run-prompt.sh")
    _lab_call(LAB.resolve_pass_env, pass_env)
    unset = [name for name in pass_env if not os.environ.get(name)]
    if unset:
        raise LabError("config", f"{', '.join(unset)} is not set and was not found in the secret store. Export it, or "
                                 "start the command with the store's library available: uv run --with keyring==25.7.0 "
                                 "python3 runtime/cli.py ...")
    environment = _container()
    settings = _lab_call(LAB.harness_settings)
    values = LAB.redaction_values(pass_env)
    outside = outside_entry(model) if other is not None and ref.get("outside") else None
    prices, kept, given = None, None, {}
    if outside:
        prices = upstream_prices(model, outside, other_models.price_entry(other))
        bare = other.get("price") == other_models.UNKNOWN
        if bare:      # nobody knows the price: a limit in tokens alone, and no amount for the tool to stop at by its own guess
            if max_cost is not None:
                raise LabError("config", f"{model} has no known price: its run takes no limit in dollars")
            prices = None
        elif prices is None:
            raise LabError("config", f"{unpriced(model, outside, other_models.price_entry(other))} has no known price, so what a run of {model} spends could not be limited")
        elif not no_limit and (max_cost is None or cost_of is None):      # a missing amount is an error, never "no limit"
            raise LabError("config", f"a run of {model} needs a limit in dollars")
        kept = tempfile.NamedTemporaryFile("w", prefix="wb-model-", suffix=".json", encoding="utf-8")      # no secret in it; gone with the run
        json.dump({"models": {model: {k: v for k, v in outside.items() if k != "id"}}}, kept)
        kept.flush()
        given = {"other": {**({"tokens": other.get("limit_tokens") or (COUNT_ONLY["tokens"] if no_limit else outside["run_token_budget"])} if bare else {}), "gate": kept.name, "route_model": next(m for m in models() if reference(m)["route"] == outside["route"])}}
    probe = lambda: LAB.probe_call(runner, model, pass_env, **given)
    counts = {"attempts": 0, "timeouts": 0, "refusals": 0, "adapter_failures": 0, "early_ends": 0, "pauses": 0,
              "redactions": 0}
    cwd, out = os.path.join(dest, "cwd"), os.path.join(dest, "outputs")
    os.makedirs(dest, exist_ok=True)
    result = {"status": "failed", "failure": None, "response": "", "changes": None, "staged": [], "run_dir": dest,
              "cwd": cwd, "outputs": out, "timing": {}, "counts": counts, "model": model,
              "adapter": adapter, "web": bool(web), "image_digest": environment.get("image_digest"),
              "image_platform": environment.get("image_platform"), "base_commit": None,
              "tmp": os.path.join(out, "tmp") if tmp_in_run else None}

    def failed(kind, reason, detail=None):
        result["reported"] = reported_usage(dest)
        if kind == "auth" and result["reported"].get("unknown"):
            kind = "adapter"  # `auth` with no figure reads as "nothing was spent" (autonomy.never_reached_the_model): not proven here
        result["failure"] = {"kind": kind, "reason": reason, "detail": detail}
        result["response"] = LAB.read_text(os.path.join(out, "response.md"), RESPONSE_LIMIT)
        return result

    # What the runtime adds to an attempt; the attempts themselves (the wait on a pause, the place of the shared
    # lock, the fresh folder and its return, the settings check, the adapter call, the replacement of the passed
    # values, the classification and the retries) are the lab's one function, evals/run_attempts.py.
    def build(case_dir, root):
        _copy_in(files, case_dir)

    def after_base(case_dir, root):
        result["base_commit"] = _base_commit(root, case_dir)
        if prepare is not None:
            try:
                prepare(case_dir, root)
            except Exception as e:
                raise LabError("copy", f"the copy could not be prepared: {_said(e)}") from None

    def stage(case_dir):
        case = {"platforms": sorted(set(platforms_cited(skill_dir)) | set(named))}
        staged, _ = _lab_call(LAB.stage_run, case_dir, eval_cfg, skill_dir, [], case, None)
        result["staged"] = list(staged)      # also for a start that a limit stops: what it leaves is read without the skill's own files
        return staged

    tool_mark = _manifest(adapter).get("cost_stop_marker")
    last = {}       # how the last attempt ended, for a run that a cost limit keeps from starting again

    def after_run(case_dir, root, why, delta, staged):
        last.clear()
        last["why"], last["files"] = why, 0
        hook = None
        if finish is not None:
            try:
                finish(case_dir, root)
            except Exception as e:
                hook = f"what the run left could not be finished: {_said(e)}"
        run_tmp = os.path.join(root, "tmp")
        if tmp_in_run and os.path.isdir(run_tmp) and not os.path.islink(run_tmp):
            shutil.move(run_tmp, os.path.join(root, "out", "tmp"))  # replaced next, then returned with out/
        if hook:
            raise LabError("copy", hook)
        if why and spec.get("index") is not None:      # finish() has taken its own files away
            made = LAB.changes(case_dir, spec["index"], staged)
            last["files"] = len(made["created"]) + len(made["modified"])
        left = os.path.join(root, "out")
        by_tool = bool(why and cost_of is not None and spec["max_cost"] and tool_mark and tool_mark in LAB.read_text(os.path.join(left, "raw.json"), RAW_LIMIT))
        if why and not LAB.STOPPING.is_set() and (by_tool or LAB.budget_stop(left)):
            # The amount was reached, so the attempt spent at least that, also when one answer could not be counted.
            usd = max(costs.counted_usd(left) or 0.0, float(spec["max_cost"])) if by_tool or LAB.money_stop(left) else None
            raise _BudgetStop(why, usd)  # before the attempts read it as an exhausted account, or try the same work again

    spec = {"dest": dest, "names": [] if no_tools else [skill], "label": f"task run {os.path.basename(dest)}", "runner": runner,
            "model": model, "account": {"key": adapter, "markers": eval_cfg["account_limit"], "probe": probe},
            "refusal_markers": eval_cfg["refusal_markers"], "pass_env": pass_env, "values": values,
            "settings": settings, "control": control, "web": bool(web), "timeout": timeout,
            "max_cost": None if max_cost is None else f"{max_cost:.2f}", "retries": retries, "prompt": prompt, "response_limit": RESPONSE_LIMIT,
            "counts": counts, "env_extra": (lambda root: _run_tmp(root, runner)) if tmp_in_run else None, **given}
    hooks = types.SimpleNamespace(build=build, after_base=after_base, stage=stage, after_run=after_run)
    if no_tools:
        spec["no_tools"], hooks = True, types.SimpleNamespace(after_run=after_run)  # nothing to build, prepare, stage or finish
    if cost_of is not None and max_cost is not None and not no_tools:
        found = prices if outside else upstream_prices(model)
        if found:      # the hard stop inside each start; without a price the run keeps the gate file's token budget
            spec["money"] = {"prices": found, "tokens": token_stop(max_cost, found)}
        hooks.before_attempt = _cost_left(dest, spec, counts, cost_of)  # asked before the wait of a pause too (evals/run_attempts.py)
        if outside and (other.get("limit_tokens") or typed_price(model, other)):      # a typed price can be wrong: a lower stop beside it
            spec["money"]["tokens"] = other.get("limit_tokens") or other_models.TYPED_TOKENS
            hooks.before_attempt = _tokens_left(dest, spec["money"], hooks.before_attempt)

        def judge(info):     # it answers nothing: the lab's own classification goes on. Not asked for an attempt that met the account limit
            response = LAB.read_text(os.path.join(info["out"], "response.md"), RESPONSE_LIMIT)
            last["kind"], last["detail"] = failure_kind(info["why"], info["out"], eval_cfg["refusal_markers"], response, info["changed"])

        hooks.judge = judge
    elif outside or no_limit:
        prices = prices if outside else upstream_prices(model)
        if prices is None and not outside:
            raise LabError("config", f"{model} has no known price, so what a run of it spends could not be counted")
        if prices:      # no limit in money, by the person's own 0: the dollars are counted and stop nothing
            spec["money"] = {"prices": prices, "usd": COUNT_ONLY["usd"], "tokens": other.get("limit_tokens") or COUNT_ONLY["tokens"]}
        if other.get("limit_tokens") or not no_limit:
            hooks.before_attempt = _tokens_left(dest, spec["money"] if prices else spec["other"])
        if no_limit:
            hooks.before_attempt = _tries_left(dest, retries, getattr(hooks, "before_attempt", None))
    attempts = _lab_call(LAB.load_attempts)
    try:
        try:
            made = attempts.run(_OneStart(counts) if one_start else LAB, spec, hooks)
        except Exception as e:
            # An exception that leaves the attempts carries how many began (runtime/ops.py records it on the run row): 0
            # proves the adapter never ran, so a run that never reached the model is told from a crash mid-run (A-57).
            e.attempts = counts["attempts"]
            raise
    except LabError:
        raise
    except _BudgetStop as stop:
        if LAB.STOPPING.is_set():  # a stop that arrived while the folders returned is still a stop
            return failed("stopped", stop.why)
        result["budget_stop"], result["files_left"] = True, last["files"]
        if stop.usd is not None:      # what the starts before it spent is known, else this one would not have begun
            before = [cost_of(os.path.join(dest, name)) for name in os.listdir(dest) if name.startswith(costs.ATTEMPT_PREFIXES)]
            result["money_stop"] = stop.usd + sum(x or 0 for x in before)
        kind = "timeout" if stop.why.startswith("timeout") else "adapter"
        counts[LAB.RETRY_KINDS[kind]] += 1
        return failed(kind, stop.why)
    except _TriesStop as stop:
        return failed("adapter", str(stop))
    except _CostStop as stop:
        if stop.said["limit"] is not None:
            result["cost_stop"] = stop.said
        kind, detail = last.get("kind") or "adapter", last.get("detail")
        said = NOT_KNOWN if stop.said["spent"] is None else NOT_ALLOWED
        reason = _reason(kind, last.get("why"), detail, counts)
        return failed(kind, f"{reason}; {said}" if reason else said, detail)
    except (RuntimeError, OSError, subprocess.SubprocessError) as e:
        if LAB.STOPPING.is_set():
            return failed("stopped", "stopped before the run ended")
        error = LabError("container", f"the run could not be prepared or started: {_said(e)}")
        error.attempts = e.attempts
        raise error from None
    finally:
        if kept:
            kept.close()
    result["staged"] = made["staged"]
    failure, why = made["failure"], made["why"]
    if failure is None:
        result.update(status="ok", failure=None, response=made["response"], changes=made["delta"], timing=made["timing"])
        return result
    kind, detail = failure["kind"], failure["detail"]
    if kind == "settings":
        return failed("settings", f"the copy holds {detail}: a tool's settings never enter a run")
    if kind == "stopped":
        return failed("stopped", why or "stopped before the run was read")
    if kind == "auth":  # never retried: every later run with that key would meet the same refusal
        return failed("auth", f"the provider refused the key ({detail}) passed in "
                              f"{LAB.credential_label(adapter, pass_env)}", detail)
    return failed(kind, _reason(kind, why, detail, counts), detail)


def _reason(kind: str, why, detail, counts: dict):
    """What a failed run says of its kind: the adapter's failure, or the sentence of an early end or a refusal."""
    return {"early_end": f"the model ended its turn early on all {counts['attempts']} attempt(s): {detail}",
            "refused": "refused: the provider declined the request"}.get(kind, why)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["reference"]:
        ref = reference()
        print(json.dumps({key: ref[key] for key in ("model", "adapter", "pass_env", "timeout_seconds", "retries")}, indent=1))
        return 0
    if argv == ["models"]:
        print(json.dumps({m: reference(m)["adapter"] for m in models()}, indent=1))
        return 0
    print(__doc__.strip(), file=sys.stdout if argv in (["--help"], ["-h"]) else sys.stderr)
    return 0 if argv in (["--help"], ["-h"]) else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except LabError as e:
        print(f"error: {e.reason}", file=sys.stderr)
        sys.exit(3 if e.kind == "config" else 1)
