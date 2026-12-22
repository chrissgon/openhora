"""The two contained calls of the path B pilot that the runtime has no function for: the pick call of arm B and one turn of
arm P (PILOT-SPEC sections 6.2 and 6.3). Python 3.9, standard library only. It imports the runtime's lab facade and the
lab's runner by their anchors and nothing else.

  pick_call(prompt, dest, model)   one call of the model with no tools: the reply that names the targets
  run_turn(skills, prompt, files, dest, *, model, max_cost, timeout)   runtime/lab.py run_skill with several skills staged
  stage_all(case_dir, eval_cfg, skills)   the skills of one turn, staged together

The token is never read here: the credential's variable names come from the gate file, are filled by the kit's own
resolver (the pass-env path) and reach the call only through the kit's contained environment. What a call leaves is
redacted by the kit exactly where the lab's own functions redact it.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "runtime"))
import lab  # noqa: E402

MODEL = "claude-haiku-5-5"
PICK_TIMEOUT_S = 600
PICK_CAP_USD = "1.00"            # the pick call is a contained run: the 1.00 USD cap of PILOT-SPEC 9 (the text of a CLI flag)
_EV = []


def _ev():
    """evals/eval_run.py loaded once by path as pilot_b_eval_run: the lab's runner, which shares the kit's module with the lab."""
    if not _EV:
        path = os.path.join(ROOT, "evals", "eval_run.py")
        spec = importlib.util.spec_from_file_location("pilot_b_eval_run", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["pilot_b_eval_run"] = module
        spec.loader.exec_module(module)
        _EV.append(module)
    return _EV[0]


class _Lazy:
    """EV.<name> loads the runner on first use, so that a command that never calls a model does not load it."""

    def __getattr__(self, name):
        return getattr(_ev(), name)


EV = _Lazy()


def pick_call(prompt: str, dest: str, model: str = MODEL, max_cost: str = PICK_CAP_USD) -> dict:
    """One call of the model, with no tools, no retry and a dollar cap (max_cost, the text of a CLI flag, default PICK_CAP_USD) (evals/eval_run.py grading_call, one pass, with `model` in the
    grader's place). On the account limit it starts the pause every runner of the machine reads (as grading_call does), so that the
    driver's re-run waits instead of meeting the same limit. Returns {"ok", "response", "failure_kind": None | "adapter" | "paused", "run_dir": dest}; the reply
    is <dest>/outputs/response.md, and the run's other files are in <dest>/outputs too."""
    ref = lab.reference(model)
    adapter = ref["adapter"]
    runner = os.path.join(ROOT, "adapters", adapter, "run-prompt.sh")
    pass_env = list(ref["pass_env"])
    probe = lambda: EV.probe_call(runner, ref["model"], pass_env)  # noqa: E731
    markers = EV.adapter_eval(adapter)["account_limit"]
    lab._lab_call(lab.LAB.resolve_pass_env, pass_env)             # the pass-env path: names only, the value stays the kit's
    account = {"key": adapter, "markers": markers, "probe": probe, "control": ref["control"], "model": ref["model"]}
    measure = EV.load_measure()
    redact = list(measure.redaction_values(pass_env))
    text, _ = measure.replace_values(prompt, redact)
    os.makedirs(dest, exist_ok=True)
    EV.wait_while_paused(account["key"], account["probe"])
    with EV.Slots(account["control"], account["model"], account=account["key"]):
        root = EV.new_run_root(dest, out_name="outputs")
        ok = False
        try:
            path = os.path.join(root, "prompt.md")
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            ok = EV.run_prompt(runner, path, os.path.join(root, "case"), ref["model"], os.path.join(root, "out"),
                               env=EV.contained_env(root, pass_env), timeout=PICK_TIMEOUT_S, start_dir=root,
                               no_tools=True, max_cost=max_cost,
                               box={"root": root, "runner": runner, "pass": pass_env, "network": "proxy"})
        finally:
            EV.redact_folder(os.path.join(root, "out"), redact + list(measure.redaction_values(pass_env)))
            EV.return_run(root)
    out = os.path.join(dest, "outputs")
    kind = None
    if EV.account_limit(out, markers):
        kind = "paused"
        EV.start_pause(account["key"], "a pick call")
    elif not ok:
        kind = "adapter"
    return {"ok": bool(ok) and kind is None, "response": EV.read_text(os.path.join(out, "response.md"), lab.RESPONSE_LIMIT),
            "failure_kind": kind, "run_dir": dest}


def stage_all(case_dir: str, eval_cfg: dict, skills: list) -> list:
    """Stage the skills of one turn together, with every shared reference any of them cites and every platform reference
    any of them names, into the folder where the adapter's tool finds skills. Returns the staged paths, relative to the
    case folder (what evals/execution.py stage_run returns)."""
    skill_dirs = [os.path.join(ROOT, "skills", s) for s in skills]
    platforms = sorted(set().union(*[set(lab.platforms_cited(d)) for d in skill_dirs]))
    stage = EV.load_stage()
    skills_dir = os.path.join(case_dir, *eval_cfg["skills_dir"].split("/"))
    manifest = stage.stage(skill_dirs, skills_dir, root=lab.LAB.ROOT, references="cited", cite_from=skill_dirs,
                           platforms=platforms)
    staged = [os.path.relpath(os.path.join(skills_dir, name), case_dir) for name in manifest["skills"]]
    if manifest["shared_dir"]:
        staged.append(os.path.relpath(manifest["shared_dir"], case_dir))
    EV.exclude_from_git(case_dir, staged)
    return staged


def run_turn(skills: list, prompt: str, files: list, dest: str, *, model: str = MODEL, max_cost: float,
             timeout: int, retries=None) -> dict:
    """runtime/lab.py run_skill, with every skill of the list staged together instead of one (the `stage` hook and the
    names of the run are the only differences), on the open network never (web off), with no platform named in
    addition to those the skills cite. Returns run_skill's dict. Call it inside `with lab.session():`."""
    if isinstance(model, str) and model.startswith(lab.LOCAL_MODEL_PREFIX):
        raise lab.LabError("config", lab.LOCAL_MODEL_REFUSAL)
    ref = lab.reference(model)
    model, adapter = ref["model"], ref["adapter"]
    pass_env = list(ref["pass_env"])
    if isinstance(max_cost, bool) or not isinstance(max_cost, (int, float)) or not max_cost > 0:
        raise lab.LabError("config", "max_cost is a number of dollars above 0")
    retries = ref["retries"] if retries is None else retries
    control = ref["control"]
    skills = list(skills)
    if not skills:
        raise lab.LabError("config", "no skill is named")
    for name in skills:
        if not os.path.isfile(os.path.join(ROOT, "skills", name, "SKILL.md")):
            raise lab.LabError("config", f"no skill {name!r} under skills/ of {ROOT}")
    if not os.path.isabs(dest):
        raise lab.LabError("config", "dest must be an absolute path")
    LAB = lab.LAB
    eval_cfg = lab._lab_call(LAB.adapter_eval, adapter)
    runner = os.path.join(LAB.ROOT, "adapters", adapter, "run-prompt.sh")
    if not os.path.isfile(runner):
        raise lab.LabError("config", f"adapter {adapter!r} has no run-prompt.sh")
    lab._lab_call(LAB.resolve_pass_env, pass_env)
    unset = [name for name in pass_env if not os.environ.get(name)]
    if unset:
        raise lab.LabError("config", f"{', '.join(unset)} is not set and was not found in the secret store. Export it, or "
                                     "start the command with the store's library available: uv run --with keyring==25.7.0 "
                                     "python3 evals/pilots/path-b/drive.py ...")
    environment = lab._container()
    settings = lab._lab_call(LAB.harness_settings)
    values = LAB.redaction_values(pass_env)
    probe = lambda: LAB.probe_call(runner, model, pass_env)  # noqa: E731
    counts = {"attempts": 0, "timeouts": 0, "refusals": 0, "adapter_failures": 0, "early_ends": 0, "pauses": 0,
              "redactions": 0}
    cwd, out = os.path.join(dest, "cwd"), os.path.join(dest, "outputs")
    os.makedirs(dest, exist_ok=True)
    result = {"status": "failed", "failure": None, "response": "", "changes": None, "staged": [], "run_dir": dest,
              "cwd": cwd, "outputs": out, "timing": {}, "counts": counts, "model": model,
              "adapter": adapter, "web": False, "image_digest": environment.get("image_digest"),
              "image_platform": environment.get("image_platform"), "base_commit": None, "tmp": None}

    def failed(kind, reason, detail=None):
        result["failure"] = {"kind": kind, "reason": reason, "detail": detail}
        result["response"] = LAB.read_text(os.path.join(out, "response.md"), lab.RESPONSE_LIMIT)
        result["reported"] = lab.reported_usage(dest)
        return result

    def build(case_dir, root):
        lab._copy_in(files, case_dir)

    def after_base(case_dir, root):
        result["base_commit"] = lab._base_commit(root, case_dir)

    def stage(case_dir):
        return stage_all(case_dir, eval_cfg, skills)

    def after_run(case_dir, root, why, delta, staged):
        return None

    spec = {"dest": dest, "names": list(skills), "label": f"pilot turn {os.path.basename(dest)}", "runner": runner,
            "model": model, "account": {"key": adapter, "markers": eval_cfg["account_limit"], "probe": probe},
            "refusal_markers": eval_cfg["refusal_markers"], "pass_env": pass_env, "values": values,
            "settings": settings, "control": ref["control"], "web": False, "timeout": timeout,
            "max_cost": "%.2f" % max_cost, "retries": retries, "prompt": prompt, "response_limit": lab.RESPONSE_LIMIT,
            "counts": counts, "env_extra": None}
    hooks = types.SimpleNamespace(build=build, after_base=after_base, stage=stage, after_run=after_run)
    attempts = lab._lab_call(LAB.load_attempts)
    try:
        try:
            made = attempts.run(LAB, spec, hooks)
        except Exception as e:
            e.attempts = counts["attempts"]
            raise
    except lab.LabError:
        raise
    except (RuntimeError, OSError, subprocess.SubprocessError) as e:
        if LAB.STOPPING.is_set():
            return failed("stopped", "stopped before the run ended")
        error = lab.LabError("container", f"the run could not be prepared or started: {type(e).__name__}: {e}")
        error.attempts = e.attempts
        raise error from None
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
    if kind == "auth":
        return failed("auth", f"the provider refused the key ({detail}) passed in "
                              f"{LAB.credential_label(adapter, pass_env)}", detail)
    reason = {"early_end": f"the model ended its turn early on all {counts['attempts']} attempt(s): {detail}",
              "refused": "refused: the provider declined the request"}.get(kind, why)
    return failed(kind, reason, detail)
