#!/usr/bin/env python3
"""Stop hook: write the cost of the session so far, by model, skill and tool, into a git-ignored folder.

Usage: python3 cost_counter.py stop        (the hook's JSON on standard input: session_id, transcript_path, cwd)
       python3 cost_counter.py --help

Writes <project>/.workbench-local/costs/<session_id>.json, and only when the project holds
docs/workbench/state.md or a .workbench-local/ folder. It reads the main transcript and the session's subagent
transcripts (at most 50, newest first), counts each assistant message once by its message id (else its request id)
with the largest value of each usage field, and prices the tokens from runtime/prices.json of the checkout this
file belongs to (read as a file). A message is attributed to the skill most recently loaded before it (a Skill call,
or a Read of <name>/SKILL.md): `none` before any load in the main transcript, `subagent` before any load in a
subagent's. The file holds only model ids, skill names, tool names and numbers, never text of the transcript.
It prints nothing on standard output and always exits 0; an error is one line on standard error.
Standard library only.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

LOCAL = ".workbench-local"
MAX_SUBAGENT_FILES = 50
KINDS = ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h")


def project_of(cwd):
    try:
        out = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                             timeout=5)
        top = out.stdout.strip()
        if out.returncode == 0 and top:
            return top
    except (OSError, subprocess.SubprocessError):
        pass
    return cwd


def read_lines(path):
    out = []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if isinstance(rec, dict):
                    out.append(rec)
    except OSError:
        pass
    return out


def subagent_files(transcript, session_id):
    folder = os.path.join(os.path.dirname(transcript), session_id, "subagents")
    try:
        names = [n for n in os.listdir(folder) if n.endswith(".jsonl")]
    except OSError:
        return []
    paths = [os.path.join(folder, n) for n in names]
    paths = [p for p in paths if os.path.isfile(p)]
    paths.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return paths[:MAX_SUBAGENT_FILES]


def num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else 0


def usage_of(u):
    cc = u.get("cache_creation") if isinstance(u.get("cache_creation"), dict) else None
    if cc and ("ephemeral_5m_input_tokens" in cc or "ephemeral_1h_input_tokens" in cc):
        w5, w1 = num(cc.get("ephemeral_5m_input_tokens")), num(cc.get("ephemeral_1h_input_tokens"))
    else:
        w5, w1 = num(u.get("cache_creation_input_tokens")), 0
    return {"input": num(u.get("input_tokens")), "output": num(u.get("output_tokens")),
            "cache_read": num(u.get("cache_read_input_tokens")), "cache_write_5m": w5, "cache_write_1h": w1}


def skill_loaded(block):
    """The skill a tool_use block loads, or None."""
    if block.get("type") != "tool_use":
        return None
    inp = block.get("input") if isinstance(block.get("input"), dict) else {}
    if block.get("name") == "Skill":
        s = inp.get("skill")
        if isinstance(s, str) and s.strip():
            return s.strip().rsplit(":", 1)[-1]
    if block.get("name") == "Read":
        p = inp.get("file_path")
        if isinstance(p, str) and p.replace(os.sep, "/").endswith("/SKILL.md"):
            parts = p.replace(os.sep, "/").split("/")
            if len(parts) >= 2 and parts[-2]:
                return parts[-2]
    return None


def scan(records, default_skill, messages, tools):
    """Fold one transcript's records into `messages` ({key: {skill, model, usage}}) and `tools`."""
    current = default_skill
    pending = {}  # tool_use id -> tool name
    for i, rec in enumerate(records):
        msg = rec.get("message") if isinstance(rec.get("message"), dict) else None
        if not msg:
            continue
        content = msg.get("content") if isinstance(msg.get("content"), list) else []
        if rec.get("type") == "assistant" or msg.get("role") == "assistant":
            model = msg.get("model") if isinstance(msg.get("model"), str) else None
            u = msg.get("usage") if isinstance(msg.get("usage"), dict) else None
            if u and model and model != "<synthetic>":
                key = msg.get("id") or rec.get("requestId") or f"line-{id(records)}-{i}"
                cur = usage_of(u)
                prev = messages.get(key)
                if prev is None:
                    messages[key] = {"skill": current, "model": model, "usage": cur}
                else:
                    for k in KINDS:
                        prev["usage"][k] = max(prev["usage"][k], cur[k])
            for b in content:
                if not isinstance(b, dict) or b.get("type") != "tool_use":
                    continue
                name = b.get("name") if isinstance(b.get("name"), str) else "unknown"
                if b.get("id") not in pending:
                    t = tools.setdefault(name, {"calls": 0, "result_chars": 0})
                    t["calls"] += 1
                    if isinstance(b.get("id"), str):
                        pending[b["id"]] = name
                s = skill_loaded(b)
                if s:
                    current = s
        else:
            for b in content:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    name = pending.get(b.get("tool_use_id"))
                    if name is None:
                        continue
                    c = b.get("content")
                    if isinstance(c, str):
                        n = len(c)
                    elif isinstance(c, list):
                        n = sum(len(x.get("text", "")) for x in c if isinstance(x, dict) and isinstance(x.get("text"), str))
                    else:
                        n = 0
                    tools[name]["result_chars"] += n


def load_prices(path):
    try:
        with open(path, "rb") as f:
            raw = f.read()
        data = json.loads(raw)
    except (OSError, ValueError):
        return None, None
    models = data.get("models") if isinstance(data, dict) else None
    return (models if isinstance(models, dict) else None), hashlib.sha256(raw).hexdigest()


def find_price(models, model):
    if not models:
        return None
    for name in (model, "anthropic/" + model):
        if isinstance(models.get(name), dict):
            return models[name]
    for entry in models.values():
        if isinstance(entry, dict) and model in (entry.get("aliases") or ()):
            return entry
    return None


def cost_of(usage, price):
    rates = {"input": price.get("input_usd_per_mtok"), "output": price.get("output_usd_per_mtok"),
             "cache_read": price.get("cache_read_usd_per_mtok"),
             "cache_write_5m": price.get("cache_write_usd_per_mtok"),
             "cache_write_1h": price.get("cache_write_1h_usd_per_mtok", price.get("cache_write_usd_per_mtok"))}
    total = 0.0
    for k in KINDS:
        if not usage[k]:
            continue
        r = rates[k]
        if not isinstance(r, (int, float)) or isinstance(r, bool):
            return None
        total += usage[k] * r / 1e6
    return total


def build(transcript, session_id, prices_path):
    messages, tools = {}, {}
    scan(read_lines(transcript), "none", messages, tools)
    for p in subagent_files(transcript, session_id):
        scan(read_lines(p), "subagent", messages, tools)
    models, sha = load_prices(prices_path)
    by_model, by_skill, unknown = {}, {}, []
    for m in messages.values():
        price = find_price(models, m["model"])
        cost = cost_of(m["usage"], price) if price else None
        if cost is None and m["model"] not in unknown:
            unknown.append(m["model"])
        for table, key in ((by_model, m["model"]), (by_skill, m["skill"])):
            row = table.setdefault(key, dict({k: 0 for k in KINDS}, cost_usd=0.0))
            for k in KINDS:
                row[k] += m["usage"][k]
            row["cost_usd"] += cost or 0.0
    for table in (by_model, by_skill):
        for row in table.values():
            row["cost_usd"] = round(row["cost_usd"], 6)
    return {"session": session_id, "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "prices_sha256": sha, "by_model": by_model, "by_skill": by_skill, "by_tool": tools,
            "total_usd": round(sum(r["cost_usd"] for r in by_model.values()), 6), "cost_unknown": sorted(unknown)}


def write_file(project, session_id, doc):
    folder = os.path.join(project, LOCAL, "costs")
    os.makedirs(folder, exist_ok=True)
    gi = os.path.join(folder, ".gitignore")
    if not os.path.exists(gi):
        with open(gi, "w", encoding="utf-8") as f:
            f.write("*\n")
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=1, sort_keys=True)
            f.write("\n")
        os.replace(tmp, os.path.join(folder, session_id + ".json"))
    finally:
        if os.path.exists(tmp):  # gone after a successful replace; removed when anything failed before it
            try:
                os.unlink(tmp)
            except OSError:
                pass


def stop():
    try:
        data = json.loads(sys.stdin.read())
    except ValueError:
        data = None
    if not isinstance(data, dict):
        return
    session_id, transcript, cwd = data.get("session_id"), data.get("transcript_path"), data.get("cwd")
    if not (isinstance(session_id, str) and isinstance(transcript, str) and isinstance(cwd, str)):
        return
    if not session_id or "/" in session_id or "\\" in session_id or session_id.startswith("."):
        return
    project = project_of(cwd)
    if not (os.path.isfile(os.path.join(project, "docs", "workbench", "state.md"))
            or os.path.isdir(os.path.join(project, LOCAL))):
        return
    if not os.path.isfile(transcript):
        return
    checkout = os.path.dirname(os.path.realpath(__file__))
    for _ in range(3):  # hooks/ -> claude-code/ -> adapters/ -> the checkout
        checkout = os.path.dirname(checkout)
    doc = build(transcript, session_id, os.path.join(checkout, "runtime", "prices.json"))
    write_file(project, session_id, doc)


def main(argv):
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    if argv[:1] != ["stop"]:
        print("openhora cost counter: usage: cost_counter.py stop", file=sys.stderr)
        return 0
    try:
        stop()
    except Exception as e:  # the hook never blocks or shows anything
        print(f"openhora cost counter: {type(e).__name__}: {e}; not written", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
