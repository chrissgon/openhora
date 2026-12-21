#!/usr/bin/env python3
"""Routing runs of the EFF measurement (EFF minimal, issue #1126, item 2): does a change move any route?

Usage:
  python3 evals/pilots/eff/route_runs.py run --label <word> --plugin-ref <ref> [--build-arg="<args>"] \
      --prompts evals/pilots/eff/routes/prompts.json --model claude-sonnet-5-5 --fixed-work <abs dir> --out <abs dir> \
      --cap-usd <n> [--max-calls <n>] [--timeout-seconds <n>]
  python3 evals/pilots/eff/route_runs.py compare --file <out>/routes.jsonl --base-labels <b1>,<b2> --label <item>

`run` builds the private copy of --plugin-ref as run_round.py does (it imports that module and reuses its functions), then
runs each prompt of --prompts once, one at a time: it re-creates <fixed-work>/proj as a git repository with README.md and the
project block (the copy's init_project.py), commits it with the fixed date of stage 2, and makes ONE `claude -p` call with
the copy's plugin, reading tools and the two workbench scripts the orchestrator runs (frontmatter.py, gate.py). It appends
one line to <out>/routes.jsonl and writes the reply to <out>/routes/<label>-<prompt id>.md; the line holds no reply text.
Spending limits, all checked before each call: --cap-usd (the sum of cost_usd already in <out>/routes.jsonl, a line with no
cost counting as 1 USD, plus 1 USD for the call about to start, the per-call limit, must stay within it), --max-calls (calls of this invocation; default: the
number of prompts), a timeout per call, and --max-budget-usd 1 on each call. There is no retry: a prompt whose line already
counts for the label (status ok or over_budget) is skipped on a resume, and a failed one gets a line with its status and is
tried again only by a later invocation. Only the Claude login of the account is used: a call inherits only PATH, LANG, LC_*,
USER, LOGNAME, SHELL and TERM (run_round.child_env), and the run is refused when CLAUDE_CONFIG_DIR, ANTHROPIC_BASE_URL,
ANTHROPIC_AUTH_TOKEN, ANTHROPIC_API_KEY, CLAUDE_CODE_USE_BEDROCK or CLAUDE_CODE_USE_VERTEX is set. The fixed-work marker is
locked for the whole run (a second run refuses), each call's transcript is moved to <out>/transcripts/ (never committed),
and <fixed-work>/home is deleted at the end. --pass-env NAME (repeatable) copies an allowed auth variable into each call
(CLAUDE_CODE_OAUTH_TOKEN, ANTHROPIC_BASE_URL, ANTHROPIC_AUTH_TOKEN, CLAUDE_CODE_*_TOKEN; never ANTHROPIC_API_KEY; a value
naming openrouter is refused); the sorted names, never the values, are written on each line as passed_env, a label
refuses to resume with other names, and `compare` refuses labels that differ in them. --out must be new, empty or hold routes.jsonl or its marker.
`compare` reads counted lines only. A route is its name and its status (ready or pending); a change is a different name or
status, and a null route equals a null route. It prints JSON: base_changes (the number of prompts that changed between the
two base labels), item_changes (the same for the item against each base), keep (mean of item_changes at most base_changes),
the ids that changed per pair and each prompt's status per label. It refuses (exit 2) when a label lacks a counted line for a
prompt, when a base label listed one skill or fewer, when the item did not list exactly one, when the CLI version differs
between labels, or when the base labels differ in commit or build_args.

Exit codes of `run`: 0 every prompt counted; 1 a set-up or build failed, or a call is not counted (status other than ok or
over_budget); 2 refused; 3 a limit (--cap-usd or --max-calls) stopped the run with prompts left and no call failed. Needs the `claude` CLI logged in; standard library only.
"""
import argparse, datetime, fcntl, importlib.util, json, os, re, shutil, subprocess, sys, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
FIXED_SENTENCE = "Which skill would take this? Do not start anything yet."
ROUTE_RE = re.compile(r"^[\s>*_#-]*Route[*_]*:[*_]*\s*`?(?:[A-Za-z0-9_-]+:)?([a-z0-9-]+|none)\b`?"
                      r"(?:\s*\([^,()]*,\s*(ready|pending)\s*\))?")
OUT_MARKER = ".eff-routes-out"
README_TEXT = "# Tool shed\n\nA small library for a tool-lending club.\n"
PER_CALL_USD = 1.0
DEFAULT_TIMEOUT = 300
COUNTED = ("ok", "over_budget")
_RR = None
_LOCK = None


def rr():
    """The run_round module, loaded once from this folder."""
    global _RR
    if _RR is None:
        spec = importlib.util.spec_from_file_location("eff_route_run_round", os.path.join(HERE, "run_round.py"))
        _RR = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_RR)
    return _RR


def parse_route(text):
    """(route, status) of a reply: groups 1 and 2 of the first line that matches ROUTE_RE; (None, None) when no line does.
    The status is `ready`, `pending` or None (the block gave none)."""
    if not isinstance(text, str):
        return None, None
    for line in text.splitlines():
        m = ROUTE_RE.match(line)
        if m:
            return m.group(1), m.group(2)
    return None, None


def route_of(text):
    """The route name of a reply, else None."""
    return parse_route(text)[0]


def read_lines(path):
    """The JSON object lines of a routes file (none when it does not exist)."""
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return []
    out = []
    for raw in text.splitlines():
        try:
            d = json.loads(raw)
        except ValueError:
            continue
        if isinstance(d, dict):
            out.append(d)
    return out


def counted_ids(lines, label):
    """The prompt ids with a counted line (status ok or over_budget) for the label."""
    return {l.get("prompt_id") for l in lines if l.get("label") == label and l.get("status") in COUNTED}


def check_not_counted(lines, label, prompt_id):
    """Raise ValueError when the prompt id is already counted for the label (one call per prompt per label)."""
    if prompt_id in counted_ids(lines, label):
        raise ValueError(f"prompt {prompt_id} is already counted for the label {label!r}")


def load_prompts(path):
    data = json.load(open(path, encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("the prompts file must be a non-empty list")
    ids = [p.get("id") for p in data if isinstance(p, dict)]
    if len(ids) != len(data) or len(set(ids)) != len(ids) or not all(isinstance(i, str) and i for i in ids):
        raise ValueError("every prompt needs a unique string id")
    for p in data:
        if not isinstance(p.get("text"), str) or not p["text"].endswith(FIXED_SENTENCE):
            raise ValueError(f"prompt {p['id']}: the text must end with {FIXED_SENTENCE!r}")
    return data


def allowed_tools(out):
    """Read, Glob and Grep scoped to the copied workbench (the project folder needs no rule), and frontmatter.py of
    core-orchestrator (wb_entries spellings). gate.py is not allowed: a route-only reply never runs it."""
    run = rr()
    wb = os.path.join(os.path.abspath(out), "workbench")
    entries = []
    for tool in ("Read", "Glob", "Grep"):
        entries += [f"{tool}({wb}/**)", f"{tool}(/{wb}/**)"]  # two forms, as run_round.allowed_tools does
    entries += run.wb_entries(wb, "skills/core-orchestrator/scripts/frontmatter.py", "core-orchestrator")
    return ",".join(entries)


def spent_usd(lines):
    """The USD spent so far; a line with no cost counts as the per-call limit, so the cap never fails open."""
    return sum(l["cost_usd"] if isinstance(l.get("cost_usd"), (int, float)) else PER_CALL_USD for l in lines)


def setup_project(wb_root, proj):
    """Re-create proj as a git repository: README.md, the project block, one baseline commit with the fixed date."""
    run = rr()
    os.makedirs(proj)
    open(os.path.join(proj, "README.md"), "w", encoding="utf-8").write(README_TEXT)
    r = run.sh([sys.executable, os.path.join(wb_root, "skills/core-project-init/scripts/init_project.py"), "--root", proj,
                "--apply", "--autonomy", "end", "--docs", "all", "--name", "project"])
    if r.returncode != 0:
        raise RuntimeError(f"init_project.py exited {r.returncode}: {(r.stderr or r.stdout)[-300:]}")
    run.sh(["git", "init", "-q"], cwd=proj)
    run.sh(["git", "add", "-A"], cwd=proj)
    run.baseline_commit(["git", "-c", "user.email=dev@example.invalid", "-c", "user.name=dev"], proj)


def one_call(prompt, a, wb_root, plugin_dir, listing_budget, allowed):
    """The one `claude -p` call of a prompt. Returns (rc, json, timed_out, home)."""
    run = rr()
    proj, home, tmp = (os.path.join(run.FIXED_WORK, d) for d in ("proj", "home", "tmp"))
    env = run.child_env(home, TMPDIR=tmp, WORKBENCH_ROOT=wb_root, **({run.BUDGET_VAR: str(listing_budget)} if listing_budget is not None else {}))
    cmd = ["claude", "-p", prompt["text"], "--model", a.model, "--output-format", "json",
           "--permission-mode", "acceptEdits", "--allowedTools", allowed, "--strict-mcp-config",
           "--max-budget-usd", str(int(PER_CALL_USD)), "--session-id", str(uuid.uuid4()), "--plugin-dir", plugin_dir]
    try:
        r = subprocess.run(cmd, cwd=proj, env=env, capture_output=True, text=True, timeout=a.timeout_seconds)
        rc, out, timed_out = r.returncode, r.stdout, False
    except subprocess.TimeoutExpired as e:
        rc, out, timed_out = -1, (e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")), True
    try:
        j = json.loads(out)
    except ValueError:
        j = {}
    return rc, (j if isinstance(j, dict) else {}), timed_out, home


def run_prompt(prompt, a, ctx):
    """Set up, call once, measure and append one line. Returns the line."""
    import glob
    run = rr()
    run.reset_fixed()
    for d in ("home", "tmp"):
        os.makedirs(os.path.join(run.FIXED_WORK, d))
    setup_project(ctx["wb_root"], os.path.join(run.FIXED_WORK, "proj"))
    rc, j, timed_out, home = one_call(prompt, a, ctx["wb_root"], ctx["plugin_dir"], ctx["budget"], ctx["allowed"])
    status = run.classify(rc, j, timed_out)
    files = sorted(glob.glob(os.path.join(home, ".claude", "projects", "*", "*.jsonl")))
    cost = None
    if files:
        usage, cost, unknown, dur, subs, sha, ok = run.summed_usage(files)
        if not ok:
            status = "error"
        if not cost and isinstance(j.get("total_cost_usd"), (int, float)):
            cost = j["total_cost_usd"]  # the transcript gave no cost: the CLI's own total, so the cap still counts it
    elif status == "ok":
        status = "error"
    if cost is None and isinstance(j.get("total_cost_usd"), (int, float)):
        cost = j["total_cost_usd"]
    reply = run.redact_account(j.get("result") if isinstance(j.get("result"), str) else "", home)
    os.makedirs(os.path.join(a.out, "routes"), exist_ok=True)
    open(os.path.join(a.out, "routes", f"{a.label}-{prompt['id']}.md"), "w", encoding="utf-8").write(reply)
    version = run.sh(["claude", "--version"]).stdout.split()
    route, route_status = parse_route(reply)
    listed = run.listing_counts(files)[0]
    installed = set(os.listdir(os.path.join(ctx["wb_root"], "skills")))
    loaded = [n for n in run.skills_of(files) if n in installed]  # an account skill's name never reaches a line
    line = {"label": a.label, "prompt_id": prompt["id"], "route": route, "route_status": route_status,
            "skills_loaded": loaded, "listed": listed, "cost_usd": cost, "denials": run.denials_of([j]), "status": status,
            "commit": ctx["commit"], "build_args": ctx["build_args"], "passed_env": list(run.PASS_ENV), "adapter_version": version[0] if version else "unknown",
            "requested_model": a.model, "synced_skills_sha256": run.synced_hash(run.synced_skills(home)),
            "date": datetime.date.today().isoformat()}
    tdir = os.path.join(a.out, "transcripts")  # never committed: --out is outside every checkout
    os.makedirs(tdir, exist_ok=True)
    for n, f in enumerate(files):
        shutil.move(f, os.path.join(tdir, f"{a.label}-{prompt['id']}-{n}.jsonl"))
    with open(os.path.join(a.out, "routes.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(line, sort_keys=True) + "\n")
    return line


def nearest_existing(path):
    while path and not os.path.isdir(path):
        path = os.path.dirname(path)
    return path


def cmd_run(a):
    import shlex
    run = rr()

    def refuse(message):
        print("refused: " + message, file=sys.stderr)
        sys.exit(2)

    if not run.LABEL_RE.match(a.label or ""):
        refuse("--label must match ^[a-z0-9][a-z0-9-]{0,23}$")
    if a.cap_usd <= 0 or a.timeout_seconds <= 0:
        refuse("--cap-usd and --timeout-seconds must be positive")
    passed = sorted(set(a.pass_env))
    problem = run.pass_env_problem(passed)
    if problem:
        refuse(problem)
    if run.refused_env(passed=passed):
        refuse(", ".join(run.refused_env(passed=passed)) + " is set; the run uses the account's claude login, in the default configuration folder")
    try:
        prompts = load_prompts(a.prompts)
    except (OSError, ValueError) as e:
        refuse(f"--prompts: {e}")
    build_args = []
    if a.build_arg is not None:
        try:
            build_args = shlex.split(a.build_arg)
        except ValueError as e:
            refuse(f"--build-arg is not a shell line: {e}")
        if not build_args or not all(run.BUILD_WORD_RE.match(w) for w in build_args):
            refuse("--build-arg must hold words made of letters, digits, . _ / : @ + - (after optional dashes)")
    if run.resolve_ref(a.plugin_ref) is None:
        refuse(f"--plugin-ref {a.plugin_ref} does not resolve to a commit of {run.REPO}")
    spec = importlib.util.spec_from_file_location("eff_route_usage", run.USAGE)
    usage_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(usage_mod)
    if usage_mod.price_of(usage_mod.load_prices(open(run.PRICES, "rb").read()), a.model) is None:
        refuse(f"--model {a.model} has no price in runtime/prices.json; the run could not be costed")
    why = run.check_fixed_work(a.fixed_work, 1)
    if why:
        refuse(why)
    fw, op = os.path.realpath(a.fixed_work), os.path.realpath(a.out)
    if fw == op or fw.startswith(op + os.sep) or op.startswith(fw + os.sep):
        refuse("--fixed-work and --out must not contain one another")
    g = run.sh(["git", "-C", nearest_existing(op), "rev-parse", "--show-toplevel"])
    if g.returncode == 0:
        refuse(f"--out {a.out} is inside a git checkout ({g.stdout.strip()}); give a folder outside it")
    if os.path.isdir(op) and os.listdir(op) and not (os.path.isfile(os.path.join(op, "routes.jsonl"))
                                                     or os.path.isfile(os.path.join(op, OUT_MARKER))):
        refuse(f"--out {a.out} is not empty and holds no routes.jsonl or {OUT_MARKER}; it is not a folder of this tool")
    global _LOCK
    lock = open(os.path.join(fw, run.FIXED_MARKER), "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)  # held for the whole run, released by main() whatever the exit
    except OSError:
        lock.close()
        refuse("another run holds the lock of --fixed-work")
    _LOCK = lock
    os.makedirs(a.out, exist_ok=True)
    open(os.path.join(op, OUT_MARKER), "a").close()
    path = os.path.join(a.out, "routes.jsonl")
    lines = read_lines(path)
    other = sorted({l["requested_model"] for l in lines if l.get("requested_model") not in (None, a.model)})
    if other:
        refuse(f"{path} holds lines of {', '.join(other)}; one --out folder holds one model")
    ref_commit = run.sh(["git", "-C", run.REPO, "rev-parse", "--short=12", a.plugin_ref + "^{commit}"]).stdout.strip()
    for l in lines:
        if l.get("label") == a.label and (l.get("commit") != ref_commit or l.get("build_args", []) != build_args
                                          or l.get("passed_env", []) != passed):
            refuse(f"the label {a.label!r} already has lines with commit {l.get('commit')}, build_args "
                   f"{l.get('build_args', [])} and passed_env {l.get('passed_env', [])}; this run is {ref_commit}, "
                   f"{build_args} and {passed}: use another label")
    todo = [p for p in prompts if p["id"] not in counted_ids(lines, a.label)]
    max_calls = a.max_calls if a.max_calls is not None else len(prompts)
    if max_calls < 1:
        refuse("--max-calls must be at least 1")
    run.MODEL, run.LABEL, run.BUILD_ARGS, run.PASS_ENV[:] = a.model, a.label, build_args, passed
    run.FIXED_WORK, run.GIT_DATE = fw, run.STAGE_DATE
    try:
        wb_root, plugin_dir = run.build_private_workbench(a.out, a.plugin_ref, build_args)
    except ValueError as e:
        refuse(str(e))
    except RuntimeError as e:
        print(f"refused: {e}", file=sys.stderr)
        sys.exit(1)
    run.WB_ROOT, run.PLUGIN_DIR = wb_root, plugin_dir
    budget = run.compute_listing_budget(os.path.join(wb_root, "adapters/claude-code/listing_budget.py"))
    if budget is None:
        refuse("listing_budget.py compute --pack default printed no budget")
    ctx = {"wb_root": wb_root, "plugin_dir": plugin_dir, "budget": budget, "allowed": allowed_tools(a.out),
           "commit": ref_commit, "build_args": build_args}
    calls = failed = 0
    stopped = False
    code = None
    try:
        for p in todo:
            lines = read_lines(path)
            check_not_counted(lines, a.label, p["id"])
            if calls >= max_calls:
                print(f"stopped: --max-calls {max_calls} reached", file=sys.stderr)
                stopped = True
                break
            if spent_usd(lines) + PER_CALL_USD > a.cap_usd:
                print(f"stopped: spent {spent_usd(lines):.2f} USD plus {PER_CALL_USD:.0f} for one call would pass --cap-usd {a.cap_usd}",
                      file=sys.stderr)
                stopped = True
                break
            try:
                line = run_prompt(p, a, ctx)
            except RuntimeError as e:
                print(f"{p['id']}: setup failed: {e}; no line appended", file=sys.stderr, flush=True)
                code = 1
                break
            calls += 1
            print(p["id"], line["status"], line["route"], line["route_status"], flush=True)
            if line["status"] not in COUNTED:
                failed += 1
    finally:
        shutil.rmtree(os.path.join(fw, "home"), ignore_errors=True)  # the account's login files stay no longer than the run
    sys.exit(code if code is not None else 1 if failed else 3 if stopped else 0)


def last_lines(lines, label):
    """{prompt id: line} of the counted lines of a label, the last of each prompt winning."""
    out = {}
    for l in lines:
        if l.get("label") == label and l.get("status") in COUNTED and isinstance(l.get("prompt_id"), str):
            out[l["prompt_id"]] = l
    return out


def key_of(line):
    """What a route is: its name and its status; a null route has neither."""
    return (line.get("route"), line.get("route_status")) if line.get("route") is not None else (None, None)


def changes(x, y, ids):
    """The ids whose (route, status) differs between two {id: line} maps."""
    return [i for i in ids if key_of(x[i]) != key_of(y[i])]


def compare(lines, base_labels, item):
    b1, b2 = base_labels
    maps = {l: last_lines(lines, l) for l in (b1, b2, item)}
    empty = [l for l, m in maps.items() if not m]
    if empty:
        raise ValueError("no counted line for the label " + ", ".join(empty))
    ids = sorted({i for m in maps.values() for i in m})
    missing = {l: [i for i in ids if i not in m] for l, m in maps.items() if len(m) < len(ids)}
    if missing:
        raise ValueError("a label lacks a counted line: " + json.dumps(missing, sort_keys=True))

    def values(label, field):
        return {json.dumps(l.get(field), sort_keys=True) for l in maps[label].values()}

    for base in (b1, b2):
        if any(not isinstance(l.get("listed"), int) or l["listed"] <= 1 for l in maps[base].values()):
            raise ValueError(f"the base label {base} must list more than one skill on every line (full listing)")
    if any(l.get("listed") != 1 for l in maps[item].values()):
        raise ValueError(f"the item label {item} must list exactly one skill on every line (short listing)")
    versions = set().union(*(values(l, "adapter_version") for l in maps))
    if len(versions) != 1:
        raise ValueError("the labels ran on different CLI versions: " + ", ".join(sorted(versions)))
    for field in ("commit", "build_args"):
        if values(b1, field) != values(b2, field) or len(values(b1, field)) != 1:
            raise ValueError(f"the base labels differ in {field}")
    passed = {json.dumps(l.get("passed_env", []), sort_keys=True) for m in maps.values() for l in m.values()}
    if len(passed) != 1:
        raise ValueError("the labels differ in passed_env (the same --pass-env for every label): " + ", ".join(sorted(passed)))
    base = changes(maps[b1], maps[b2], ids)
    item_pairs = [changes(maps[item], maps[b1], ids), changes(maps[item], maps[b2], ids)]
    mean = sum(len(c) for c in item_pairs) / 2
    return {"base_labels": [b1, b2], "label": item, "prompts": len(ids),
            "base_changes": len(base), "item_changes": [len(c) for c in item_pairs],
            "keep": mean <= len(base),
            "changed": {f"{b1}~{b2}": base, f"{item}~{b1}": item_pairs[0], f"{item}~{b2}": item_pairs[1]},
            "statuses": {i: {l: {"route": maps[l][i].get("route"), "route_status": maps[l][i].get("route_status"),
                                 "status": maps[l][i]["status"]} for l in maps} for i in ids}}


def cmd_compare(a):
    labels = a.base_labels.split(",")
    if len(labels) != 2 or labels[0] == labels[1] or a.label in labels or not all(labels):
        print("refused: --base-labels needs two different labels, and --label a third", file=sys.stderr)
        sys.exit(2)
    try:
        result = compare(read_lines(a.file), labels, a.label)
    except ValueError as e:
        print(f"refused: {e}", file=sys.stderr)
        sys.exit(2)
    print(json.dumps(result, indent=1, sort_keys=True))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Routing runs of the EFF measurement (see the module docstring).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="one claude call per prompt, appended to <out>/routes.jsonl")
    r.add_argument("--label", required=True); r.add_argument("--plugin-ref", required=True)
    r.add_argument("--build-arg", default=None, metavar="ARGS")
    r.add_argument("--prompts", required=True); r.add_argument("--model", required=True)
    r.add_argument("--fixed-work", required=True); r.add_argument("--out", required=True)
    r.add_argument("--cap-usd", type=float, required=True)
    r.add_argument("--max-calls", type=int, default=None, help="default: the number of prompts")
    r.add_argument("--pass-env", action="append", default=[], metavar="NAME",
                   help="copy the variable NAME into every call (see run_round.py --help); the names are written as passed_env")
    r.add_argument("--timeout-seconds", type=int, default=DEFAULT_TIMEOUT)
    c = sub.add_parser("compare", help="the routes of an item against two base labels")
    c.add_argument("--file", required=True); c.add_argument("--base-labels", required=True); c.add_argument("--label", required=True)
    a = ap.parse_args(argv)
    global _LOCK
    try:
        return cmd_run(a) if a.cmd == "run" else cmd_compare(a)
    finally:
        if _LOCK is not None:
            _LOCK.close()  # closing the file releases its flock
            _LOCK = None


if __name__ == "__main__":
    main()
