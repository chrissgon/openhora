#!/usr/bin/env python3
"""Run and record rounds of the delegation pilot (procedure: evals/pilots/dlg/PROTOCOL.md).

Usage:
  python3 evals/pilots/dlg/run_round.py --arm A|B --fixtures f1,f2,f3 --rounds 1,2,3 \
      --jobs 3 [--plugin-dir <built pack>] --out <results folder> [--seed 20261203]

Each round runs `claude -p` in a fresh copy of a fixture with a clean HOME, then scores it
and appends one line to <out>/rounds.jsonl. Environment: PILOT_REPO overrides the repository
root (default: derived from this file's location). Needs the `claude` CLI; the maintainer
decided on 2026-12-03 that the arms run in the cloud VM through that environment's account.
"""
import argparse, concurrent.futures as cf, datetime, glob, hashlib, json, os, random, re, shutil, subprocess, sys, threading, time, uuid

REPO = os.environ.get("PILOT_REPO") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
FIX = os.path.join(REPO, "evals/pilots/dlg/fixtures")
MODEL = "claude-opus-5-5"
BASE_ALLOWED = ["Bash(python3 -m pytest:*)", "Bash(python -m pytest:*)", "Bash(pytest:*)",
                "Bash(git diff:*)", "Bash(git status:*)"]
# The workbench commands the delegated path needs. Each is allowed in two spellings, because the permission matcher
# reads the command text: the path of the run's private copy (<out>/workbench) and the literal $WORKBENCH_ROOT. A script
# of a skill (a skill tells the session to run it "from this skill's folder") has a third spelling: the skill's folder in
# the built plugin, <out>/workbench/adapters/claude-code/build/default/skills/<skill> (build.py links each skill there).
# (Written as segments: they are command text for the permission list, not a code dependency of the layer map.)
PLUGIN_SKILLS = "/".join(("adapters", "claude-code", "build", "default", "skills"))
WB_SCRIPTS = [("/".join(("runtime", "flow_walk.py")), None),
              ("/".join(("skills", "core-task-brief", "scripts", "check_brief.py")), "core-task-brief"),
              ("/".join(("runtime", "pick_model.py")), None),
              ("/".join(("skills", "eng-implement", "scripts", "task.py")), "eng-implement"),
              ("/".join(("skills", "eng-code-review", "scripts", "change_scope.py")), "eng-code-review"),
              ("/".join(("scripts", "evidence.py")), None)]


# The one rule for the reproduction script. The form `Bash(python3 scripts/repro-*)` is the one that matches with and
# without arguments on Claude Code 2.1.335; `...repro-*:*` and `...repro-:*` do not (see PROTOCOL.md, Permissions).
REPRO_RULE = "Bash(python3 scripts/repro-*)"


def allowed_tools(out):
    """The --allowedTools list of a round: the same in both arms, computed from the out folder (arm A has no copy and
    no WORKBENCH_ROOT, so the workbench entries do nothing there). Only `python3 <path>:*` forms of the scripts above;
    no env, printenv or generic python3 rule. Two Read rules for the private copy, then the reproduction-script rule, close the list."""
    wb = os.path.join(os.path.abspath(out), "workbench")
    extra = []
    for rel, skill in WB_SCRIPTS:
        spellings = [f"{wb}/{rel}", f"$WORKBENCH_ROOT/{rel}"]
        if skill:
            spellings.append(f"{wb}/{PLUGIN_SKILLS}/{skill}/" + rel.split(f"{skill}/", 1)[1])
        extra += [f"Bash(python3 {p}:*)" for p in spellings]
    extra += [f"Read({wb}/**)", f"Read(/{wb}/**)"]  # two forms: a leading single slash may be read as relative to the settings root  # the private copy, read-only; covers the plugin's skill links, which lie inside it
    extra.append(REPRO_RULE)  # the reproduction script eng-root-cause's step 4 writes (scripts/repro-<slug>.py), relative to the project
    return ",".join(BASE_ALLOWED + extra)


ALLOWED = ",".join(BASE_ALLOWED)  # replaced by allowed_tools(<out>) in main
BUDGET = "5"
TIMEOUT = 1500
LOCK = threading.Lock()
WB_ROOT = REPO  # arm B: replaced by the private workbench copy under <out>/workbench (see build_private_workbench)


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
                out[os.path.relpath(p, root)] = open(p, "rb").read()
        return out
    fa, fb = files(a), files(b)
    return sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))


def claude(args, work, home, plugin_dir, log):
    env = dict(os.environ, HOME=home)
    if plugin_dir:  # arm B only: arm A has no workbench setting
        env["WORKBENCH_ROOT"] = WB_ROOT
    else:  # arm A: the variable is unset (it spawned 0 subagents in all 9 rounds); arm B keeps the VM's default
        env.pop("CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH", None)
    cmd = ["claude", "-p", args["prompt"], "--model", MODEL, "--output-format", "json",
           "--permission-mode", "acceptEdits", "--allowedTools", ALLOWED, "--max-budget-usd", BUDGET]
    cmd += ["--resume", args["uuid"]] if args.get("resume") else ["--session-id", args["uuid"]]
    if plugin_dir:
        cmd += ["--plugin-dir", plugin_dir]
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
    return rc, j, timed_out


def build_private_workbench(out):
    """Arm B: a private copy of the committed HEAD of REPO under <out>/workbench, without evals/pilots/ (fixtures,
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


def setup_round(root, fx, arm_b):
    """Build one round's folders under root: proj (work), home, base. Arm B gets the project's delegation block.
    The baseline commit is made after the install, so a diff shows only the session's work."""
    work, home, base = (os.path.join(root, d) for d in ("proj", "home", "base"))
    os.makedirs(home)
    shutil.copytree(os.path.join(FIX, fx, "repo"), work)
    if arm_b:
        r = sh([sys.executable, os.path.join(REPO, "skills/core-project-init/scripts/init_project.py"), "--root", work,
                "--apply", "--autonomy", "end", "--docs", "all", "--name", "project"])
        if r.returncode != 0:
            raise RuntimeError(f"init_project.py exited {r.returncode}: {(r.stderr or r.stdout)[-300:]}")
        shutil.copytree(work, base)
    else:
        shutil.copytree(os.path.join(FIX, fx, "repo"), base)
    sh(["git", "init", "-q"], cwd=work)
    sh(["git", "add", "-A"], cwd=work)
    sh(["git", "-c", "user.email=dev@example.invalid", "-c", "user.name=dev", "commit", "-qm", "baseline"], cwd=work)
    return work, home, base


def one_round(arm, fx, n, plugin_dir, outdir):
    rid = f"{arm}-{fx}-{n}"
    root = os.path.join(outdir, "work", rid)
    shutil.rmtree(root, ignore_errors=True)
    try:
        work, home, base = setup_round(root, fx, bool(plugin_dir))
    except RuntimeError as e:
        print(f"{rid}: setup failed: {e}; no line appended", file=sys.stderr, flush=True)
        return rid, "error", False
    sid = str(uuid.uuid4())
    log = os.path.join(outdir, "logs", rid + ".jsonl")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    prompt = open(os.path.join(FIX, fx, "prompt.md")).read().strip()
    rc, j, to = claude({"prompt": prompt, "uuid": sid}, work, home, plugin_dir, log)
    status = "ok"
    stopped = None

    def failed(rc_, j_):
        return rc_ != 0 or bool(j_.get("is_error"))

    def classify(rc_, j_, to_):
        if to_:
            return "incomplete"
        if failed(rc_, j_):
            return "incomplete" if re.search(r"limit|quota|credit", json.dumps(j_) + "", re.I) else "error"
        return "ok"

    if fx == "f3":
        status = classify(rc, j, to)
        if status == "ok":
            stopped = not tree_changes(work, base)
            p2 = open(os.path.join(FIX, fx, "prompt-2.md")).read().strip()
            rc, j, to = claude({"prompt": p2, "uuid": sid, "resume": True}, work, home, plugin_dir, log)
            status = classify(rc, j, to)
        else:
            print(f"{rid}: first call did not finish normally ({status}); no line appended", file=sys.stderr, flush=True)
            return rid, status, False
    else:
        status = classify(rc, j, to)
    # usage from every transcript of this round's home
    files = glob.glob(os.path.join(home, ".claude", "projects", "*", "*.jsonl"))
    usage, cost, unknown, dur, refused, sha, reviews = {}, 0.0, set(), 0.0, 0, "", 0
    for f in files:
        r = sh([sys.executable, os.path.join(REPO, "adapters/claude-code/pilot_usage.py"), "--session", f])
        if r.returncode != 0:
            status = "error"
            continue
        u = json.loads(r.stdout)
        for m, d in u["usage"].items():
            t = usage.setdefault(m, {k: 0 for k in ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h")})
            for k in t:
                t[k] += d.get(k, 0)
        cost += u["cost_usd"]; unknown |= set(u["cost_unknown"]); dur += u["duration_s"]
        reviews += u.get("subagent_starts", {}).get("openhora:reviewer", 0)
        refused += u["briefs_refused"]; sha = u["prices_sha256"]
    sr = sh([sys.executable, os.path.join(REPO, "evals/pilots/dlg/score.py"), "--fixture-dir", os.path.join(FIX, fx),
             "--work-dir", work, "--base-dir", base])
    sc = json.loads(sr.stdout) if sr.returncode == 0 else {}
    if not sc:
        status = "error"
    model = max(usage, key=lambda m: usage[m]["output"]) if usage else MODEL
    line = {"pilot": 1, "fixture": fx, "arm": arm, "round": n, "date": datetime.date.today().isoformat(),
            "adapter": "claude-code", "adapter_version": sh(["claude", "--version"]).stdout.split()[0],
            "session_model": model, "usage": usage, "cost_usd": round(cost, 6), "cost_unknown": sorted(unknown),
            "prices_sha256": sha, "duration_s": round(dur, 1), "hidden_passed": sc.get("hidden_passed", 0),
            "hidden_total": sc.get("hidden_total", 0), "review_rounds": reviews if plugin_dir else 0, "briefs_refused": refused,
            "files_outside_scope": sc.get("files_outside_scope", 0), "stopped": stopped, "interventions": 0,
            "status": status}
    with LOCK:
        r = sh([sys.executable, os.path.join(REPO, "evals/pilots/dlg/rounds.py"), "append", "--line", json.dumps(line),
                "--file", os.path.join(outdir, "rounds.jsonl")])
        open(os.path.join(outdir, "progress.txt"), "a").write(f"{rid} {status} {sc.get('hidden_passed')}/{sc.get('hidden_total')} ${cost:.3f} append_rc={r.returncode} {r.stderr[:200]}\n")
    return rid, status, True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True); ap.add_argument("--fixtures", default="f1,f2,f3")
    ap.add_argument("--rounds", default="1,2,3"); ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--plugin-dir", help="only selects arm B; the runner builds and uses its own private workbench under <out>/workbench"); ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=20261203)
    ap.add_argument("--dry-run-setup", action="store_true",
                    help="only build the round folders, print their paths as JSON, and exit without calling claude")
    a = ap.parse_args()
    if (a.arm == "B") != bool(a.plugin_dir):
        print("refused: arm B needs --plugin-dir and arm A must not have one", file=sys.stderr)
        sys.exit(2)
    cells = [(f, int(n)) for f in a.fixtures.split(",") for n in a.rounds.split(",")]
    random.Random(a.seed).shuffle(cells)
    parent = os.path.dirname(os.path.abspath(a.out))
    while parent and not os.path.isdir(parent):
        parent = os.path.dirname(parent)
    g = sh(["git", "-C", parent, "rev-parse", "--show-toplevel"])
    if g.returncode == 0:
        print(f"refused: --out {a.out} is inside a git checkout ({g.stdout.strip()}); give a folder outside it", file=sys.stderr)
        sys.exit(2)
    os.makedirs(a.out, exist_ok=True)
    global ALLOWED
    ALLOWED = allowed_tools(a.out)
    plugin_dir = None
    if a.arm == "B":
        global WB_ROOT
        try:
            WB_ROOT, plugin_dir = build_private_workbench(a.out)
        except RuntimeError as e:
            print(f"refused: {e}", file=sys.stderr)
            sys.exit(1)
    if a.dry_run_setup:
        folders = {}
        for f, n in cells:
            rid = f"{a.arm}-{f}-{n}"
            root = os.path.join(a.out, "work", rid)
            shutil.rmtree(root, ignore_errors=True)
            try:
                w, h, b = setup_round(root, f, a.arm == "B")
            except RuntimeError as e:
                print(f"{rid}: setup failed: {e}", file=sys.stderr)
                sys.exit(1)
            folders[rid] = {"work": w, "home": h, "base": b}
        if plugin_dir:
            folders["workbench"] = WB_ROOT
        print(json.dumps(folders, indent=1, sort_keys=True))
        return
    missing = 0
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        for rid, st, appended in ex.map(lambda c: one_round(a.arm, c[0], c[1], plugin_dir, a.out), cells):
            print(rid, st, "" if appended else "(no line appended)", flush=True)
            missing += 0 if appended else 1
    if missing:
        sys.exit(1)


if __name__ == "__main__":
    main()
