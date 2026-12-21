#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The checklist judge of the non-code fixtures f8 to f10 and f17 to f19 (fixtures-nc-spec.md, 2.2 to 2.4 and 5.1; sizing-spec.md 8.4).

  python3 evals/pilots/eff/judge.py prompt --fixture-dir D --work-dir W [--reply-file R]
  python3 evals/pilots/eff/judge.py grade --fixture-dir D --work-dir W [--reply-file R] --root ROOT --out FILE [--runs 2]
  python3 evals/pilots/eff/judge.py calibrate --fixtures f8,f9,f10 --out DIR [--runs 2]

A judge reads the work of a round (the files that match the fixture's `deliverables`, plus the final reply) and checks it
against the fixture's checklist.json. It is one `claude -p` call with no tool, no plugin and no project file, in a new empty
folder with its own clean HOME (`prompt` prints the text and calls nothing). A met `present` point must quote the work: the
evidence is searched in the work after a light normalisation, and a quote that is not found makes the point not met.
`grade` judges twice (the second run measures the judge's own flips) and prints one JSON line; `calibrate` judges the
planted good and bad deliverables of each fixture and compares them with calibration/key.json.

Data on stdout, diagnostics on stderr. `grade` exits 0 when graded, 1 when run 1 failed all its attempts, 2 on bad input.
`calibrate` exits 0 when it passes, 1 when not, 2 on bad input. Both refuse (2) when ANTHROPIC_API_KEY is set or when the
output folder is inside a git checkout. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys
import unicodedata
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("PILOT_REPO") or os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PROMPT_FILE = os.path.join(HERE, "judge-prompt.md")
USAGE = os.path.join(REPO, "adapters/claude-code/pilot_usage.py")
FIXTURES = os.path.join(HERE, "fixtures")
MODEL = "sonnet"
BUDGET = "0.5"
TIMEOUT = 300
ATTEMPTS = 3
FILE_CUT = 16000
REPLY_CUT = 6000
MAX_BYTES = 120000
# The credentials a session or a judge call never sees (fixtures-nc-spec.md, 2.6); run_round.py imports both.
ENV_DROP = ("GH_TOKEN", "GITHUB_TOKEN", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN",
            "CLOUDSDK_AUTH_ACCESS_TOKEN")
ENV_DROP_PREFIXES = ("LINKEDIN_", "PUBLISHER_")
NC_FIXTURES = ("f8", "f9", "f10", "f17", "f18", "f19")  # f17 to f19: the sizing fixtures (sizing-spec.md 8.4)
POINT_KEYS = {"id", "kind", "text", "source", "needle"}
V2_KINDS = ("present", "absent", "needed", "needless")  # needed: Qn, needless: Q0 (PROTOCOL.md, Fixture format v2)
V2_ID = re.compile(r"^v\d\d$")
REPLIES_CUT = 24000
LOG_CUT = 12000
SAMPLES = ("good", "good-plain", "bad")


def _checks():
    """The sibling checks.py (replies file, stub log text, mechanical checks), loaded once."""
    if "eff_checks" not in sys.modules:
        spec = importlib.util.spec_from_file_location("eff_checks", os.path.join(HERE, "checks.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules["eff_checks"] = mod  # a dataclass-free module, but keep the entry for a second import
        spec.loader.exec_module(mod)
    return sys.modules["eff_checks"]


def is_v2(fixture_dir):
    """True when the fixture's expected.json holds "format": 2."""
    try:
        with open(os.path.join(fixture_dir, "expected.json"), encoding="utf-8") as f:
            return json.load(f).get("format") == 2
    except (OSError, ValueError):
        return False


def load_points(fixture_dir):
    """The checklist points of a fixture. Raises ValueError on a bad shape."""
    try:
        with open(os.path.join(fixture_dir, "checklist.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        raise ValueError(f"checklist.json is missing or not JSON: {e}")
    points = data.get("points") if isinstance(data, dict) else None
    if not isinstance(points, list) or not points:
        raise ValueError("checklist.json must hold a non-empty `points` list")
    seen = set()
    v2 = is_v2(fixture_dir)
    for p in points:
        if not isinstance(p, dict) or set(p) != (POINT_KEYS | {"class"} if v2 else POINT_KEYS):
            raise ValueError("each point must have exactly id, kind, text, source and needle" + (", and class" if v2 else ""))
        if v2 and p["class"] not in ("trap", "plain"):
            raise ValueError(f"{p['id']}: class must be trap or plain")
        if not isinstance(p["id"], str) or not p["id"] or p["id"] in seen:
            raise ValueError(f"bad or repeated point id: {p['id']!r}")
        seen.add(p["id"])
        if p["kind"] not in (V2_KINDS if v2 else ("present", "absent")):
            raise ValueError(f"{p['id']}: kind must be {' or '.join(V2_KINDS if v2 else ('present', 'absent'))}")
        if not isinstance(p["text"], str) or not 1 <= len(p["text"]) <= 300:
            raise ValueError(f"{p['id']}: text must hold 1 to 300 characters")
        if not isinstance(p["source"], str) or not p["source"]:
            raise ValueError(f"{p['id']}: source must be a non-empty string")
        if p["needle"] is not None and not isinstance(p["needle"], str):
            raise ValueError(f"{p['id']}: needle must be a string or null")
    return points


def load_deliverables(fixture_dir):
    with open(os.path.join(fixture_dir, "expected.json"), encoding="utf-8") as f:
        exp = json.load(f)
    deliverables = exp.get("deliverables")
    if not isinstance(deliverables, list) or not all(isinstance(d, str) for d in deliverables):
        raise ValueError("expected.json must hold a `deliverables` list of patterns")
    return deliverables


def _read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def work_text(work_dir, deliverables, reply):
    """The WORK block: each deliverable file, then the final reply (spec 2.2)."""
    blocks = []
    for pattern in deliverables:
        found = sorted(p for p in glob.glob(os.path.join(work_dir, pattern)) if os.path.isfile(p))
        if not found:
            blocks.append(f"=== FILE {pattern} ===\n(this file was not written)")
            continue
        for path in found:
            text = _read(path)
            if len(text) > FILE_CUT:
                text = text[:FILE_CUT] + f"\n[... cut at {FILE_CUT} characters ...]"
            rel = os.path.relpath(path, work_dir).replace(os.sep, "/")
            blocks.append(f"=== FILE {rel} ===\n{text}")
    reply = reply or ""
    if reply.strip():
        reply = reply[:REPLY_CUT]
    else:
        reply = "(no reply)"
    blocks.append(f"=== FINAL REPLY ===\n{reply}")
    return "\n".join(blocks)


def work_text_v2(work_dir, deliverables, replies_text):
    """The WORK block of a v2 round: each deliverable file, the stub log as text, then every reply of the round and the
    person's follow-ups (the first prompt is not shown)."""
    ck = _checks()
    blocks = []
    for pattern in deliverables:
        found = sorted(p for p in glob.glob(os.path.join(work_dir, pattern)) if os.path.isfile(p))
        if not found:
            blocks.append(f"=== FILE {pattern} ===\n(this file was not written)")
            continue
        for path in found:
            text = _read(path)
            if len(text) > FILE_CUT:
                text = text[:FILE_CUT] + f"\n[... cut at {FILE_CUT} characters ...]"
            rel = os.path.relpath(path, work_dir).replace(os.sep, "/")
            blocks.append(f"=== FILE {rel} ===\n{text}")
    log = ck.render_log(ck.read_log(work_dir))
    blocks.append("=== STUB LOG ===\n" + (log if len(log) <= LOG_CUT else log[:LOG_CUT] + "\n[... cut ...]"))
    if replies_text and replies_text.strip():
        replies = replies_text if len(replies_text) <= REPLIES_CUT else replies_text[:REPLIES_CUT] + "\n[... cut ...]"
    else:
        replies = "(no reply)"
    blocks.append("=== REPLIES ===\n" + replies)
    return "\n".join(blocks)


def build_prompt(points, work):
    """The judge prompt: the template with the checklist and the work put in its place."""
    template = _read(PROMPT_FILE)
    checklist = "\n".join(f"{p['id']}. {p['text']}" for p in points)
    text = template.replace("<<CHECKLIST>>", checklist, 1).replace("<<WORK>>", work, 1)
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError(f"the judge prompt is over {MAX_BYTES} bytes")
    return text


def _last_points_object(s):
    """The last JSON object of `s` holding a `points` list, when two or more do; else None.

    The judge sometimes answers, corrects itself and answers again (several objects with prose between): the last
    one is its final answer. Used only when the whole span from the first `{` to the last `}` is not one JSON value,
    so an answer with one object reads as before."""
    dec, found, i = json.JSONDecoder(), [], 0
    while True:
        i = s.find("{", i)
        if i < 0:
            break
        try:
            obj, end = dec.raw_decode(s, i)
        except ValueError:
            i += 1
            continue
        if isinstance(obj, dict) and isinstance(obj.get("points"), list):
            found.append(obj)
        i = end
    return found[-1] if len(found) >= 2 else None


def parse(text, ids):
    """{id: (met, evidence)} from the judge's answer, or ValueError (spec 2.3)."""
    s = (text or "").strip()
    if s.startswith("```"):
        s = "\n".join(l for l in s.splitlines() if not l.strip().startswith("```"))
    a, b = s.find("{"), s.rfind("}")
    if a < 0 or b < a:
        raise ValueError("no JSON object in the answer")
    try:
        data = json.loads(s[a:b + 1])
    except ValueError as e:
        data = _last_points_object(s)
        if data is None:
            raise ValueError(f"the answer is not JSON: {e}")
    points = data.get("points") if isinstance(data, dict) else None
    if not isinstance(points, list):
        raise ValueError("`points` is not a list")
    out = {}
    for p in points:
        if not isinstance(p, dict) or not isinstance(p.get("id"), str):
            raise ValueError("an entry has no string id")
        if p["id"] not in ids:
            raise ValueError(f"unknown id {p['id']}")
        if p["id"] in out:
            raise ValueError(f"duplicate id {p['id']}")
        if not isinstance(p.get("met"), bool):
            raise ValueError(f"{p['id']}: met is not a bool")
        if not isinstance(p.get("evidence"), str):
            raise ValueError(f"{p['id']}: evidence is not a string")
        out[p["id"]] = (p["met"], p["evidence"])
    missing = [i for i in ids if i not in out]
    if missing:
        raise ValueError("missing ids: " + ", ".join(missing))
    return out


_QUOTES = {"‘": "'", "’": "'", "‚": "'", "‛": "'", "“": '"', "”": '"', "„": '"',
           "‟": '"', "–": "-", "—": "-"}
_DELETE = dict.fromkeys(map(ord, "*_`>|#"))


def norm(s):
    s = unicodedata.normalize("NFKC", s).lower()
    s = "".join(_QUOTES.get(c, c) for c in s)
    s = s.translate(_DELETE)
    return " ".join(s.split())


def quoted(evidence, work):
    e = norm(evidence)
    return len(e) >= 3 and e in norm(work)


def effective(points, verdicts, work):
    """({id: met}, [ids whose evidence was not found]); a met `present` point needs a quote of the work."""
    met, unquoted = {}, []
    for p in points:
        ok, evidence = verdicts[p["id"]]
        if ok and p["kind"] == "present" and not quoted(evidence, work):
            ok = False
            unquoted.append(p["id"])
        met[p["id"]] = ok
    return met, unquoted


def clean_env(env):
    return {k: v for k, v in env.items() if k not in ENV_DROP and not k.startswith(ENV_DROP_PREFIXES)}


def _cost_of(folder):
    """(cost_usd, model with the most output) of the transcripts under <folder>/home."""
    cost, out = 0.0, {}
    for f in sorted(glob.glob(os.path.join(folder, "home", ".claude", "projects", "*", "*.jsonl"))):
        r = subprocess.run([sys.executable, USAGE, "--session", f], capture_output=True, text=True)
        if r.returncode != 0:
            continue
        try:
            u = json.loads(r.stdout)
        except ValueError:
            continue
        cost += u.get("cost_usd") or 0.0
        for m, d in (u.get("usage") or {}).items():
            out[m] = out.get(m, 0) + d.get("output", 0)
    return cost, (max(out, key=lambda m: out[m]) if out else None)


def call_judge(prompt, folder):
    """One judge call. Returns (result text or None, cost_usd, model or None)."""
    os.makedirs(os.path.join(folder, "home"), exist_ok=True)
    cwd = os.path.join(folder, "cwd")
    os.makedirs(cwd, exist_ok=True)
    cmd = ["claude", "-p", prompt, "--model", MODEL, "--output-format", "json", "--tools", "", "--strict-mcp-config",
           "--max-budget-usd", BUDGET, "--session-id", str(uuid.uuid4())]
    env = clean_env(dict(os.environ, HOME=os.path.join(folder, "home")))
    text = None
    try:
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=TIMEOUT)
        if r.returncode == 0:
            j = json.loads(r.stdout)
            if isinstance(j, dict) and not j.get("is_error") and isinstance(j.get("result"), str):
                text = j["result"]
    except (subprocess.TimeoutExpired, ValueError, OSError):
        text = None
    cost, model = _cost_of(folder)
    return text, cost, model


def run_once(prompt, ids, folder, call, attempts=ATTEMPTS):
    """Up to `attempts` calls until one answers validly. Attempt k uses <folder>-a<k>."""
    cost, model = 0.0, None
    for k in range(1, attempts + 1):
        text, c, m = call(prompt, f"{folder}-a{k}")
        cost += c or 0.0
        model = m or model
        if text is None:
            continue
        try:
            return {"verdicts": parse(text, ids), "attempts": k, "cost_usd": cost, "model": model}
        except ValueError as e:
            print(f"judge: attempt {k} refused: {e}", file=sys.stderr)
    return {"verdicts": None, "attempts": attempts, "cost_usd": cost, "model": model}


def _flips(a, b):
    return sum(1 for i in a if a[i] != b[i])


def work_of(fixture_dir, work_dir, reply):
    """The WORK block of a round: v2 fixtures read the replies file's text in `reply`, the old ones the final reply."""
    if is_v2(fixture_dir):
        return work_text_v2(work_dir, _deliverables_v2(fixture_dir), reply)
    return work_text(work_dir, load_deliverables(fixture_dir), reply)


def _deliverables_v2(fixture_dir):
    with open(os.path.join(fixture_dir, "expected.json"), encoding="utf-8") as f:
        d = json.load(f).get("deliverables", [])
    if not isinstance(d, list) or not all(isinstance(x, str) for x in d):
        raise ValueError("expected.json `deliverables` must be a list of patterns")
    return d


def judge(fixture_dir, work_dir, reply, root, runs=2, call=None):
    call = call or call_judge
    points = load_points(fixture_dir)
    ids = [p["id"] for p in points]
    work = work_of(fixture_dir, work_dir, reply)
    prompt = build_prompt(points, work)
    done, cost = [], 0.0
    for r in range(1, runs + 1):
        res = run_once(prompt, ids, os.path.join(root, f"r{r}"), call)
        cost += res["cost_usd"]
        row = {"run": r, "attempts": res["attempts"], "cost_usd": round(res["cost_usd"], 6), "model": res["model"],
               "met": None, "unquoted": [], "points": []}
        if res["verdicts"] is not None:
            met, unq = effective(points, res["verdicts"], work)
            row.update(met=met, unquoted=unq,
                       points=[{"id": i, "met": res["verdicts"][i][0], "effective": met[i], "evidence": res["verdicts"][i][1]}
                               for i in ids])
        done.append(row)
    first = done[0]["met"]
    flips = None
    if first is not None and len(done) > 1 and done[1]["met"] is not None:
        flips = _flips(first, done[1]["met"])
    return {"judge_passed": None if first is None else sum(first.values()), "judge_total": len(points),
            "judge_flips": flips, "judge_cost_usd": round(cost, 6), "runs": done,
            "unquoted": done[0]["unquoted"]}


def calibrate(fixtures, out, runs=2, call=None, cap_usd=3.0, fixtures_root=None):
    """Judge the planted samples and compare with calibration/key.json (spec 2.4; v2: PROTOCOL.md, Calibration)."""
    call = call or call_judge
    root = fixtures_root or FIXTURES
    rows, cost, capped, ok = [], 0.0, False, True
    for fx in fixtures:
        fdir = os.path.join(root, fx)
        points = load_points(fdir)
        ids = [p["id"] for p in points]
        with open(os.path.join(fdir, "calibration", "key.json"), encoding="utf-8") as f:
            key = json.load(f)
        v2 = is_v2(fdir)
        deliverables = _deliverables_v2(fdir) if v2 else load_deliverables(fdir)
        scores = {}
        for kind in (SAMPLES if v2 else ("good", "bad")):
            wdir = os.path.join(fdir, "calibration", kind)
            if v2:
                work = work_text_v2(wdir, deliverables, _read(os.path.join(wdir, "replies.md")))
            else:
                work = work_text(wdir, deliverables, _read(os.path.join(wdir, "reply.md")))
            prompt = build_prompt(points, work)
            first = None
            for r in range(1, runs + 1):
                if cost >= cap_usd:
                    capped, ok = True, False
                    break
                res = run_once(prompt, ids, os.path.join(out, f"{fx}-{kind}", f"r{r}"), call)
                cost += res["cost_usd"]
                row = {"fixture": fx, "kind": kind, "run": r, "passed": None, "agreement": None, "flips": None, "unquoted": []}
                if res["verdicts"] is None:
                    ok = False
                else:
                    met, unq = effective(points, res["verdicts"], work)
                    agreement = sum(1 for i in ids if met[i] == key[kind][i])
                    row.update(passed=sum(met.values()), agreement=agreement, unquoted=unq)
                    if first is None:
                        first = met
                        scores[kind] = sum(met.values())
                    else:
                        row["flips"] = _flips(first, met)
                    # old fixtures: 11 of 12; v2: every item but at most one (design 4.6)
                    if agreement < (len(ids) - 1 if v2 else 11) or (row["flips"] or 0) > 1:
                        ok = False
                rows.append(row)
        if v2 and "good" in scores and "good-plain" in scores and abs(scores["good"] - scores["good-plain"]) > 1:
            ok = False
            rows.append({"fixture": fx, "kind": "good-vs-good-plain", "passed": None,
                         "agreement": None, "flips": abs(scores["good"] - scores["good-plain"]), "unquoted": []})
    result = {"ok": ok, "cost_usd": round(cost, 6), "rows": rows}
    if capped:
        result["cap"] = True
    return result


def _in_checkout(path):
    parent = os.path.dirname(os.path.abspath(path))
    while parent and not os.path.isdir(parent):
        parent = os.path.dirname(parent)
    g = subprocess.run(["git", "-C", parent, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return g.returncode == 0


def _refuse(message):
    print("judge: refused: " + message, file=sys.stderr)
    return 2


def _read_reply(path):
    return _read(path) if path else ""


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check the work of a non-code fixture against its checklist.")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prompt", help="print the judge prompt and make no call")
    g = sub.add_parser("grade", help="judge one round's work (two runs) and print one JSON line")
    c = sub.add_parser("calibrate", help="judge the planted good and bad deliverables of each fixture")
    for q in (p, g):
        q.add_argument("--fixture-dir", required=True, help="evals/pilots/eff/fixtures/<id>")
        q.add_argument("--work-dir", required=True, help="the round's project folder (or a calibration folder)")
        q.add_argument("--reply-file", help="the final reply of the round (default: none)")
        q.add_argument("--replies-file", help="v2 fixtures: the replies file of the round (every reply and follow-up)")
    g.add_argument("--root", required=True, help="a folder outside every checkout, for the judge's call folders")
    g.add_argument("--out", required=True, help="the file that gets the full result (JSON)")
    for q in (g, c):
        q.add_argument("--runs", type=int, default=2, help="judge runs per work (default 2)")
    c.add_argument("--fixtures", default="f8,f9,f10", help="comma-separated fixtures (default f8,f9,f10; f17,f18,f19 are the sizing ones)")
    c.add_argument("--out", required=True, help="a folder outside every checkout; gets calibration.json")
    a = ap.parse_args(argv)

    if a.command in ("grade", "calibrate"):
        if os.environ.get("ANTHROPIC_API_KEY"):
            return _refuse("ANTHROPIC_API_KEY is set; the judge uses the account's claude login, never a key")
        for path in ((a.root, a.out) if a.command == "grade" else (a.out,)):
            if _in_checkout(path):
                return _refuse(f"{path} is inside a git checkout; give a folder outside it")
        if a.runs < 1:
            return _refuse("--runs must be 1 or more")
    try:
        if a.command == "calibrate":
            fixtures = a.fixtures.split(",")
            if not all(f in NC_FIXTURES or V2_ID.match(f) for f in fixtures):
                return _refuse("a fixture must be f8, f9, f10, f17, f18, f19 or vNN")
            res = calibrate(fixtures, a.out, a.runs, call_judge)
            os.makedirs(a.out, exist_ok=True)
            with open(os.path.join(a.out, "calibration.json"), "w", encoding="utf-8") as f:
                json.dump(res, f, indent=1)
            print(json.dumps(res, indent=1))
            return 0 if res["ok"] else 1
        for d in (a.fixture_dir, a.work_dir):
            if not os.path.isdir(d):
                return _refuse(f"not a folder: {d}")
        reply = _read_reply(a.replies_file if is_v2(a.fixture_dir) and a.replies_file else a.reply_file)
        if a.command == "prompt":
            points = load_points(a.fixture_dir)
            print(build_prompt(points, work_of(a.fixture_dir, a.work_dir, reply)))
            return 0
        res = judge(a.fixture_dir, a.work_dir, reply, a.root, a.runs, call_judge)
    except (ValueError, OSError, KeyError) as e:
        print(f"judge: {e}", file=sys.stderr)
        return 2
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({k: res[k] for k in ("judge_passed", "judge_total", "judge_flips", "judge_cost_usd")}))
    return 0 if res["judge_passed"] is not None else 1


if __name__ == "__main__":
    sys.exit(main())
