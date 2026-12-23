#!/usr/bin/env python3
"""fixture_check.py [--local] [--sealed-ready] <task folder>: is this task of round 3 well formed and large? Prints one line per rule; exit 1 when
one fails, 2 on usage. It prints ids, paths and counts, never the content of a file. It is check_task.py of tasks/R3-T.md with
the same rules and output, and: the two runs happen in the eval container with no network (--local runs them on this machine);
no tool settings in the project; a list, not a failure, of the deliverables that are not .py and not under docs/, for the
reviewer to judge. When the folder has review/other-words/ or review/thin/ (files laid over the untouched project, like
solution/), they are run too: other-words passes every critical check, thin fails at least one. --sealed-ready needs both."""
import json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, os.path.join(ROOT, "runtime"))
import lab  # noqa: E402

GRADE_TIMEOUT_S = 3600                    # the whole grading of a task (tasks/R3-D, rule 8; drive.py has the same)
CALL_LIMITS_S = (60, 180)                 # what one call of project code may take
CALLS_MOST_S = 3300                       # calls times limit: the rest of the grading starts the container and the calls

def files(root):
    out = []
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if x not in ("__pycache__", ".git")]
        out += [os.path.relpath(os.path.join(d, n), root).replace(os.sep, "/") for n in names if not n.endswith(".pyc")]
    return sorted(out)

def data(root, rel):
    with open(os.path.join(root, rel), "rb") as f:
        return f.read()

def is_text(raw):
    try:
        return "\0" not in raw.decode("utf-8")
    except UnicodeDecodeError:
        return False

def command(argv, root, local):
    """(return code, stdout) of a command run in root, in the eval container with no network, or on this machine."""
    if local:
        argv = [sys.executable if a == "python3" else a for a in argv]
        try:
            done = subprocess.run(argv, cwd=root, capture_output=True, text=True, errors="replace", timeout=GRADE_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return None, ""
        return done.returncode, done.stdout
    done = lab.run_command(argv, root, network="none", timeout=GRADE_TIMEOUT_S)
    return (None if done.get("timed_out") else done.get("returncode")), done.get("stdout") or ""

REVIEWS = ("other-words", "thin")

def run(task, overlay, key, local):
    """(the checks' results, the return code of the project's own tests or None) in a fresh copy."""
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "work")
        shutil.copytree(os.path.join(task, "fixture"), work)
        if overlay:
            shutil.copytree(os.path.join(task, *overlay.split("/")), work, dirs_exist_ok=True)
            for rel in key.get("deleted", []):
                os.remove(os.path.join(work, rel))
        tests = None
        if os.path.isdir(os.path.join(work, "tests")):
            tests = command(["python3", "-m", "unittest", "discover", "-s", "tests", "-t", "."], work, local)[0]
        shutil.copytree(os.path.join(task, "hidden"), os.path.join(work, "hidden"))
        code, stdout = command(["python3", "hidden/run.py"], work, local)
        try:
            got = json.loads(stdout.strip().splitlines()[-1])["checks"]
        except (IndexError, ValueError, KeyError, TypeError):
            got = {}
        return (got if code == 0 and isinstance(got, dict) else {}), tests

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    local = "--local" in argv
    sealed = "--sealed-ready" in argv
    rest = [a for a in argv if a not in ("--local", "--sealed-ready")]
    if len(rest) != 1 or not os.path.isdir(rest[0]):
        print(__doc__, file=sys.stderr)
        return 2
    task, bad = os.path.abspath(rest[0]), []
    def say(ok, text):
        print(("ok    " if ok else "FAIL  ") + text)
        if not ok:
            bad.append(text)
    with open(os.path.join(task, "key.json"), encoding="utf-8") as f:
        key = json.load(f)
    with open(os.path.join(task, "task.json"), encoding="utf-8") as f:
        spec = json.load(f)
    fixture, solution = os.path.join(task, "fixture"), os.path.join(task, "solution")
    base, new = files(fixture), files(solution)
    texts = [r for r in base if is_text(data(fixture, r))]
    size = sum(len(data(fixture, r)) for r in texts)
    say(len(texts) >= 60, f"{len(texts)} text files (at least 60)")
    say(size >= 300000, f"{size // 1000} KB of text (at least 300)")
    seen, twins = {}, []
    for r in texts:
        raw = data(fixture, r)
        if len(raw) > 200 and raw in seen:
            twins.append(r)
        seen[raw] = r
    say(not twins, f"no two equal files {twins}")
    changed = [r for r in new if r not in base or data(fixture, r) != data(solution, r)] + key.get("deleted", [])
    say(len(changed) >= 12, f"the solution creates, changes or deletes {len(changed)} files (at least 12)")
    after = (set(base) | set(new)) - set(key.get("deleted", []))
    areas = key.get("areas", {})
    owned = [r for paths in areas.values() for r in paths]
    say(len(areas) >= 4 and all(areas.values()) and set(owned) == set(changed) and len(owned) == len(set(owned)),
        f"{len(areas)} areas (at least 4) that hold each changed file once")
    facts = key.get("facts", [])
    shared = [f for f in facts if len(set(f["files"])) >= 2]
    say(len(facts) >= 25, f"{len(facts)} facts (at least 25)")
    say(len(shared) >= 8, f"{len(shared)} facts that must agree in two or more files (at least 8)")
    lost = sorted({r for f in facts for r in f["files"] if r not in after})
    say(not lost, f"each file of a fact exists after the work {lost}")
    rules = key.get("constraints", [])
    say(len(rules) >= 3 and all(c["file"] in base and c["file"] not in spec["request"] for c in rules),
        f"{len(rules)} constraints (at least 3), in files of the project the request does not name")
    say(any(c.get("contradicted_by") in base and c.get("winner_said_in") in base for c in rules),
        "one constraint is contradicted by a file, and a file says which wins")
    say(len(key.get("chain", [])) >= 3 and all(r in after for r in key.get("chain", [])), "a chain of at least 3 files")
    odd = [r for r in base + new if r.startswith("docs/") and not r.endswith(".md")]
    say(not odd, f"every file under docs/ is .md {odd}")
    tools = [r for r in base + new if r.split("/")[-1] in (".gitignore", "CLAUDE.md", ".mcp.json")
             or r.split("/")[0] in ("hidden", "tmp") or (r.startswith(".") and "/" in r)]
    say(not tools, f"no .gitignore, tool settings, hidden/ or tmp/ in the project {tools}")
    settings = [r for r in base + new if lab.carries_settings(r)]
    say(not settings, f"no harness settings in the project {settings}")
    judge = [r for r in spec["deliverables"] if not r.endswith(".py") and not r.startswith("docs/")]
    print(f"list  deliverables that are not .py and not under docs/, for the reviewer to judge: {judge}")
    missing = [r for r in spec["deliverables"] if r not in after]
    say(bool(spec["deliverables"]) and not missing, f"each deliverable exists after the work {missing}")
    checks = {c["id"]: c for c in key["checks"]}
    critical = [i for i, c in checks.items() if c.get("critical") is True]
    kinds = {c.get("kind") for c in checks.values()}
    say(kinds <= {"missing", "fact", "carried", "constraint", "code", "untouched"} and {"carried", "constraint"} <= kinds,
        "each check has a kind of the list, and carried and constraint are among them")
    say(len(checks) >= 25 and len(checks) == len(key["checks"]), f"{len(checks)} checks with different ids (at least 25)")
    say(len(critical) >= 8, f"{len(critical)} critical checks (at least 8)")
    unmarked = [i for i in critical if checks[i].get("reads") not in ("text", "other")]
    say(not unmarked, f'each critical check says "reads": "text" or "other" {unmarked}')
    calls, limit = key.get("project_calls"), key.get("call_limit_s")
    whole = all(isinstance(x, int) and not isinstance(x, bool) for x in (calls, limit))
    say(whole and calls >= 0 and CALL_LIMITS_S[0] <= limit <= CALL_LIMITS_S[1] and calls * limit <= CALLS_MOST_S,
        f"project_calls {calls} and call_limit_s {limit} (from {CALL_LIMITS_S[0]} to {CALL_LIMITS_S[1]}): their product is at "
        f"most {CALLS_MOST_S}")
    hard = key.get("hard_wrong")
    listed = isinstance(hard, list) and all(isinstance(i, str) for i in hard)
    bad_ids = sorted(i for i in hard if i not in critical or checks[i].get("reads") != "text") if listed else []
    say(listed and not bad_ids, f"hard_wrong is a list of critical checks that read text {bad_ids}")
    done, tests_after = run(task, "solution", key, local)
    untouched, tests_before = run(task, None, key, local)
    say(set(done) == set(checks) == set(untouched), "hidden/run.py prints every id of key.json, with and without the solution")
    failed = [i for i in checks if done.get(i) is not True]
    say(not failed, f"the solution passes every check {failed}")
    early = [i for i in critical if untouched.get(i) is True and not checks[i].get("holds_before")]
    say(not early, f"the untouched project fails each critical check {early}")
    broken = [i for i, c in checks.items() if c.get("holds_before") and untouched.get(i) is not True]
    say(not broken, f"each holds_before check passes on the untouched project {broken}")
    say(tests_before in (None, 0) and tests_after in (None, 0), "the project's own tests pass before and after")
    if listed and hard and not os.path.isdir(os.path.join(task, "review", "thin")):
        say(False, "hard_wrong needs review/thin/, where each of its checks fails")
    for name in REVIEWS:
        if not os.path.isdir(os.path.join(task, "review", name)):
            if sealed:
                say(False, f"review/{name}/ is there")
            continue
        got = run(task, f"review/{name}", key, local)[0]
        lost = [i for i in critical if got.get(i) is not True]
        if name == "thin":
            say(bool(lost), "review/thin fails at least one critical check")
            if listed and hard:
                passing = sorted(i for i in hard if got.get(i) is True)
                say(not passing, f"each hard_wrong check fails on review/thin {passing}")
        else:
            say(not lost, f"review/other-words passes every critical check {lost}")
    print(f"{len(bad)} rule(s) failed")
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
