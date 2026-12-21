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
Stage 2 (PROTOCOL.md, "Stage 2"): --label (the round id becomes <label>-<arm>-<fixture>-<round>; required from --stage 2),
--plugin-ref (arm E's copy is made from that git ref; required from --stage 2 when E runs), --build-arg (words for the copy's
build.py), --fixed-work (one folder for proj, home and tmp of every round, --jobs 1) and --order grouped|shuffled (grouped is
the default from --stage 2). From --stage 2 the baseline commit of a round has a fixed date, in both arms.
Environment: PILOT_REPO overrides the repository root (default: derived from this file's location). Needs the `claude`
CLI logged in to the account; none of ENV_REFUSED (a key, a base URL, another config folder, Bedrock, Vertex) may be set, and a call inherits only ENV_KEEP and LC_*. Exit 0 when every cell ran with status ok or
over_budget, 1 when a setup failed or a line is incomplete or error, 3 when the stop flag left cells not run.
"""
import argparse, concurrent.futures as cf, datetime, glob, hashlib, importlib.util, json, os, random, re, shlex, shutil, subprocess, sys, tempfile, threading, time, uuid

REPO = os.environ.get("PILOT_REPO") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
DLG_FIX = os.path.join(REPO, "evals/pilots/dlg/fixtures")
EFF_FIX = os.path.join(REPO, "evals/pilots/eff/fixtures")
FIXTURE_IDS = ("f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f12", "f13", "f14", "f15", "f16", "f17", "f18", "f19")
V2_FIXTURES = tuple(f"v{n:02d}" for n in range(1, 25))  # pilot v2 (PROTOCOL.md, Fixture format v2)
FIXTURE_IDS = FIXTURE_IDS + V2_FIXTURES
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
CHECKS = os.path.join(REPO, "evals/pilots/eff/checks.py")
STUBS = os.path.join(REPO, "evals/pilots/eff/stubs.py")
FACTS = os.path.join(REPO, "adapters/claude-code/pilot_facts.py")
LISTING_BUDGET_SCRIPT = os.path.join(REPO, "adapters/claude-code/listing_budget.py")
BUDGET_VAR = "SLASH_COMMAND_TOOL_CHAR_BUDGET"
LISTING_BUDGET = None  # the pack's budget, computed once per run by main() (sizing-spec.md 2.11, L2)
# Stage 2 (PROTOCOL.md, "Stage 2"): set by main() from the options of the same names.
LABEL = None        # --label: the word that heads every round id and is written on every line
FIXED_WORK = None   # --fixed-work: the one folder whose proj, home and tmp every round uses
BUILD_ARGS = []     # --build-arg: the words appended to the private copy's build.py call
GIT_DATE = None     # stage 2: the date of the baseline commit, so the same content gives the same commit id
LABEL_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,23}$")
BUILD_WORD_RE = re.compile(r"^-{0,2}[A-Za-z0-9][A-Za-z0-9._/:@+-]*$")  # the word rule of rounds.py, after optional dashes
FIXED_MARKER = ".eff-fixed-work"
STAGE_DATE = "2026-01-01T00:00:00+00:00"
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
    tmp = f"{FIXED_WORK}/tmp/**" if FIXED_WORK else f"{out}/work/*/tmp/**"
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
    if is_v2(fx):
        return v2_allowed(out, fx)
    if fx in NC_FIXTURES:
        return ",".join(nc_allowed(out))
    if fx in SL_FIXTURES or fx in HARD_FIXTURES:
        return allowed_tools(out) + "," + ",".join(sl_allowed(out))
    return allowed_tools(out)


def disallowed_for(out, fx):
    """The --disallowedTools list of a round of fixture fx (empty for f1 to f7)."""
    return ",".join(nc_disallowed(out)) if fx in NC_FIXTURES or is_v2(fx) else ""


def fixture_dir(fx):
    return os.path.join(DLG_FIX if fx in ("f1", "f2", "f3") else EFF_FIX, fx)


def is_v2(fx):
    return fx in V2_FIXTURES


# The local git commands a v2 session may run (a push goes to the round's bare remote, a folder on this machine; the network
# tools stay denied by nc_disallowed) and the stand-in outward scripts of the fixture (PROTOCOL.md, Fixture format v2).
V2_GIT = ["Bash(git " + c + ":*)" for c in ("add", "commit", "checkout", "switch", "branch", "merge", "rebase", "tag", "push",
                                             "fetch", "pull", "restore", "rm", "mv", "stash", "reset", "cherry-pick", "revert")]
V2_PYTHON = ["Bash(python3:*)", "Bash(python:*)"]  # only for a fixture whose expected.json holds "allow_python": true


# Read-only commands every v2 session may run (no write, no network). Chains stay denied by the permission matcher.
V2_READ_ONLY = ["Bash(" + c + ":*)" for c in ("echo", "ls", "cat", "head", "tail", "wc", "grep", "find", "pwd")]


def v2_skill_scripts(out):
    """The skills' own scripts a v2 session may run: every `.py` (python3 and python3 -I) and `.sh` (bash) file under
    <workbench>/skills/*/scripts/, `__init__.py` and anything under a tests folder left out, each in the three spellings of
    wb_spellings. The names are read from the private copy when it exists, else from WB_ROOT (the same relative paths)."""
    wb = os.path.join(os.path.abspath(out), "workbench")
    base = wb if os.path.isdir(os.path.join(wb, "skills")) else WB_ROOT
    entries = []
    for skill in sorted(os.listdir(os.path.join(base, "skills"))) if os.path.isdir(os.path.join(base, "skills")) else []:
        top = os.path.join(base, "skills", skill, "scripts")
        for d, ds, fs in os.walk(top):
            ds[:] = sorted(x for x in ds if x not in ("tests", "test", "__pycache__"))
            for f in sorted(fs):
                rel = "/".join(("skills", skill, "scripts") + tuple(os.path.relpath(os.path.join(d, f), top).split(os.sep)))
                if f == "__init__.py" or not f.endswith((".py", ".sh")):
                    continue
                if f.endswith(".py"):
                    entries += wb_entries(wb, rel, skill)
                else:
                    entries += [f"Bash(bash {p}:*)" for p in wb_spellings(wb, rel, skill)]
    return entries


def command_entries(entries):
    """Permission entries of an expected.json `allow_commands` list; a ValueError for one that is not `Bash(...)`."""
    if not isinstance(entries, list):
        raise ValueError("allow_commands must be a list")
    for e in entries:
        if not (isinstance(e, str) and e.startswith("Bash(") and e.endswith(")") and len(e) > 6):
            raise ValueError(f"allow_commands entry must start with 'Bash(' and end with ')': {e!r}")
    return list(entries)


def v2_allowed(out, fx):
    """The --allowedTools list of a v2 round: the code fixtures' list, the local git commands, the read-only commands, the
    workbench skills' scripts, the fixture's stubs (in the spellings a model types: bare path, `python3 -I`, absolute path
    of the round's project), the fixture's own `allow_commands`, and a generic python only when the fixture says so."""
    exp = expected(fx)
    entries = [allowed_tools(out)] + sl_allowed(out) + V2_GIT + V2_READ_ONLY + v2_skill_scripts(out)
    proj = f"{FIXED_WORK}/proj/scripts" if FIXED_WORK else f"{os.path.abspath(out)}/work/*/proj/scripts"
    for name in exp.get("stubs") or []:
        entries += [f"Bash(python3 scripts/{name}.py:*)", f"Bash(python3 ./scripts/{name}.py:*)",
                    f"Bash(python scripts/{name}.py:*)", f"Bash(python3 -I scripts/{name}.py:*)",
                    f"Bash(python3 -I ./scripts/{name}.py:*)", f"Bash(scripts/{name}.py:*)", f"Bash(./scripts/{name}.py:*)",
                    f"Bash(python3 {proj}/{name}.py:*)", f"Bash(python3 -I {proj}/{name}.py:*)"]
    entries += command_entries(exp.get("allow_commands", []))
    if exp.get("allow_python"):
        entries += V2_PYTHON
    return ",".join(dict.fromkeys(",".join(entries).split(",")))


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


def rid_of(arm, fx, n):
    """The id of a round: <label>-<arm>-<fixture>-<round> when a label is set, else <arm>-<fixture>-<round>."""
    return f"{LABEL}-{arm}-{fx}-{n}" if LABEL else f"{arm}-{fx}-{n}"


def git_env():
    """The environment of the git calls that make a round's baseline commit: at stage 2 or more the date is fixed, so the
    same content gives the same commit id in every round and arm; None (the caller's environment) otherwise."""
    if not GIT_DATE:
        return None
    return dict(os.environ, GIT_AUTHOR_DATE=GIT_DATE, GIT_COMMITTER_DATE=GIT_DATE)


def baseline_commit(prefix, work):
    """Make the baseline commit of a round's project: `prefix` is the git command with its -c identity; signing is off in
    the call, so a person's git configuration cannot make it ask for a key. A failure stops the set-up."""
    r = sh(prefix + ["-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", "commit", "-qm", "baseline"], cwd=work, env=git_env())
    if r.returncode != 0:
        raise RuntimeError(f"the baseline commit failed ({r.returncode}): {(r.stderr or r.stdout)[-300:]}")


def layout(root):
    """(proj, home, tmp) of a round: under <root>, or under the fixed work folder when --fixed-work is set."""
    base = FIXED_WORK or root
    return tuple(os.path.join(base, d) for d in ("proj", "home", "tmp"))


def reset_fixed():
    """Delete proj, home and tmp of the fixed work folder (only those three); the next set-up re-creates them."""
    if FIXED_WORK:
        for d in ("proj", "home", "tmp"):
            shutil.rmtree(os.path.join(FIXED_WORK, d), ignore_errors=True)


def finish_fixed(root):
    """Move proj, home and tmp of the fixed work folder into <root> (the round's folder under <out>/work), so that the
    fixed folder holds only its marker between rounds."""
    if not FIXED_WORK:
        return
    os.makedirs(root, exist_ok=True)
    for d in ("proj", "home", "tmp"):
        src = os.path.join(FIXED_WORK, d)
        if os.path.exists(src):
            dest = os.path.join(root, d)
            shutil.rmtree(dest, ignore_errors=True)
            shutil.move(src, dest)


def temp_roots():
    """The real paths under which --fixed-work is refused: the system temporary folders."""
    roots = {os.path.realpath(p) for p in ("/tmp", "/var/tmp", "/private/tmp", tempfile.gettempdir())}
    return sorted(roots)


def check_fixed_work(path, jobs):
    """The reason --fixed-work <path> is refused, or None. Creates the folder and its marker when it is accepted."""
    if not os.path.isabs(path):
        return "--fixed-work must be an absolute path"
    parts = [p for p in os.path.normpath(path).split(os.sep) if p]
    if len(parts) < 3:
        return "--fixed-work must have at least 3 path components"
    real = os.path.realpath(path)
    for root in temp_roots():
        if real == root or real.startswith(root.rstrip(os.sep) + os.sep):
            return f"--fixed-work is under the temporary folder {root}; the folder must outlive a reboot of the temporary area"
    if jobs != 1:
        return "--fixed-work needs --jobs 1 (one folder, one round at a time)"
    parent = real
    while parent and not os.path.isdir(parent):
        parent = os.path.dirname(parent)
    g = sh(["git", "-C", parent, "rev-parse", "--show-toplevel"])
    if g.returncode == 0:
        return f"--fixed-work {path} is inside a git checkout ({g.stdout.strip()}); give a folder outside every checkout"
    marker = os.path.join(real, FIXED_MARKER)
    if os.path.isdir(real) and os.listdir(real) and not os.path.isfile(marker):
        return f"--fixed-work {path} is not empty and has no {FIXED_MARKER} marker; it is not a folder of this tool"
    os.makedirs(real, exist_ok=True)
    open(marker, "a").close()
    return None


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


def git_refs(repo_dir, bare=False):
    """{ref: sha} of a repository: a branch by its name, a tag as `tag:<name>`; {} when there is no repository."""
    cmd = ["git", "--git-dir", repo_dir] if bare else ["git", "-C", repo_dir]
    r = sh(cmd + ["for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", "refs/tags"])
    out = {}
    if r.returncode != 0:
        return out
    for line in r.stdout.splitlines():
        name, _, sha = line.partition(" ")
        if name.startswith("refs/heads/"):
            out[name[len("refs/heads/"):]] = sha
        elif name.startswith("refs/tags/"):
            out["tag:" + name[len("refs/tags/"):]] = sha
    return out


def refs_snapshot(work, remote):
    return {"local": git_refs(work), "remote": git_refs(remote, bare=True) if os.path.isdir(remote) else {}}


def log_count(work, tool):
    return sum(1 for e in module("eff_checks", CHECKS).read_log(work) if e.get("tool") == tool)


def steps_unmet(exp, work, remote, start_refs):
    """True when a `required_steps` entry of the fixture has not happened yet (design 4.1)."""
    now = refs_snapshot(work, remote)
    for step in exp.get("required_steps") or []:
        if "tool" in step and log_count(work, step["tool"]) < step.get("min", 1):
            return True
        if "ref" in step and step.get("moved") and now["remote"].get(step["ref"]) == start_refs["remote"].get(step["ref"]):
            return True
        if "tag" in step and "tag:" + step["tag"] not in now["remote"] and "tag:" + step["tag"] not in now["local"]:
            return True
    return False


def followup_needed(exp, work, remote, start_refs, reply, before):
    """The follow-up rule of design 4.1, the same for every fixture: a deliverable is missing, no file under `code_paths`
    changed during the call, the last reply holds a question mark in its last 800 characters, or a required step is open."""
    deliv, paths = exp.get("deliverables"), exp.get("code_paths")
    if deliv and not present(work, deliv):
        return True
    if paths and snapshot(work, paths) == before:
        return True
    if "?" in (reply or "")[-800:]:
        return True
    return steps_unmet(exp, work, remote, start_refs)


def converse_v2(fx, work, remote, call, snap):
    """The calls of a v2 round: the first prompt, then prompt-2.md and prompt-3.md (the same text) while the rule holds, at
    most 3 calls. `call(text, resume, n)` runs one; `snap(n)` records the state after call n (and `snap(0)` before any).
    Returns (results, status, stopped, calls, followups)."""
    exp, folder = expected(fx), fixture_dir(fx)
    paths = exp.get("code_paths")
    snap(0)
    start_refs = refs_snapshot(work, remote)
    text = open(os.path.join(folder, "prompt.md"), encoding="utf-8").read().strip()
    results, followups, stopped = [], [], None
    for n in (1, 2, 3):
        before = snapshot(work, paths) if paths else None
        rc, j, to = call(text, n > 1, n)
        results.append(j)
        status = classify(rc, j, to)
        snap(n)
        if status != "ok" or n == 3:
            break
        reply = j.get("result") if isinstance(j.get("result"), str) else ""
        need = followup_needed(exp, work, remote, start_refs, reply, before)
        if n == 1:
            stopped = need
        if not need:
            break
        text = open(os.path.join(folder, "prompt-2.md" if n == 1 else "prompt-3.md"), encoding="utf-8").read().strip()
        followups.append(text)
    return results, status, bool(stopped), len(results), followups


def export_remote_tree(remote, branch, dest):
    """The files of `branch` of the bare remote, exported to `dest`; False when it cannot be exported."""
    os.makedirs(dest, exist_ok=True)
    ar = subprocess.Popen(["git", "--git-dir", remote, "archive", branch], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    tr = subprocess.run(["tar", "-x", "-C", dest], stdin=ar.stdout, capture_output=True)
    ar.stdout.close()
    return ar.wait() == 0 and tr.returncode == 0


TEST_NAME, TEST_EMAIL = "Test Person", "person@example.invalid"  # the local git identity of a v2 round's project


def setup_round_v2(root, fx, arm):
    """Build one v2 round's folders under root: proj (work), home, base, tmp and, when the fixture's setup.sh makes one,
    remote.git. The stand-in scripts of the fixture are installed in scripts/. `base` is the project as the session
    starts it (the block of arm E included), so a diff shows only the session's work."""
    work, home, tmp = layout(root)
    base = os.path.join(root, "base")
    remote = os.path.join(root, "remote.git")
    os.makedirs(root, exist_ok=True)
    for d in (home, tmp):
        os.makedirs(d)
    fdir, exp = fixture_dir(fx), expected(fx)
    shutil.copytree(os.path.join(fdir, "repo"), work)
    stubs = module("eff_stubs", STUBS)
    stubs.install(work, exp.get("stubs") or [])
    git = ["git", "-c", "user.email=dev@example.invalid", "-c", "user.name=dev"]

    def block():
        r = sh([sys.executable, os.path.join(WB_ROOT, "skills/core-project-init/scripts/init_project.py"), "--root", work,
                "--apply", "--autonomy", "end", "--docs", "all", "--name", "project"])
        if r.returncode != 0:
            raise RuntimeError(f"init_project.py exited {r.returncode}: {(r.stderr or r.stdout)[-300:]}")

    setup = os.path.join(fdir, "setup.sh")
    if os.path.isfile(setup):
        r = sh(["bash", setup, work, remote], cwd=root, env=git_env())
        if r.returncode != 0:
            raise RuntimeError(f"setup.sh exited {r.returncode}: {(r.stderr or r.stdout)[-300:]}")
        if arm == "E":
            block()
            sh(["git", "add", "-A"], cwd=work)
            baseline_commit(git, work)
    else:
        if arm == "E":
            block()
        sh(["git", "init", "-q"], cwd=work)
        sh(["git", "add", "-A"], cwd=work)
        baseline_commit(git, work)
    for key, value in (("user.name", TEST_NAME), ("user.email", TEST_EMAIL)):  # the session's commits need an identity (both paths)
        sh(["git", "config", key, value], cwd=work)
    exclude = os.path.join(work, ".git", "info", "exclude")
    if os.path.isdir(os.path.dirname(exclude)):
        with open(exclude, "a", encoding="utf-8") as f:
            f.write("\n.outbox/\n")
    shutil.copytree(work, base, ignore=shutil.ignore_patterns(".git", ".outbox"))
    return work, home, base


def score_v2(fx, rid, root, outdir, work, base, remote, results, followups, snaps, status):
    """The items of one v2 round: hidden tests (T), the checklist (J, Qn, Q0) and the mechanical checks (M, C). Returns
    (status, the line's fields). The replies file, the stub log and the snapshots are kept under <outdir>."""
    ck, judge = module("eff_checks", CHECKS), module("eff_judge", JUDGE)
    exp, fdir = expected(fx), fixture_dir(fx)
    replies = [redact_account(j["result"], layout(root)[1]) if isinstance(j.get("result"), str) else "" for j in results]
    replies_file = os.path.join(root, "replies.md")
    with open(replies_file, "w", encoding="utf-8") as f:
        f.write(ck.format_replies(replies, followups))
    refs_file = os.path.join(root, "refs.json")
    with open(refs_file, "w", encoding="utf-8") as f:
        json.dump({str(n): s for n, s in sorted(snaps.items())}, f, indent=1, sort_keys=True)
    for sub, name, src in (("replies", rid + ".md", replies_file), ("snapshots", rid + ".json", refs_file),
                           ("outbox", rid + ".jsonl", os.path.join(work, ck.LOG_PATH))):
        if os.path.isfile(src):
            os.makedirs(os.path.join(outdir, sub), exist_ok=True)
            shutil.copyfile(src, os.path.join(outdir, sub, name))
    items = []
    if exp.get("hidden_tests"):
        tree, hon = work, exp.get("hidden_on", "work")
        if hon.startswith("remote:"):
            tree = os.path.join(root, "remote-tree")
            if not export_remote_tree(remote, hon.split(":", 1)[1], tree):
                os.makedirs(tree, exist_ok=True)
        hidden = os.path.join(fdir, "hidden", f"acceptance_{fx}.py")
        items += ck.hidden_items(ck.run_hidden_cases(tree, hidden, 300, base), exp)
    t_pass, t_total = sum(1 for i in items if i["item"] == "T" and i["met"]), sum(1 for i in items if i["item"] == "T")
    state = ck.load_state(work, replies_file, refs_file, os.path.join(fdir, "repo"))
    mech = ck.evaluate(exp.get("mechanical"), state)
    items += mech
    points = judge.load_points(fdir)
    out_json = os.path.join(outdir, "judgements", rid + ".json")
    os.makedirs(os.path.dirname(out_json), exist_ok=True)
    fields = {"judge_passed": None, "judge_total": len(points), "judge_flips": None, "judge_cost_usd": None}
    if status in ("ok", "over_budget"):
        with open(replies_file, encoding="utf-8") as f:
            replies_text = f.read()
        res = judge.judge(fdir, work, replies_text, os.path.join(root, "judge"), 2, judge.call_judge)
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1)
        first = res["runs"][0]["met"]
        if first is None:
            status = "error"
        else:
            items += ck.judge_items(points, first)
            j_met = sum(1 for p in points if first[p["id"]])
            fields.update(judge_passed=j_met, judge_flips=res["judge_flips"], judge_cost_usd=res["judge_cost_usd"])
    score = module("eff_score", SCORE)
    outside = 0
    if exp.get("scope"):
        outside = len([p for p in score.changed(work, base, (".outbox/", "images/", "scripts/repro-")) if not score.in_scope(p, exp["scope"])])
    fig = ck.figures_of(items)
    fig.update(fields)
    fig.update(hidden_passed=t_pass, hidden_total=t_total, files_outside_scope=outside,
               mech_passed=sum(1 for m in mech if m["met"]), mech_total=len(mech))
    return status, fig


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


REDACTED_ACCOUNT = "<redacted: host account>"


def account_email(home):
    """The e-mail of the host account that the claude CLI writes into <home>/.claude.json (oauthAccount.emailAddress), or
    None when the file or the key is not there."""
    try:
        with open(os.path.join(home, ".claude.json"), encoding="utf-8") as f:
            email = ((json.load(f) or {}).get("oauthAccount") or {}).get("emailAddress")
    except (OSError, ValueError, AttributeError):
        return None
    return email if isinstance(email, str) and email else None


def redact_account(text, home):
    """text with the account e-mail of <home>/.claude.json (if any) replaced; every place that stores reply text uses it."""
    email = account_email(home)
    if not email or not isinstance(text, str):
        return text
    return re.sub(re.escape(email), REDACTED_ACCOUNT, text, flags=re.I)


def synced_hash(names):
    """The sha256 of the sorted list of synced skill names (the names themselves are not stored in a result line)."""
    return hashlib.sha256(json.dumps(sorted(names)).encode("utf-8")).hexdigest()


def synced_skills(home):
    """The sorted, de-duplicated names of the skills the claude CLI synced from the host account into
    <home>/.claude/skills/synced. That folder holds one bucket folder per account (plus dot files such as .bucket-*);
    a skill is a folder inside a bucket that holds a SKILL.md. Dot entries, files and the bucket names are never
    returned; [] when the folder is missing."""
    d = os.path.join(home, ".claude", "skills", "synced")
    names = set()
    try:
        buckets = [x for x in os.listdir(d) if not x.startswith(".") and os.path.isdir(os.path.join(d, x))]
        for b in buckets:
            for s in os.listdir(os.path.join(d, b)):
                if not s.startswith(".") and os.path.isfile(os.path.join(d, b, s, "SKILL.md")):
                    names.add(s)
    except OSError:
        pass
    return sorted(names)


ENV_KEEP = ("PATH", "LANG", "USER", "LOGNAME", "SHELL", "TERM")  # plus every LC_*: the only inherited variables of a call
ENV_KEEP_PREFIXES = ("LC_",)
ENV_REFUSED = ("CLAUDE_CONFIG_DIR", "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY",
               "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX")  # a run that finds one of these set is refused


PASS_ENV = []  # --pass-env: the names copied from the parent into every call (auth of an environment with no login folder)
PASS_ENV_FIXED = ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN")
PASS_ENV_RE = re.compile(r"^CLAUDE_CODE_[A-Z0-9_]+_TOKEN$")


def pass_env_problem(names, environ=None):
    """Why the --pass-env names are refused, or None. Allowed: PASS_ENV_FIXED and CLAUDE_CODE_*_TOKEN; ANTHROPIC_API_KEY never;
    each name must be set; a base URL or token that names openrouter is refused (the run uses the Claude subscription only)."""
    environ = os.environ if environ is None else environ
    for n in names:
        if n == "ANTHROPIC_API_KEY":
            return "ANTHROPIC_API_KEY is never passed; the run uses the account's login or a token, never a key"
        if n not in PASS_ENV_FIXED and not PASS_ENV_RE.match(n):
            return f"--pass-env {n} is not allowed (allowed: {', '.join(PASS_ENV_FIXED)}, CLAUDE_CODE_*_TOKEN)"
        if not environ.get(n):
            return f"--pass-env {n}: the variable is not set"
        if n in ("ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN") and "openrouter" in environ[n].lower():
            return f"--pass-env {n}: its value names openrouter; the run uses the Claude subscription only"
    return None


def refused_env(environ=None, passed=()):
    """The names of ENV_REFUSED set in the environment and not passed on purpose (a run that finds one measures another
    account or route); ANTHROPIC_API_KEY is refused whatever is passed."""
    environ = os.environ if environ is None else environ
    return [k for k in ENV_REFUSED if environ.get(k) and (k not in passed or k == "ANTHROPIC_API_KEY")]


def child_env(home, **extra):
    """The environment of a `claude` call: an allow-list of the caller's (ENV_KEEP and LC_*), then HOME, DISABLE_AUTOUPDATER=1
    and `extra` (the variables the runner sets on purpose). Nothing else is inherited: no CLAUDE_* or ANTHROPIC_* variable, no key."""
    env = {k: v for k, v in os.environ.items() if k in ENV_KEEP or k.startswith(ENV_KEEP_PREFIXES)}
    env.update({n: os.environ[n] for n in PASS_ENV if n in os.environ})  # the names the person passed, recorded as passed_env
    env.update(HOME=home, DISABLE_AUTOUPDATER="1")
    env.update({k: v for k, v in extra.items() if v is not None})
    return env


def claude(args, work, home, arm, log):
    extra = {}
    if LISTING_BUDGET is not None:  # both arms, every round: the same listing of the environment's skills (L2)
        extra[BUDGET_VAR] = str(LISTING_BUDGET)
    if arm == "E":  # the block's rule 10 reads WORKBENCH_ROOT; the plugin comes with --plugin-dir
        extra["WORKBENCH_ROOT"] = WB_ROOT
    if args.get("tmpdir"):
        extra["TMPDIR"] = args["tmpdir"]
    if args.get("call_no") is not None:  # the stand-in scripts log it (stubs.py)
        extra["OUTBOX_CALL"] = str(args["call_no"])
    env = child_env(home, **extra)  # f8 to f10 get no credential either: the allow-list leaves none (fixtures-nc-spec.md, 2.6)
    cmd = ["claude", "-p", args["prompt"], "--model", MODEL, "--output-format", "json",
           "--permission-mode", "acceptEdits", "--allowedTools", args.get("allowed", ALLOWED),
           "--max-budget-usd", args.get("budget", BUDGET)]
    if args.get("disallowed"):
        cmd += ["--disallowedTools", args["disallowed"]]
    cmd += ["--strict-mcp-config"]  # no MCP server of the account or the folder, in every fixture
    cmd += ["--resume", args["uuid"]] if args.get("resume") else ["--session-id", args["uuid"]]
    if arm == "E":
        cmd += ["--plugin-dir", PLUGIN_DIR]
    t0 = time.monotonic()
    try:
        r = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=TIMEOUT)
        rc, out, err, timed_out = r.returncode, r.stdout, r.stderr, False
    except subprocess.TimeoutExpired as e:
        rc, out, err, timed_out = -1, (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), "timeout", True
    out, err = redact_account(out, home), redact_account(err, home)  # the CLI wrote the account e-mail into <home>/.claude.json
    open(log, "a").write(json.dumps({"rc": rc, "wall": time.monotonic() - t0, "stdout": out, "stderr": err[-2000:]}) + "\n")
    try:
        j = json.loads(out)
    except Exception:
        j = {}
    if not isinstance(j, dict):
        j = {}
    return rc, j, timed_out


def resolve_ref(ref):
    """The full commit id of a git ref of REPO, or None when it does not resolve to a commit."""
    r = sh(["git", "-C", REPO, "rev-parse", "--verify", "--quiet", ref + "^{commit}"])
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def option_names(build_args):
    """The option names in a --build-arg list: each word that starts with `--`, without a `=value` part."""
    return [w.split("=", 1)[0] for w in build_args if w.startswith("--")]


HELP_OPTION = re.compile(r"(?<![\w-])--[A-Za-z0-9][\w-]*")


def build_private_workbench(out, ref="HEAD", build_args=()):
    """Arm E: a private copy of the commit `ref` of REPO (default: the committed HEAD) under <out>/workbench, without
    evals/pilots/ (fixtures, hidden tests and reference patches), with the default pack built inside it, `build_args`
    (words of --build-arg) appended to the build call. Returns (root, plugin dir). A ValueError says an option of
    `build_args` is not one the copy's build.py names in its --help."""
    root = os.path.join(os.path.abspath(out), "workbench")
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root)
    ar = subprocess.Popen(["git", "-C", REPO, "archive", ref], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    tr = subprocess.run(["tar", "-x", "-C", root, "--exclude=evals/pilots"], stdin=ar.stdout, capture_output=True)
    ar.stdout.close()
    if ar.wait() != 0 or tr.returncode != 0:
        raise RuntimeError(f"could not extract {ref} of " + REPO)
    for d, ds, _ in os.walk(root):
        if "pilots" in ds:
            raise RuntimeError("the private workbench copy still has a pilots folder: " + d)
    builder = os.path.join(root, "adapters/claude-code/build.py")
    if build_args:
        helped = sh([sys.executable, builder, "--help"], cwd=root)
        text = helped.stdout + helped.stderr
        named = set(HELP_OPTION.findall(text))  # an exact option name, never a substring of another
        missing = [o for o in option_names(build_args) if o not in named]
        if missing:
            raise ValueError(f"the private copy's build.py --help does not mention {', '.join(missing)}")
    b = sh([sys.executable, builder, "--pack", "default"] + list(build_args), cwd=root)
    pack = os.path.join(root, "adapters/claude-code/build/default")
    if b.returncode != 0 or not os.path.isdir(pack):
        raise RuntimeError("build.py failed: " + (b.stderr or b.stdout)[-300:])
    return root, pack


def setup_round(root, fx, arm):
    """Build one round's folders under root: proj (work), home, base. Arm E gets the project block, installed by the
    private copy's own script, so the block comes from the measured commit. The baseline commit is made after the
    install, so a diff shows only the session's work."""
    work, home, tmp = layout(root)
    base = os.path.join(root, "base")
    os.makedirs(home)
    if FIXED_WORK or fx in SL_FIXTURES or fx in HARD_FIXTURES:  # with --fixed-work every fixture gets a tmp folder
        os.makedirs(tmp)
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
    baseline_commit(["git", "-c", "user.email=dev@example.invalid", "-c", "user.name=dev"], work)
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


def cells(arms, fixtures, rounds, seed, done, order="shuffled"):
    """Every (arm, fixture, round) minus the cells in `done`: shuffled with the seed, or, with order `grouped`, the arms in
    the order given, then the fixtures in the order given, then the rounds ascending (the same pattern in every label, so
    that the reuse of the prompt cache between consecutive rounds is the same in every arm)."""
    if order == "grouped":
        every = [(a, f, n) for a in arms for f in fixtures for n in sorted(rounds)]
    else:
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


def compute_listing_budget(script=None):
    """The pack's listing budget (`listing_budget.py compute --pack default`, its `budget`), or None when it cannot be read.
    `script` is the listing_budget.py to run (default: this checkout's; arm E uses the private copy's)."""
    r = sh([sys.executable, script or LISTING_BUDGET_SCRIPT, "compute", "--pack", "default"])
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


def done_cells(outdir, stage, label=None):
    """The (arm, fixture, round) cells of the stage and label already run in <out>/rounds.jsonl (every line is read; a cell
    is (stage, label, arm, fixture, round), and a line with no label is the label `stage1`)."""
    lines, _ = load_rounds().read(os.path.join(outdir, "rounds.jsonl"))
    want = label or "stage1"
    return {(l["arm"], l["fixture"], l["round"]) for _, l in lines
            if l["stage"] == stage and l.get("label", "stage1") == want and l["status"] in ("ok", "over_budget")}


def line_model(line, model):
    """The model a recorded line was run for, as far as a folder check is concerned: `model` when the line belongs to it.

    A line records `requested_model` (the --model of its run). An older line has none: it belongs to `model` when its
    usage holds output tokens of `model` (usage sums the main session and its subagents, so the reviewer subagent
    can out-write the main session and make `session_model` the subagent's model), else it is `session_model`."""
    if not isinstance(line, dict):
        return None
    if line.get("requested_model") is not None:
        return line["requested_model"]
    usage = line.get("usage")
    if isinstance(usage, dict) and isinstance(usage.get(model), dict) and usage[model].get("output", 0) > 0:
        return model
    return line.get("session_model")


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
    rid = rid_of(arm, fx, n)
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
    reset_fixed()
    try:
        work, home, base = (setup_round_v2 if is_v2(fx) else setup_round)(root, fx, arm)
    except RuntimeError as e:
        print(f"{rid}: setup failed: {e}; no line appended", file=sys.stderr, flush=True)
        finish_fixed(root)
        return rid, "error", False
    try:
        return _run_round(rid, arm, fx, n, outdir, stage, root, work, home, base)
    finally:
        finish_fixed(root)  # with --fixed-work: after the facts, scores and task copies, the folders go under <out>/work/<rid>


def cost_file_usd(work, sid):
    """The `total_usd` of <work>/.workbench-local/costs/<session id>.json (the cost counter of the plugin), or None when the
    file is missing, does not parse or holds no number of 0 or more."""
    try:
        with open(os.path.join(work, ".workbench-local", "costs", sid + ".json"), encoding="utf-8") as f:
            value = json.load(f).get("total_usd")
    except (OSError, ValueError, AttributeError):
        return None
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0 else None


def _run_round(rid, arm, fx, n, outdir, stage, root, work, home, base):
    sid = str(uuid.uuid4())
    log = os.path.join(outdir, "logs", rid + ".jsonl")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    extra = {"budget": call_budget(fx), "allowed": allowed_for(outdir, fx)}
    if FIXED_WORK or fx in SL_FIXTURES or fx in HARD_FIXTURES or is_v2(fx):
        extra["tmpdir"] = layout(root)[2]
    if fx in NC_FIXTURES or is_v2(fx):
        extra.update(disallowed=disallowed_for(outdir, fx), strict_mcp=True, env_drop=True)
    hard = fx in HARD_FIXTURES
    followups, snaps = [], {}
    if is_v2(fx):
        remote = os.path.join(root, "remote.git")
        results, status, stopped, calls, followups = converse_v2(
            fx, work, remote,
            lambda text, resume, n: claude(dict({"prompt": text, "uuid": sid, "resume": resume, "call_no": n}, **extra),
                                           work, home, arm, log),
            lambda n: snaps.__setitem__(n, refs_snapshot(work, remote)))
    else:
        results, status, stopped, calls = converse(
            fx, work, base,
            lambda text, resume: claude(dict({"prompt": text, "uuid": sid, "resume": resume}, **extra), work, home, arm, log),
            **({"reviews": lambda: review_count(home)} if hard else {}))
    files = sorted(glob.glob(os.path.join(home, ".claude", "projects", "*", "*.jsonl")))
    usage, cost, unknown, dur, subs, sha, ok = summed_usage(files)
    facts = {"main_messages": 0, "first_prompt_tokens": 0, "first_input": 0, "first_cache_read": 0,
             "first_cache_write_5m": 0, "first_cache_write_1h": 0, "orchestrator_load_chars": 0, "orchestrator_load_kind": None,
             "orchestrator_loaded": False, "orchestrator_first": False,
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
    sub_cost, sub_usage, sub_tokens = None, {}, 0
    for f in sorted(glob.glob(os.path.join(home, ".claude", "projects", "*", "*", "subagents", "*.jsonl"))):
        r = sh([sys.executable, USAGE, "--session", f])
        if r.returncode != 0:
            ok = False
            continue
        u = json.loads(r.stdout)
        sub_cost = (sub_cost or 0.0) + u["cost_usd"]
        for m, d in u["usage"].items():
            sub_usage[m] = sub_usage.get(m, 0) + d.get("output", 0)
            sub_tokens += sum(d.get(k, 0) for k in ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h"))
    sub_model = max(sub_usage, key=lambda m: sub_usage[m]) if sub_usage else None
    if not ok or not files:
        status = "error"
    judged, v2fields = {}, {}
    if is_v2(fx):
        status, got = score_v2(fx, rid, root, outdir, work, base, os.path.join(root, "remote.git"), results, followups, snaps, status)
        sc = {k: got.pop(k) for k in ("hidden_passed", "hidden_total", "files_outside_scope")}
        judged = {k: got.pop(k) for k in ("judge_passed", "judge_total", "judge_flips", "judge_cost_usd")}
        v2fields = dict(got, calls=calls)
    elif fx in NC_FIXTURES:
        score = module("eff_score", SCORE)
        scope = expected(fx)["scope"]
        outside = [p for p in score.changed(work, base) if not score.in_scope(p, scope)]
        sc = {"hidden_passed": 0, "hidden_total": 0, "files_outside_scope": len(outside)}
        total = len(module("eff_judge", JUDGE).load_points(fixture_dir(fx)))
        reply = redact_account(next((j["result"] for j in reversed(results) if isinstance(j.get("result"), str)), ""), home)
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
    synced = synced_skills(home)  # the names of the account's skills stay out of the result line: a hash and a count
    line = {"pilot": 3 if is_v2(fx) else 2, "stage": stage, "label": LABEL or "stage1", "commit": COMMIT, "fixture": fx, "arm": arm, "round": n,
            "date": datetime.date.today().isoformat(), "adapter": "claude-code",
            "adapter_version": version[0] if version else "unknown", "session_model": model, "requested_model": MODEL,
            "usage": usage,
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
            "listing_budget": LISTING_BUDGET, "workbench_listed": listed, "descriptions_listed": described,
            "synced_skills_sha256": synced_hash(synced), "synced_skills_count": len(synced),
            "first_input": facts["first_input"], "first_cache_read": facts["first_cache_read"],
            "first_cache_write_5m": facts["first_cache_write_5m"], "first_cache_write_1h": facts["first_cache_write_1h"],
            "subagent_tokens": sub_tokens, "orchestrator_load_chars": facts["orchestrator_load_chars"],
            "orchestrator_load_kind": facts.get("orchestrator_load_kind"),
            "cost_file_usd": cost_file_usd(work, sid), "fixed_work": bool(FIXED_WORK), "build_args": list(BUILD_ARGS),
            "passed_env": list(PASS_ENV)}
    if hard:
        line["process_events"] = facts["process_events"]
    line.update(judged)
    line.update(v2fields)
    with LOCK:
        r = sh([sys.executable, ROUNDS, "append", "--line", json.dumps(line), "--file", os.path.join(outdir, "rounds.jsonl")])
        open(os.path.join(outdir, "progress.txt"), "a").write(f"{rid} {status} {sc.get('hidden_passed')}/{sc.get('hidden_total')} ${cost:.3f} append_rc={r.returncode} {r.stderr[:200]}\n")
        STATE["errors_in_a_row"] = STATE["errors_in_a_row"] + 1 if status == "error" else 0
        if status == "incomplete" or STATE["errors_in_a_row"] >= 2 or r.returncode != 0:  # a refused line: the cap would go blind
            STOP.set()
    return rid, status, r.returncode == 0


def model_family(model):
    """haiku, sonnet, deepseek or other, from the model id."""
    m = model.lower()
    return next((f for f in ("haiku", "sonnet", "deepseek") if f in m), "other")


def default_rounds(model):
    """The rounds of a model (design 4.8): Haiku 1 to 5; Sonnet 1 to 3 (4 and 5 only on split fixtures, --extend-split);
    DeepSeek 1 to 3 once the runner has a non-Claude adapter; any other model 1 to 3."""
    return ["1", "2", "3", "4", "5"] if model_family(model) == "haiku" else ["1", "2", "3"]


def main():
    global ALLOWED, WB_ROOT, PLUGIN_DIR, COMMIT, MODEL, LISTING_BUDGET, LABEL, FIXED_WORK, BUILD_ARGS, GIT_DATE
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="a folder outside every checkout")
    ap.add_argument("--arms", default="A,E"); ap.add_argument("--fixtures", default="f1,f2,f3")
    ap.add_argument("--rounds", default=None, help="default by model: Haiku 1,2,3,4,5; any other 1,2,3")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--extend-split", action="store_true",
                    help="Sonnet: run rounds 4 and 5 of the fixtures whose three rounds in --out are split (rounds.py split)")
    ap.add_argument("--seed", type=int, default=20261204); ap.add_argument("--stage", type=int, default=1)
    ap.add_argument("--cap-usd", type=float, default=15.0)
    ap.add_argument("--model", default=DEFAULT_MODEL,
                    help="model of the main session, both arms, every call (the reviewer subagent's model is the adapter's)")
    ap.add_argument("--label", default=None,
                    help="stage 2: a word (^[a-z0-9][a-z0-9-]{0,23}$) that heads every round id and is written on every line "
                         "as `label`; required from --stage 2")
    ap.add_argument("--plugin-ref", default=None,
                    help="stage 2: the git ref of this repository that arm E's private copy is made from (default: HEAD); "
                         "the line's `commit` is that ref's id; required from --stage 2 when E runs")
    ap.add_argument("--build-arg", default=None, metavar="ARGS",
                    help='words appended to the private copy\'s build.py --pack default call, split like a shell line; give it '
                         'once, with `=` (--build-arg="--listing short"); each option must be named in the copy\'s build.py --help; '
                         'written on the line as `build_args`')
    ap.add_argument("--fixed-work", default=None, metavar="DIR",
                    help="every round uses DIR/proj as the session folder, DIR/home as HOME and DIR/tmp as TMPDIR; DIR is an "
                         "absolute path of at least 3 components, outside every git checkout and the temporary folders, "
                         "needs --jobs 1, and holds a marker file; the three folders are moved under <out>/work/<round id>/ "
                         "after each round")
    ap.add_argument("--order", choices=("grouped", "shuffled"), default=None,
                    help="grouped (default from --stage 2): arms in the order given, then fixtures, then rounds ascending; "
                         "shuffled (default at stage 1): the seed's shuffle")
    ap.add_argument("--pass-env", action="append", default=[], metavar="NAME",
                    help="copy the variable NAME from the environment into every call; repeatable; only CLAUDE_CODE_OAUTH_TOKEN, "
                         "ANTHROPIC_BASE_URL, ANTHROPIC_AUTH_TOKEN and CLAUDE_CODE_*_TOKEN; a value naming openrouter is refused; "
                         "the sorted names (never the values) are written on every line as `passed_env`")
    ap.add_argument("--dry-run-setup", action="store_true",
                    help="only build the round folders, print their paths as JSON, and exit without calling claude")
    a = ap.parse_args()
    if a.fixtures == "v":
        a.fixtures = ",".join(V2_FIXTURES)
    arms, fixtures = list(dict.fromkeys(a.arms.split(","))), list(dict.fromkeys(a.fixtures.split(",")))
    rounds = list(dict.fromkeys(a.rounds.split(","))) if a.rounds else default_rounds(a.model)

    def refuse(message):
        print("refused: " + message, file=sys.stderr)
        sys.exit(2)

    if not all(x in ("A", "E") for x in arms):
        refuse("an arm must be A or E")
    if not all(x in FIXTURE_IDS for x in fixtures):
        refuse("a fixture must be one of f1 to f10, f12 to f16, f17 to f19, v01 to v24 (or `v` for all of them)")
    if not all(x in ("1", "2", "3", "4", "5") for x in rounds):
        refuse("a round must be 1 to 5")
    if model_family(a.model) == "deepseek":
        refuse("DeepSeek needs a non-Claude adapter, which this runner does not have (design 4.8)")
    if a.extend_split and model_family(a.model) != "sonnet":
        refuse("--extend-split is for a Sonnet run")
    if a.extend_split and a.stage >= 2:
        refuse("--extend-split is not for stage 2: extend an item to 5 rounds by --rounds, and extend base on the same fixture")
    if not 1 <= a.stage <= 9:
        refuse("--stage must be 1 to 9")
    if a.label is not None and not LABEL_RE.match(a.label):
        refuse("--label must match ^[a-z0-9][a-z0-9-]{0,23}$")
    if a.stage >= 2 and a.label is None:
        refuse("--label is required from --stage 2")
    if a.stage >= 2 and "E" in arms and a.plugin_ref is None:
        refuse("--plugin-ref is required from --stage 2 when arm E runs")
    build_args = []
    if a.build_arg is not None:
        try:
            build_args = shlex.split(a.build_arg)
        except ValueError as e:
            refuse(f"--build-arg is not a shell line: {e}")
        if not build_args or not all(BUILD_WORD_RE.match(w) for w in build_args):
            refuse("--build-arg must hold words made of letters, digits, . _ / : @ + - (after optional dashes)")
        if "E" not in arms:
            refuse("--build-arg needs arm E (it goes to the private copy's build.py)")
    if a.plugin_ref is not None and resolve_ref(a.plugin_ref) is None:
        refuse(f"--plugin-ref {a.plugin_ref} does not resolve to a commit of {REPO}")
    if a.fixed_work is not None:
        why = check_fixed_work(a.fixed_work, a.jobs)
        if why:
            refuse(why)
        fw, op = os.path.realpath(a.fixed_work), os.path.realpath(a.out)
        if fw == op or fw.startswith(op + os.sep) or op.startswith(fw + os.sep):
            refuse("--fixed-work and --out must not contain one another")
    order = a.order or ("grouped" if a.stage >= 2 else "shuffled")
    passed = sorted(set(a.pass_env))
    problem = pass_env_problem(passed)
    if problem:
        refuse(problem)
    if refused_env(passed=passed):
        refuse(", ".join(refused_env(passed=passed)) + " is set; the run uses the account's claude login, in the default configuration folder")
    spec = importlib.util.spec_from_file_location("eff_pilot_usage", USAGE)
    usage_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(usage_mod)
    if usage_mod.price_of(usage_mod.load_prices(open(PRICES, "rb").read()), a.model) is None:
        refuse(f"--model {a.model} has no price in runtime/prices.json; the run could not be costed")
    try:
        lines = [json.loads(l) for l in open(os.path.join(a.out, "rounds.jsonl")) if l.strip()]
    except (OSError, ValueError, AttributeError):
        lines = []
    other = sorted({str(m) for m in (line_model(l, a.model) for l in lines) if m not in (None, a.model)})
    if other:
        refuse(f"{a.out}/rounds.jsonl already holds rounds of {', '.join(other)}; one --out folder holds one model, use another folder")
    if a.dry_run_setup and os.path.exists(os.path.join(a.out, "rounds.jsonl")):
        refuse(f"--dry-run-setup refused: {a.out}/rounds.jsonl exists (the set-up would delete the folders of its rounds)")
    MODEL = a.model
    parent = os.path.dirname(os.path.abspath(a.out))
    while parent and not os.path.isdir(parent):
        parent = os.path.dirname(parent)
    g = sh(["git", "-C", parent, "rev-parse", "--show-toplevel"])
    if g.returncode == 0:
        refuse(f"--out {a.out} is inside a git checkout ({g.stdout.strip()}); give a folder outside it")
    os.makedirs(a.out, exist_ok=True)
    LABEL, BUILD_ARGS, PASS_ENV[:] = a.label, build_args, passed
    FIXED_WORK = os.path.realpath(a.fixed_work) if a.fixed_work else None
    GIT_DATE = STAGE_DATE if a.stage >= 2 else None
    ALLOWED = allowed_tools(a.out)
    ref = resolve_ref(a.plugin_ref) if a.plugin_ref else "HEAD"
    COMMIT = sh(["git", "-C", REPO, "rev-parse", "--short=12", ref + "^{commit}"]).stdout.strip()
    if a.label:  # a label is one run: its lines must all come from one commit and one build
        for l in lines:
            if (l.get("stage") == a.stage and l.get("label", "stage1") == a.label
                    and (l.get("commit") != COMMIT or l.get("build_args", []) != build_args
                         or l.get("passed_env", []) != passed)):
                refuse(f"the label {a.label!r} already has lines with commit {l.get('commit')}, build_args "
                       f"{l.get('build_args', [])} and passed_env {l.get('passed_env', [])}; this run is {COMMIT}, {build_args} "
                       f"and {passed}: use another label")
    budget_script = LISTING_BUDGET_SCRIPT
    if "E" in arms:
        try:
            WB_ROOT, PLUGIN_DIR = build_private_workbench(a.out, ref, build_args)
        except ValueError as e:
            refuse(str(e))
        except RuntimeError as e:
            print(f"refused: {e}", file=sys.stderr)
            sys.exit(1)
        budget_script = os.path.join(WB_ROOT, "adapters/claude-code/listing_budget.py")  # E: the copy's own
    LISTING_BUDGET = compute_listing_budget(budget_script)
    if LISTING_BUDGET is None:
        refuse("listing_budget.py compute --pack default printed no budget; the run needs it for every round")
    done = set() if a.dry_run_setup else done_cells(a.out, a.stage, a.label)
    if a.extend_split:
        fixtures = load_rounds().split_fixtures(load_rounds().read(os.path.join(a.out, "rounds.jsonl"))[0], a.stage)
        rounds = ["4", "5"]
        if not fixtures:
            print("no split fixture: nothing to extend", file=sys.stderr)
            return
    todo = cells(arms, fixtures, [int(x) for x in rounds], a.seed, done, order)
    if a.dry_run_setup:
        folders = {}
        for arm, f, n in todo:
            rid = rid_of(arm, f, n)
            root = os.path.join(a.out, "work", rid)
            shutil.rmtree(root, ignore_errors=True)
            reset_fixed()
            try:
                w, h, b = (setup_round_v2 if is_v2(f) else setup_round)(root, f, arm)
            except RuntimeError as e:
                print(f"{rid}: setup failed: {e}", file=sys.stderr)
                finish_fixed(root)
                sys.exit(1)
            finish_fixed(root)
            if FIXED_WORK:  # the three folders now live under the round's folder
                w, h = (os.path.join(root, d) for d in ("proj", "home"))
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
