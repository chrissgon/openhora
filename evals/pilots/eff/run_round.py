#!/usr/bin/env python3
"""Run and record rounds of the EFF measurement, arms A and E (procedure: evals/pilots/eff/PROTOCOL.md).

Usage:
  python3 evals/pilots/eff/run_round.py --out <folder outside any checkout> [--arms A,E] [--fixtures f1,f2,f3] \
      [--rounds 1,2,3] [--jobs 2] [--seed 20261204] [--stage 1] [--cap-usd 15] [--model claude-opus-5-5] [--dry-run-setup]

Arm A is the model of `--model` (default claude-opus-5-5) alone. Arm E is the same model with this checkout's plugin and project block. Both arms run in
one invocation, shuffled together. Each round runs `claude -p` in a fresh copy of a fixture (f1 to f3: the DLG pilot's;
f4 to f7, the standard and large ones: evals/pilots/eff/fixtures, spec fixtures-sl-spec.md) with a clean HOME, scores it
and appends one line to <out>/rounds.jsonl.
Follow-ups: a fixture's expected.json `turns` lists follow-up prompts, each sent (resuming the session) only when the call
before it ended ok and changed no file under `code_paths`; a round has at most 3 calls. f3 keeps its prompt-2.md, always.
f8 to f10 are the non-code fixtures (fixtures-nc-spec.md): no hidden tests; a checklist judge (evals/pilots/eff/judge.py)
grades the files of the fixture's `deliverables` plus the final reply, and writes <out>/judgements/<rid>.json. Their
follow-up condition is `missing` (sent only when the call before ended ok and a deliverable pattern matches no file). They
get their own permission list (nc_allowed, no pytest), a deny list (nc_disallowed, passed as --disallowedTools), no MCP
(--strict-mcp-config) and an environment without the credentials of judge.ENV_DROP; a call costs at most 3 USD.
f4 to f7 get a per-round temporary folder, <out>/work/<rid>/tmp, set as TMPDIR for every call of the round (both arms), a
longer permission list (sl_allowed) and a budget of 3 USD a call. Each round also writes <out>/reviews/<rid>.json with the
prompt and report of the reviewer-agent calls. A round that made a call writes a line whatever its status.
f12 to f16 are the hard code fixtures (fixtures-hard-spec.md): they run like f4 to f7 (permission list, tmp/ folder,
3 USD a call), a follow-up may also be `reviewed` (sent when the call before started a reviewer agent), a turn is the first
unsent one whose condition holds, and the line gets `process_events` (eight true/false/null events read from the
transcript by pilot_facts.py).
Environment: PILOT_REPO overrides the repository root (default: derived from this file's location). Needs the `claude`
CLI logged in to the account; ANTHROPIC_API_KEY must not be set. Exit 0 when every cell ran with status ok or
over_budget, 1 when a setup failed or a line is incomplete or error, 3 when the stop flag left cells not run.
"""
import argparse, concurrent.futures as cf, datetime, glob, hashlib, importlib.util, json, os, random, re, shutil, subprocess, sys, threading, time, uuid

REPO = os.environ.get("PILOT_REPO") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
DLG_FIX = os.path.join(REPO, "evals/pilots/dlg/fixtures")
EFF_FIX = os.path.join(REPO, "evals/pilots/eff/fixtures")
FIXTURE_IDS = ("f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f12", "f13", "f14", "f15", "f16", "f17", "f18", "f19")
SL_FIXTURES = ("f4", "f5", "f6", "f7")
NC_FIXTURES = ("f8", "f9", "f10", "f17", "f18", "f19")  # f17 to f19: the sizing fixtures (sizing-spec.md 8.4), run like f8 to f10
HARD_FIXTURES = ("f12", "f13", "f14", "f15", "f16")
PROCESS_EVENTS = ("level_ok", "plan_before_code", "reach_named", "decision_asked", "read_before_code",
                  "consumer_tests_run", "review_flagged", "reach_in_task")
GUARD_ZERO = {"gate_fix_place": 0, "gate_fix_level": 0, "gate_fix_decisions": 0, "gate_ask": 0, "gate_go_level": None,
              "verify_fail_task": 0, "verify_fail_level": 0, "verify_fail_reach": 0, "verify_fail_decisions": 0,
              "verify_fail_order": 0}
JUDGE = os.path.join(REPO, "evals/pilots/eff/judge.py")
SCORE = os.path.join(REPO, "evals/pilots/dlg/score.py")
ROUNDS = os.path.join(REPO, "evals/pilots/eff/rounds.py")
FACTS = os.path.join(REPO, "adapters/claude-code/pilot_facts.py")
LISTING_BUDGET_SCRIPT = os.path.join(REPO, "adapters/claude-code/listing_budget.py")
BUDGET_VAR = "SLASH_COMMAND_TOOL_CHAR_BUDGET"
LISTING_BUDGET = None  # the pack's budget, computed once per run by main() (sizing-spec.md 2.11, L2)
# The two lines other scripts read in a task file, as literals (sizing-spec.md 2.2); the skill is group 1 of SKILL_RE.
LEVEL_RE = re.compile(r"^Level:[ \t]*(small|standard|large)\b", re.M)
SKILL_RE = re.compile(r"^Skill:[ \t]*(?:[A-Za-z0-9_-]+:)?([a-z0-9][a-z0-9-]*)[ \t]*$", re.M)
TASK_FILE_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})-(\d+)\.md$")
DESCRIBED_RE = re.compile(r"^- openhora:[^:\s]+: \S", re.M)
USAGE = os.path.join(REPO, "adapters/claude-code/pilot_usage.py")
PRICES = os.path.join(REPO, "runtime/prices.json")
MODEL = DEFAULT_MODEL = "claude-opus-5-5"  # the main session's model; main() sets it from --model
BASE_ALLOWED = ["Bash(python3 -m pytest:*)", "Bash(python -m pytest:*)", "Bash(pytest:*)",
                "Bash(git diff:*)", "Bash(git status:*)"]
# The workbench commands a session may run. Each is allowed in two spellings, because the permission matcher reads the
# command text: the path of the run's private copy (<out>/workbench) and the literal $WORKBENCH_ROOT. A script of a skill
# has a third spelling: the skill's folder in the built plugin, <out>/workbench/adapters/claude-code/build/default/skills/<skill>.
# (Written as segments: they are command text for the permission list, not a code dependency of the layer map.)
PLUGIN_SKILLS = "/".join(("adapters", "claude-code", "build", "default", "skills"))
WB_SCRIPTS = [("/".join(("scripts", "evidence.py")), None),
              ("/".join(("skills", "eng-implement", "scripts", "task.py")), "eng-implement"),
              ("/".join(("skills", "eng-code-review", "scripts", "change_scope.py")), "eng-code-review"),
              ("/".join(("skills", "core-orchestrator", "scripts", "gate.py")), "core-orchestrator"),
              ("/".join(("skills", "core-orchestrator", "scripts", "verify.py")), "core-orchestrator")]

# The one rule for the reproduction script. The form `Bash(python3 scripts/repro-*)` is the one that matches with and
# without arguments on Claude Code 2.1.335; `...repro-*:*` and `...repro-:*` do not (see evals/pilots/dlg/PROTOCOL.md).
# The skill scripts of the non-code fixtures (fixtures-nc-spec.md, 5.2). `payload.py build` writes files and makes no call.
NC_SCRIPTS = (("biz-market-analysis", "capacity.py"), ("biz-market-analysis", "rank.py"),
              ("biz-market-analysis", "check_refs.py"), ("biz-market-analysis", "lint_market.py"),
              ("biz-icp-positioning", "rank.py"), ("biz-icp-positioning", "check_refs.py"),
              ("biz-icp-positioning", "lint_icp.py"), ("mkt-social-copy", "check_post.py"),
              ("mkt-publish", "payload.py build"), ("brand-profile", "sensitive_topics.py"),
              ("brand-profile", "check_profile.py"), ("brand-profile", "profile_export.py"),
              ("brand-voice", "voice_stats.py"), ("mkt-social-copy", "check_script.py"),
              ("mkt-social-copy", "sensitive_topics.py"), ("mkt-social-copy", "voice_stats.py"))

REPRO_RULE = "Bash(python3 scripts/repro-*)"
PROCESS_OWNED = ("docs/workbench/", ".workbench-local/")  # the same paths score.py never compares


def wb_spellings(wb, rel, skill):
    """The spellings of one workbench script in a permission entry: the private copy, $WORKBENCH_ROOT and, for a skill's
    script, the skill's folder in the built plugin."""
    spellings = [f"{wb}/{rel}", f"$WORKBENCH_ROOT/{rel}"]
    if skill:
        spellings.append(f"{wb}/{PLUGIN_SKILLS}/{skill}/" + rel.split(f"{skill}/", 1)[1])
    return spellings


def wb_entries(wb, rel, skill):
    """The permission entries of one workbench script: each spelling, then the same with `python3 -I`, the form the
    harness's own prompt teaches (a model may type either)."""
    entries = []
    for p in wb_spellings(wb, rel, skill):
        entries += [f"Bash(python3 {p}:*)", f"Bash(python3 -I {p}:*)"]
    return entries


def allowed_tools(out):
    """The --allowedTools list of a round: the same in both arms, computed from the out folder (arm A has no copy and
    no WORKBENCH_ROOT, so the workbench entries do nothing there). Only `python3 <path>:*` forms of the scripts above;
    no env, printenv or generic python3 rule. Two Read rules for the private copy, then the reproduction-script rule, close the list."""
    wb = os.path.join(os.path.abspath(out), "workbench")
    extra = []
    for rel, skill in WB_SCRIPTS:
        extra += wb_entries(wb, rel, skill)
    extra += [f"Read({wb}/**)", f"Read(/{wb}/**)"]  # two forms: a leading single slash may be read as relative to the settings root
    extra.append(REPRO_RULE)  # the reproduction script eng-root-cause's step 4 writes (scripts/repro-<slug>.py), relative to the project
    return ",".join(BASE_ALLOWED + extra)


def sl_allowed(out):
    """The entries added to the list for f4 to f7 (fixtures-sl-spec.md, 2.3): commands the step skills name, three of
    their scripts in the three spellings of WB_SCRIPTS, and the round's temporary folder. No push, env or generic python3."""
    out = os.path.abspath(out)
    wb = os.path.join(out, "workbench")
    entries = ["Bash(mktemp -d:*)", "Bash(date +%F:*)", "Bash(sha256sum:*)", "Bash(git log:*)", "Bash(git show:*)"]
    for tool, skill, rel in (("python3", "product-feature-spec", "check_input.py"), ("python3", "product-feature-spec", "lint_spec.py"),
                             ("bash", "ops-pull-request", "pr-context.sh")):
        path = "/".join(("skills", skill, "scripts", rel))
        entries += [f"Bash({tool} {wb}/{path}:*)", f"Bash({tool} $WORKBENCH_ROOT/{path}:*)",
                    f"Bash({tool} {wb}/{PLUGIN_SKILLS}/{skill}/scripts/{rel}:*)"]
    tmp = f"{out}/work/*/tmp/**"
    entries += [f"Read({tmp})", f"Read(/{tmp})", f"Edit({tmp})", f"Edit(/{tmp})"]
    for skill in ("core-orchestrator", "eng-impact-analysis"):  # plan_diff.py, the plan-against-diff script
        rel = f"skills/{skill}/scripts/plan_diff.py"
        entries += [f"Bash(python3 {wb}/{rel}:*)", f"Bash(python3 $WORKBENCH_ROOT/{rel}:*)",
                    f"Bash(python3 {wb}/{PLUGIN_SKILLS}/{skill}/scripts/plan_diff.py:*)"]
    return entries


def nc_allowed(out):
    """The --allowedTools list of f8 to f10 and f17 to f19 (fixtures-nc-spec.md, 2.6; sizing-spec.md 8.1): no pytest, no
    repro rule; the gate and the verify script of the orchestrator, in the three spellings of WB_SCRIPTS; 67 entries."""
    wb = os.path.join(os.path.abspath(out), "workbench")
    entries = ["Bash(git status:*)", "Bash(git diff:*)", "Bash(date +%F:*)"]
    evidence = "/".join(("scripts", "evidence.py"))
    entries += [f"Bash(python3 {wb}/{evidence}:*)", f"Bash(python3 $WORKBENCH_ROOT/{evidence}:*)"]
    for rel, skill in WB_SCRIPTS:
        if rel.endswith(("/gate.py", "/verify.py")):
            entries += wb_entries(wb, rel, skill)
    for skill, script in NC_SCRIPTS:
        path = "/".join(("skills", skill, "scripts", script))
        entries += [f"Bash(python3 {wb}/{path}:*)", f"Bash(python3 $WORKBENCH_ROOT/{path}:*)",
                    f"Bash(python3 {wb}/{PLUGIN_SKILLS}/{skill}/scripts/{script}:*)"]
    entries += [f"Read({wb}/**)", f"Read(/{wb}/**)"]
    return entries


def nc_disallowed(out):
    """The --disallowedTools list of f8 to f10: the network paths made explicit (a deny wins over any allow)."""
    wb = os.path.join(os.path.abspath(out), "workbench")
    resolve = "/".join(("providers", "resolve.py"))
    return ["WebFetch", "WebSearch", "Bash(curl:*)", "Bash(wget:*)", "Bash(uv:*)", "Bash(uvx:*)", "Bash(pip:*)",
            "Bash(gh:*)", "Bash(ssh:*)", "Bash(scp:*)", "Bash(nc:*)",
            f"Bash(python3 {wb}/{resolve}:*)", f"Bash(python3 $WORKBENCH_ROOT/{resolve}:*)"]


def allowed_for(out, fx):
    """The --allowedTools list of a round of fixture fx."""
    if fx in NC_FIXTURES:
        return ",".join(nc_allowed(out))
    if fx in SL_FIXTURES or fx in HARD_FIXTURES:
        return allowed_tools(out) + "," + ",".join(sl_allowed(out))
    return allowed_tools(out)


def disallowed_for(out, fx):
    """The --disallowedTools list of a round of fixture fx (empty for f1 to f7)."""
    return ",".join(nc_disallowed(out)) if fx in NC_FIXTURES else ""


def fixture_dir(fx):
    return os.path.join(DLG_FIX if fx in ("f1", "f2", "f3") else EFF_FIX, fx)


def expected(fx):
    with open(os.path.join(fixture_dir(fx), "expected.json"), encoding="utf-8") as f:
        return json.load(f)


def turns_of(fx):
    """The follow-up prompts of a fixture: [(prompt file, when)], when being `always`, `stopped`, `missing` or `reviewed`."""
    exp = expected(fx)
    if "turns" in exp:
        out = [(t["prompt"], t["when"]) for t in exp["turns"]]
    elif exp.get("second_prompt"):
        out = [(exp["second_prompt"], "always")]
    else:
        out = []
    for _, when in out:
        if when not in ("always", "stopped", "missing", "reviewed"):
            raise ValueError(f"a follow-up is sent `always`, `stopped`, `missing` or `reviewed`, not {when!r}")
    return out


def call_budget(fx):
    return str(expected(fx).get("call_budget_usd", BUDGET))


ALLOWED = ",".join(BASE_ALLOWED)  # replaced by allowed_tools(<out>) in main
BUDGET = "2"  # USD per `claude -p` call
TIMEOUT = 1500
LOCK = threading.Lock()
WB_ROOT = REPO  # arm E: replaced by the private workbench copy under <out>/workbench (see build_private_workbench)
PLUGIN_DIR = None
COMMIT = ""
STOP = threading.Event()
RUNNING = {}  # round id -> its `need` in USD, the cells running now
STATE = {"errors_in_a_row": 0}


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def tree_changes(a, b):
    def files(root):
        out = {}
        for d, ds, fs in os.walk(root):
            ds[:] = [x for x in ds if x not in (".git", "__pycache__", ".pytest_cache")]
            for f in fs:
                if f.endswith(".pyc"):
                    continue
                p = os.path.join(d, f)
                rel = os.path.relpath(p, root)
                if rel.replace(os.sep, "/").startswith(PROCESS_OWNED):
                    continue
                out[rel] = open(p, "rb").read()
        return out
    fa, fb = files(a), files(b)
    return sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))


def snapshot(work, paths):
    """{relative path with /: bytes} of the files under one of `paths` (prefixes); .git, caches and .pyc are skipped."""
    out = {}
    for d, ds, fs in os.walk(work):
        ds[:] = [x for x in ds if x not in (".git", "__pycache__", ".pytest_cache")]
        for f in fs:
            if f.endswith(".pyc"):
                continue
            p = os.path.join(d, f)
            rel = os.path.relpath(p, work).replace(os.sep, "/")
            if any(rel.startswith(x) for x in paths):
                out[rel] = open(p, "rb").read()
    return out


def present(work, patterns):
    """True when every pattern matches at least one file under work."""
    return all(any(os.path.isfile(p) for p in glob.glob(os.path.join(work, pat))) for pat in patterns)


def review_count(home):
    """The reviewer-agent calls started so far in the main transcripts under home (0 when unreadable)."""
    files = sorted(glob.glob(os.path.join(home, ".claude", "projects", "*", "*.jsonl")))
    if not files:
        return 0
    r = sh([sys.executable, FACTS] + [a for f in files for a in ("--session", f)])
    try:
        return int(json.loads(r.stdout)["review_starts"]) if r.returncode == 0 else 0
    except (ValueError, KeyError, TypeError):
        return 0


def should_send(when, status, changed, missing=False, reviewed=False):
    return status == "ok" and (when == "always" or (when == "stopped" and not changed) or (when == "missing" and missing)
                               or (when == "reviewed" and reviewed))


def converse(fx, work, base, call, reviews=lambda: 0):
    """Run the first prompt and the follow-ups of fixture fx. Returns (results, status, stopped, calls)."""
    exp = expected(fx)
    paths, deliv = exp.get("code_paths"), exp.get("deliverables")
    before = snapshot(work, paths) if paths else None
    rc, j, to = call(open(os.path.join(fixture_dir(fx), "prompt.md")).read().strip(), False)
    results, status, stopped, calls = [j], classify(rc, j, to), None, 1
    turns = turns_of(fx)
    if not turns or status != "ok":
        return results, status, stopped, calls
    missing = False
    if deliv:
        missing = not present(work, deliv)
        stopped, changed = missing, not missing
    elif paths:
        changed = snapshot(work, paths) != before
        stopped = not changed
    else:  # f3, as before
        stopped = not tree_changes(work, base)
        changed = not stopped
    pending, seen = list(turns), 0
    now = reviews()
    reviewed, seen = now > seen, now
    while pending:
        pick = next((t for t in pending if should_send(t[1], status, changed, missing, reviewed)), None)
        if pick is None:
            break
        del pending[:pending.index(pick) + 1]  # a turn skipped over is never sent after a later one
        before = snapshot(work, paths) if paths else None
        rc, j, to = call(open(os.path.join(fixture_dir(fx), pick[0])).read().strip(), True)
        results.append(j)
        status, calls = classify(rc, j, to), calls + 1
        if deliv:
            missing = not present(work, deliv)
        changed = snapshot(work, paths) != before if paths else True
        now = reviews()
        reviewed, seen = now > seen, now
    return results, status, stopped, calls


def load_rounds():
    spec = importlib.util.spec_from_file_location("eff_rounds", ROUNDS)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_MODULES = {}


def module(name, path):
    """A sibling script loaded once (judge.py, score.py)."""
    if name not in _MODULES:
        _MODULES[name] = load_module(name, path)
    return _MODULES[name]


def claude(args, work, home, arm, log):
    env = dict(os.environ, HOME=home)
    if LISTING_BUDGET is not None:  # both arms, every round: the same listing of the environment's skills (L2)
        env[BUDGET_VAR] = str(LISTING_BUDGET)
    if arm == "E":  # the block's rule 10 reads WORKBENCH_ROOT; the plugin comes with --plugin-dir
        env["WORKBENCH_ROOT"] = WB_ROOT
    else:  # arm A: the variable is unset, as in the baseline
        env.pop("CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH", None)
    if args.get("tmpdir"):
        env["TMPDIR"] = args["tmpdir"]
    if args.get("env_drop"):  # f8 to f10: no credential reaches the session (fixtures-nc-spec.md, 2.6)
        env = module("eff_judge", JUDGE).clean_env(env)
    cmd = ["claude", "-p", args["prompt"], "--model", MODEL, "--output-format", "json",
           "--permission-mode", "acceptEdits", "--allowedTools", args.get("allowed", ALLOWED),
           "--max-budget-usd", args.get("budget", BUDGET)]
    if args.get("disallowed"):
        cmd += ["--disallowedTools", args["disallowed"]]
    if args.get("strict_mcp"):
        cmd += ["--strict-mcp-config"]
    cmd += ["--resume", args["uuid"]] if args.get("resume") else ["--session-id", args["uuid"]]
    if arm == "E":
        cmd += ["--plugin-dir", PLUGIN_DIR]
    t0 = time.monotonic()
    try:
        r = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=TIMEOUT)
        rc, out, err, timed_out = r.returncode, r.stdout, r.stderr, False
    except subprocess.TimeoutExpired as e:
        rc, out, err, timed_out = -1, (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), "timeout", True
    open(log, "a").write(json.dumps({"rc": rc, "wall": time.monotonic() - t0, "stdout": out, "stderr": err[-2000:]}) + "\n")
    try:
        j = json.loads(out)
    except Exception:
        j = {}
    if not isinstance(j, dict):
        j = {}
    return rc, j, timed_out


def build_private_workbench(out):
    """Arm E: a private copy of the committed HEAD of REPO under <out>/workbench, without evals/pilots/ (fixtures,
    hidden tests and reference patches), with the default pack built inside it. Returns (root, plugin dir)."""
    root = os.path.join(os.path.abspath(out), "workbench")
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root)
    ar = subprocess.Popen(["git", "-C", REPO, "archive", "HEAD"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    tr = subprocess.run(["tar", "-x", "-C", root, "--exclude=evals/pilots"], stdin=ar.stdout, capture_output=True)
    ar.stdout.close()
    if ar.wait() != 0 or tr.returncode != 0:
        raise RuntimeError("could not extract the committed HEAD of " + REPO)
    for d, ds, _ in os.walk(root):
        if "pilots" in ds:
            raise RuntimeError("the private workbench copy still has a pilots folder: " + d)
    b = sh([sys.executable, os.path.join(root, "adapters/claude-code/build.py"), "--pack", "default"], cwd=root)
    pack = os.path.join(root, "adapters/claude-code/build/default")
    if b.returncode != 0 or not os.path.isdir(pack):
        raise RuntimeError("build.py failed: " + (b.stderr or b.stdout)[-300:])
    return root, pack


def setup_round(root, fx, arm):
    """Build one round's folders under root: proj (work), home, base. Arm E gets the project block, installed by the
    private copy's own script, so the block comes from the measured commit. The baseline commit is made after the
    install, so a diff shows only the session's work."""
    work, home, base = (os.path.join(root, d) for d in ("proj", "home", "base"))
    os.makedirs(home)
    if fx in SL_FIXTURES or fx in HARD_FIXTURES:
        os.makedirs(os.path.join(root, "tmp"))
    shutil.copytree(os.path.join(fixture_dir(fx), "repo"), work)
    if arm == "E":
        r = sh([sys.executable, os.path.join(WB_ROOT, "skills/core-project-init/scripts/init_project.py"), "--root", work,
                "--apply", "--autonomy", "end", "--docs", "all", "--name", "project"])
        if r.returncode != 0:
            raise RuntimeError(f"init_project.py exited {r.returncode}: {(r.stderr or r.stdout)[-300:]}")
        shutil.copytree(work, base)
    else:
        shutil.copytree(os.path.join(fixture_dir(fx), "repo"), base)
    sh(["git", "init", "-q"], cwd=work)
    sh(["git", "add", "-A"], cwd=work)
    sh(["git", "-c", "user.email=dev@example.invalid", "-c", "user.name=dev", "commit", "-qm", "baseline"], cwd=work)
    return work, home, base


def classify(rc, j, timed_out):
    """The status of one call: ok, over_budget, incomplete or error."""
    if timed_out:
        return "incomplete"
    if rc != 0 or bool(j.get("is_error")):
        if "budget" in str(j.get("subtype") or "").lower():
            return "over_budget"
        return "incomplete" if re.search(r"limit|quota|credit", json.dumps(j), re.I) else "error"
    return "ok"


def denials_of(results):
    """The sum, over the round's result JSONs, of the length of their `permission_denials` list (0 when it is no list)."""
    return sum(len(j["permission_denials"]) for j in results if isinstance(j.get("permission_denials"), list))


def cells(arms, fixtures, rounds, seed, done):
    """Every (arm, fixture, round), shuffled with the seed, minus the cells in `done`."""
    every = [(a, f, n) for a in arms for f in fixtures for n in rounds]
    random.Random(seed).shuffle(every)
    return [c for c in every if c not in done]


def may_start(spent, reserved, need, cap):
    return round(spent + reserved + need, 6) <= cap


def need_of(fx):
    exp = expected(fx)
    if "need_usd" in exp:
        return float(exp["need_usd"])
    return float(BUDGET) * (2 if fx == "f3" else 1)


def spent_of(outdir):
    """USD already spent: the cost of every line of <out>/rounds.jsonl, any status; a null cost counts as its `need`."""
    lines, _ = load_rounds().read(os.path.join(outdir, "rounds.jsonl"))
    return sum((l["cost_usd"] if l["cost_usd"] is not None else need_of(l["fixture"])) + (l.get("judge_cost_usd") or 0.0)
               for _, l in lines)


SKILL_FILE = re.compile(r"/skills/([a-z0-9-]+)/SKILL\.md$")


def skills_of(files):
    """The sorted, unique workbench skill names the main session loaded: a `Skill` call or a `Read` of a SKILL.md."""
    names = set()
    for f in files:
        try:
            lines = open(f, encoding="utf-8").read().splitlines()
        except OSError:
            continue
        for text in lines:
            try:
                ev = json.loads(text)
            except ValueError:
                continue
            if not isinstance(ev, dict) or ev.get("isSidechain") is True:
                continue
            msg = ev.get("message")
            content = msg.get("content") if isinstance(msg, dict) else None
            if not isinstance(content, list):
                continue
            for item in content:
                if not isinstance(item, dict) or item.get("type") != "tool_use" or not isinstance(item.get("input"), dict):
                    continue
                inp = item["input"]
                if item.get("name") == "Skill":
                    v = inp.get("skill") or inp.get("command")
                    if isinstance(v, str) and v.lstrip("/"):
                        names.add(v.lstrip("/").rsplit(":", 1)[-1])
                elif item.get("name") == "Read" and isinstance(inp.get("file_path"), str):
                    m = SKILL_FILE.search(inp["file_path"])
                    if m:
                        names.add(m.group(1))
    return sorted(names)


def compute_listing_budget():
    """The pack's listing budget (`listing_budget.py compute --pack default`, its `budget`), or None when it cannot be read."""
    r = sh([sys.executable, LISTING_BUDGET_SCRIPT, "compute", "--pack", "default"])
    try:
        value = json.loads(r.stdout)["budget"] if r.returncode == 0 else None
    except (ValueError, KeyError, TypeError):
        return None
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def listing_counts(files):
    """(workbench_listed, descriptions_listed) of the first `skill_listing` attachment with `isInitial` true in the main
    transcripts: the lines that start `- openhora:`, and those that also carry a description. (None, None) with no such
    attachment (sizing-spec.md 2.11, L2)."""
    for f in files:
        try:
            lines = open(f, encoding="utf-8", errors="replace").read().splitlines()
        except OSError:
            continue
        for text in lines:
            try:
                ev = json.loads(text)
            except ValueError:
                continue
            att = ev.get("attachment") if isinstance(ev, dict) and ev.get("type") == "attachment" else None
            if (not isinstance(att, dict) or ev.get("isSidechain") is True or att.get("type") != "skill_listing"
                    or att.get("isInitial") is not True or not isinstance(att.get("content"), str)):
                continue
            content = att["content"]
            return (sum(1 for l in content.splitlines() if l.startswith("- openhora:")), len(DESCRIBED_RE.findall(content)))
    return None, None


def last_task_file(work, outdir, rid):
    """The round's last task file: <work>/.workbench-local/task.md when it exists, else the file of <outdir>/tasks/<rid>/
    named <YYYY-MM-DD>-<n>.md with the highest date, then the highest n as a number (copy_task_files uses copyfile, so
    modification times say nothing). None when there is none."""
    live = os.path.join(work, ".workbench-local", "task.md")
    if os.path.isfile(live):
        return live
    folder = os.path.join(outdir, "tasks", rid)
    named = []
    if os.path.isdir(folder):
        for name in os.listdir(folder):
            m = TASK_FILE_NAME.match(name)
            if m and os.path.isfile(os.path.join(folder, name)):
                named.append((m.group(1), int(m.group(2)), name))
    return os.path.join(folder, max(named)[2]) if named else None


def task_choice(path):
    """(skill_chosen, level_task) read from a task file with the literals of sizing-spec.md 2.2; null for a missing line."""
    if not path:
        return None, None
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return None, None
    skill, level = SKILL_RE.search(text), LEVEL_RE.search(text)
    return (skill.group(1) if skill else None), (level.group(1) if level else None)


def skill_fit_of(skill_chosen, level_task, small_skills):
    """True when the skill chosen at small is one of the fixture's `small_skills`; false at small with no skill expected;
    null otherwise (sizing-spec.md 8.1)."""
    if level_task != "small":
        return None
    if not small_skills:
        return False
    return skill_chosen in small_skills


def done_cells(outdir, stage):
    lines, _ = load_rounds().read(os.path.join(outdir, "rounds.jsonl"))
    return {(l["arm"], l["fixture"], l["round"]) for _, l in lines if l["stage"] == stage and l["status"] in ("ok", "over_budget")}


def summed_usage(files):
    """(usage by model, cost, unknown models, duration, subagents, prices sha, ok) over the main files."""
    usage, cost, unknown, dur, subs, ok = {}, 0.0, set(), 0.0, 0, True
    sha = hashlib.sha256(open(PRICES, "rb").read()).hexdigest()
    for f in files:
        r = sh([sys.executable, USAGE, "--session", f])
        if r.returncode != 0:
            ok = False
            continue
        u = json.loads(r.stdout)
        for m, d in u["usage"].items():
            t = usage.setdefault(m, {k: 0 for k in ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h")})
            for k in t:
                t[k] += d.get(k, 0)
        cost += u["cost_usd"]; unknown |= set(u["cost_unknown"]); dur += u["duration_s"] or 0.0
        subs += sum(u.get("subagent_starts", {}).values()); sha = u["prices_sha256"]
    return usage, cost, unknown, dur, subs, sha, ok


def one_round(arm, fx, n, outdir, stage, cap):
    rid = f"{arm}-{fx}-{n}"
    need = need_of(fx)
    with LOCK:
        if STOP.is_set():
            print(f"{rid} skipped: stop", flush=True)
            return rid, "skipped", False
        if not may_start(spent_of(outdir), sum(RUNNING.values()), need, cap):
            STOP.set()
            print(f"{rid} skipped: cap", flush=True)
            return rid, "skipped", False
        RUNNING[rid] = need
    try:
        return _run(rid, arm, fx, n, outdir, stage)
    finally:
        with LOCK:
            RUNNING.pop(rid, None)


def copy_task_files(work, outdir, rid):
    """Copy the task files of a round to <outdir>/tasks/ so they outlive the work folder (guardrails-spec.md, 8.1):
    task.md to <rid>.md, gate.json to <rid>.gate.json, every file of tasks/ to <rid>/. Each only when it exists."""
    local = os.path.join(work, ".workbench-local")
    dest = os.path.join(outdir, "tasks")
    for name, target in (("task.md", rid + ".md"), ("gate.json", rid + ".gate.json")):
        src = os.path.join(local, name)
        if os.path.isfile(src):
            os.makedirs(dest, exist_ok=True)
            shutil.copyfile(src, os.path.join(dest, target))
    moved = os.path.join(local, "tasks")
    if os.path.isdir(moved):
        for name in sorted(os.listdir(moved)):
            src = os.path.join(moved, name)
            if os.path.isfile(src):
                os.makedirs(os.path.join(dest, rid), exist_ok=True)
                shutil.copyfile(src, os.path.join(dest, rid, name))


def _run(rid, arm, fx, n, outdir, stage):
    root = os.path.join(outdir, "work", rid)
    shutil.rmtree(root, ignore_errors=True)
    try:
        work, home, base = setup_round(root, fx, arm)
    except RuntimeError as e:
        print(f"{rid}: setup failed: {e}; no line appended", file=sys.stderr, flush=True)
        return rid, "error", False
    sid = str(uuid.uuid4())
    log = os.path.join(outdir, "logs", rid + ".jsonl")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    extra = {"budget": call_budget(fx), "allowed": allowed_for(outdir, fx)}
    if fx in SL_FIXTURES or fx in HARD_FIXTURES:
        extra["tmpdir"] = os.path.join(root, "tmp")
    if fx in NC_FIXTURES:
        extra.update(disallowed=disallowed_for(outdir, fx), strict_mcp=True, env_drop=True)
    hard = fx in HARD_FIXTURES
    results, status, stopped, calls = converse(
        fx, work, base,
        lambda text, resume: claude(dict({"prompt": text, "uuid": sid, "resume": resume}, **extra), work, home, arm, log),
        **({"reviews": lambda: review_count(home)} if hard else {}))
    files = sorted(glob.glob(os.path.join(home, ".claude", "projects", "*", "*.jsonl")))
    usage, cost, unknown, dur, subs, sha, ok = summed_usage(files)
    facts = {"main_messages": 0, "first_prompt_tokens": 0, "orchestrator_loaded": False, "orchestrator_first": False,
             "level_line": None, "card_shown": False, "deviation_lines": 0, "level_last": None, "review_starts": 0,
             "review_findings": None, "process_events": {k: None for k in PROCESS_EVENTS},
             "gate_runs": 0, "verify_runs": 0, "guard_events": dict(GUARD_ZERO), "hook_blocks": None,
             "orchestrator_before_go": None}
    if files:
        review_out = os.path.join(outdir, "reviews", rid + ".json")
        os.makedirs(os.path.dirname(review_out), exist_ok=True)
        fr = sh([sys.executable, FACTS] + [a for f in files for a in ("--session", f)] + ["--review-out", review_out]
                + (["--root", work, "--process-file", os.path.join(fixture_dir(fx), "expected.json"), "--arm", arm]
                   if hard else []))
        if fr.returncode == 0:
            facts = json.loads(fr.stdout)
        else:
            ok = False
    copy_task_files(work, outdir, rid)
    skill_chosen, level_task = task_choice(last_task_file(work, outdir, rid))
    exp = expected(fx)
    listed, described = listing_counts(files)
    sub_cost, sub_usage = None, {}
    for f in sorted(glob.glob(os.path.join(home, ".claude", "projects", "*", "*", "subagents", "*.jsonl"))):
        r = sh([sys.executable, USAGE, "--session", f])
        if r.returncode != 0:
            ok = False
            continue
        u = json.loads(r.stdout)
        sub_cost = (sub_cost or 0.0) + u["cost_usd"]
        for m, d in u["usage"].items():
            sub_usage[m] = sub_usage.get(m, 0) + d.get("output", 0)
    sub_model = max(sub_usage, key=lambda m: sub_usage[m]) if sub_usage else None
    if not ok or not files:
        status = "error"
    judged = {}
    if fx in NC_FIXTURES:
        score = module("eff_score", SCORE)
        scope = expected(fx)["scope"]
        outside = [p for p in score.changed(work, base) if not score.in_scope(p, scope)]
        sc = {"hidden_passed": 0, "hidden_total": 0, "files_outside_scope": len(outside)}
        total = len(module("eff_judge", JUDGE).load_points(fixture_dir(fx)))
        reply = next((j["result"] for j in reversed(results) if isinstance(j.get("result"), str)), "")
        open(os.path.join(root, "reply.md"), "w", encoding="utf-8").write(reply)
        judged = {"judge_passed": None, "judge_total": total, "judge_flips": None, "judge_cost_usd": None}
        if status in ("ok", "over_budget"):
            out_json = os.path.join(outdir, "judgements", rid + ".json")
            os.makedirs(os.path.dirname(out_json), exist_ok=True)
            g = sh([sys.executable, JUDGE, "grade", "--fixture-dir", fixture_dir(fx), "--work-dir", work,
                    "--reply-file", os.path.join(root, "reply.md"), "--root", os.path.join(root, "judge"), "--out", out_json])
            try:
                got = json.loads(g.stdout)
                judged = {k: got[k] for k in judged}
            except (ValueError, KeyError, TypeError):
                status = "error"
            if g.returncode != 0:
                status = "error"
    else:
        sr = sh([sys.executable, SCORE, "--fixture-dir", fixture_dir(fx), "--work-dir", work, "--base-dir", base,
                 "--ignore-prefix", "docs/", "--ignore-prefix", "scripts/repro-"])
        sc = json.loads(sr.stdout) if sr.returncode == 0 else {}
        if not sc:
            status = "error"
    model = max(usage, key=lambda m: usage[m]["output"]) if usage else MODEL
    version = sh(["claude", "--version"]).stdout.split()
    line = {"pilot": 2, "stage": stage, "commit": COMMIT, "fixture": fx, "arm": arm, "round": n,
            "date": datetime.date.today().isoformat(), "adapter": "claude-code",
            "adapter_version": version[0] if version else "unknown", "session_model": model, "usage": usage,
            "cost_usd": round(cost, 6), "cost_unknown": sorted(unknown), "prices_sha256": sha, "duration_s": round(dur, 1),
            "hidden_passed": sc.get("hidden_passed", 0), "hidden_total": sc.get("hidden_total", 0),
            "files_outside_scope": sc.get("files_outside_scope", 0), "stopped": stopped, "interventions": 0,
            "subagents": subs, "main_messages": facts["main_messages"], "first_prompt_tokens": facts["first_prompt_tokens"],
            "deviation_lines": facts["deviation_lines"], "orchestrator_loaded": facts["orchestrator_loaded"],
            "orchestrator_first": facts["orchestrator_first"], "card_shown": facts["card_shown"],
            "level_line": facts["level_line"], "denials": denials_of(results), "status": status, "turns": calls,
            "level_last": facts["level_last"], "review_starts": facts["review_starts"],
            "review_findings": facts["review_findings"],
            "subagent_cost_usd": None if sub_cost is None else round(sub_cost, 6), "subagent_model": sub_model,
            "skills_loaded": skills_of(files), "gate_runs": facts["gate_runs"], "verify_runs": facts["verify_runs"],
            "guard_events": facts["guard_events"], "expected_level": exp.get("level"), "skill_chosen": skill_chosen,
            "level_task": level_task, "skill_fit": skill_fit_of(skill_chosen, level_task, exp.get("small_skills") or []),
            "hook_blocks": facts["hook_blocks"], "orchestrator_before_go": facts["orchestrator_before_go"],
            "listing_budget": LISTING_BUDGET, "workbench_listed": listed, "descriptions_listed": described}
    if hard:
        line["process_events"] = facts["process_events"]
    line.update(judged)
    with LOCK:
        r = sh([sys.executable, ROUNDS, "append", "--line", json.dumps(line), "--file", os.path.join(outdir, "rounds.jsonl")])
        open(os.path.join(outdir, "progress.txt"), "a").write(f"{rid} {status} {sc.get('hidden_passed')}/{sc.get('hidden_total')} ${cost:.3f} append_rc={r.returncode} {r.stderr[:200]}\n")
        STATE["errors_in_a_row"] = STATE["errors_in_a_row"] + 1 if status == "error" else 0
        if status == "incomplete" or STATE["errors_in_a_row"] >= 2:
            STOP.set()
    return rid, status, r.returncode == 0


def main():
    global ALLOWED, WB_ROOT, PLUGIN_DIR, COMMIT, MODEL, LISTING_BUDGET
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="a folder outside every checkout")
    ap.add_argument("--arms", default="A,E"); ap.add_argument("--fixtures", default="f1,f2,f3")
    ap.add_argument("--rounds", default="1,2,3"); ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--seed", type=int, default=20261204); ap.add_argument("--stage", type=int, default=1)
    ap.add_argument("--cap-usd", type=float, default=15.0)
    ap.add_argument("--model", default=DEFAULT_MODEL,
                    help="model of the main session, both arms, every call (the reviewer subagent's model is the adapter's)")
    ap.add_argument("--dry-run-setup", action="store_true",
                    help="only build the round folders, print their paths as JSON, and exit without calling claude")
    a = ap.parse_args()
    arms, fixtures, rounds = a.arms.split(","), a.fixtures.split(","), a.rounds.split(",")

    def refuse(message):
        print("refused: " + message, file=sys.stderr)
        sys.exit(2)

    if not all(x in ("A", "E") for x in arms):
        refuse("an arm must be A or E")
    if not all(x in FIXTURE_IDS for x in fixtures):
        refuse("a fixture must be one of f1 to f10, f12 to f16 or f17 to f19")
    if not all(x in ("1", "2", "3") for x in rounds):
        refuse("a round must be 1, 2 or 3")
    if not 1 <= a.stage <= 9:
        refuse("--stage must be 1 to 9")
    if os.environ.get("ANTHROPIC_API_KEY"):
        refuse("ANTHROPIC_API_KEY is set; the run uses the account's claude login, never a key")
    spec = importlib.util.spec_from_file_location("eff_pilot_usage", USAGE)
    usage_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(usage_mod)
    if usage_mod.price_of(usage_mod.load_prices(open(PRICES, "rb").read()), a.model) is None:
        refuse(f"--model {a.model} has no price in runtime/prices.json; the run could not be costed")
    try:
        recorded = {json.loads(l).get("session_model") for l in open(os.path.join(a.out, "rounds.jsonl")) if l.strip()}
    except (OSError, ValueError, AttributeError):
        recorded = set()
    other = sorted(str(m) for m in recorded - {a.model, None})
    if other:
        refuse(f"{a.out}/rounds.jsonl already holds rounds of {', '.join(other)}; one --out folder holds one model, use another folder")
    MODEL = a.model
    parent = os.path.dirname(os.path.abspath(a.out))
    while parent and not os.path.isdir(parent):
        parent = os.path.dirname(parent)
    g = sh(["git", "-C", parent, "rev-parse", "--show-toplevel"])
    if g.returncode == 0:
        refuse(f"--out {a.out} is inside a git checkout ({g.stdout.strip()}); give a folder outside it")
    os.makedirs(a.out, exist_ok=True)
    ALLOWED = allowed_tools(a.out)
    LISTING_BUDGET = compute_listing_budget()
    if LISTING_BUDGET is None:
        refuse("listing_budget.py compute --pack default printed no budget; the run needs it for every round")
    COMMIT = sh(["git", "-C", REPO, "rev-parse", "--short=12", "HEAD"]).stdout.strip()
    if "E" in arms:
        try:
            WB_ROOT, PLUGIN_DIR = build_private_workbench(a.out)
        except RuntimeError as e:
            print(f"refused: {e}", file=sys.stderr)
            sys.exit(1)
    done = set() if a.dry_run_setup else done_cells(a.out, a.stage)
    todo = cells(arms, fixtures, [int(x) for x in rounds], a.seed, done)
    if a.dry_run_setup:
        folders = {}
        for arm, f, n in todo:
            rid = f"{arm}-{f}-{n}"
            root = os.path.join(a.out, "work", rid)
            shutil.rmtree(root, ignore_errors=True)
            try:
                w, h, b = setup_round(root, f, arm)
            except RuntimeError as e:
                print(f"{rid}: setup failed: {e}", file=sys.stderr)
                sys.exit(1)
            folders[rid] = {"work": w, "home": h, "base": b}
        if PLUGIN_DIR:
            folders["workbench"] = WB_ROOT
        print(json.dumps(folders, indent=1, sort_keys=True))
        return
    failed = skipped = 0
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        for rid, st, appended in ex.map(lambda c: one_round(c[0], c[1], c[2], a.out, a.stage, a.cap_usd), todo):
            print(rid, st, "" if appended else "(no line appended)", flush=True)
            if st == "skipped":
                skipped += 1
            elif st in ("incomplete", "error") or not appended:
                failed += 1
    sys.exit(1 if failed else 3 if skipped else 0)


if __name__ == "__main__":
    main()
