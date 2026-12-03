#!/usr/bin/env python3
"""The delegation hook of the Claude Code adapter (spec DLG, section 5.5, decision D-2).

Usage (the harness runs these from hooks/hooks.json, with the event's JSON on standard input):
  python3 delegation_hook.py pre-tool | post-tool | subagent-start | subagent-stop | session-start --plugin-root <build/<pack>>

The implementer is the agent type `<plugin name>:implementer`. The harness resolves a spelling of a type by
lowercasing it and removing white space, dashes and `_`, so the hook compares that normalised form (NFKC, then the
same removal) and not the raw string.

pre-tool    The subagent tool (`Agent`, `Task` in older versions), for the implementer only. It denies the start when
            the prompt names no brief, when more than 4 briefs are named, when a named brief is not a regular file
            under <project>/docs/workbench/tasks/, when a brief fails core-task-brief's check_brief.py (the checker's
            problems are the reason), when the call sets `isolation`, `resume` or a `cwd` other than the project,
            or when the check cannot run or does not finish in 45 s in all (fail closed). An allowed start stores the
            SHA-256 of docs/workbench/state.md under the tool-use id and under the agent's `name`.
            `SendMessage`: denied when it is sent to a recorded implementer (by name or agent id): a started
            implementer is not given new work; start a new one from a brief.
subagent-start  The harness gives the resolved agent type: an implementer that has no allowed start recorded is
            reported (this event cannot block). A recorded start is linked to the agent id. Every subagent also gets, as the
            additionalContext of the SubagentStart output, `The environment variable WORKBENCH_ROOT is set to <path>.` with
            the literal path, when the path is known (a valid set value, or derived as below); nothing when it is unknown.
            Limit: this event cannot see $CLAUDE_ENV_FILE, so when session-start stayed silent because the env file held
            another WORKBENCH_ROOT, or because a derived value could not be exported (no env file, or an unwritable one),
            subagents are still told the path of the workbench this hook belongs to; their shell then holds no such variable.
post-tool   After the call (also on failure): compares the hash, stored by project, and reports a change, or the lack
            of a record, to the session and the person. A launch in the background (`status: async_launched`) keeps
            the record under the agent id.
subagent-stop  For a background implementer: the same comparison when the agent stops.
session-start  Exports WORKBENCH_ADAPTER=claude-code through $CLAUDE_ENV_FILE when the variable is not set.
            WORKBENCH_ROOT SET and non-empty in the hook's environment (one line, no control characters): the hook gives the
            session, as the additionalContext of the SessionStart output, `The environment variable WORKBENCH_ROOT is
            set to <path>.`, and exports it (shlex-quoted; best effort, the sentence does not depend on the export). The
            value must be an absolute path (at most 4096 characters, no control characters) of a folder that holds the
            flow walker script (runtime/flow_walk.py, a regular file). Empty or invalid: nothing is said or exported.
            WORKBENCH_ROOT UNSET: the folder is derived from the plugin root by the exact relation build.py creates (see
            derive_root) and checked like a set value; the sentence is then given only when the export line was written
            or the env file already holds the same value (no env file, or one that cannot be written: nothing is said).
            In both cases, an env file that already sets WORKBENCH_ROOT to another value, or in a form that cannot be read,
            gets nothing written and nothing said. A set value is never replaced.

Everything else is left alone: no output, exit 0. Standard library only. OPENHORA_HOOK_STATE_DIR replaces the folder that
holds the records (tests); the same checks apply to it.
"""
import argparse
import hashlib
import json
import os
import re
import shlex
import stat
import subprocess
import sys
import tempfile
import time
import unicodedata

AGENT_TOOLS = ("Agent", "Task")
STATE_FILE = os.path.join("docs", "workbench", "state.md")
TASKS_DIR = os.path.join("docs", "workbench", "tasks")
BRIEF_PATH = re.compile(r"[^\s\"'`()<>,;:*\[\]{}#|]*docs/workbench/tasks/[A-Za-z0-9][A-Za-z0-9._-]*\.md")
ADAPTER_ID = "claude-code"
MAX_BRIEFS = 4
TOTAL_DEADLINE = 45
STALE_SECONDS = 24 * 3600
CLAIM_SECONDS = 120


class StateError(Exception):
    pass


def normalise(text):
    text = unicodedata.normalize("NFKC", str(text)).lower()
    return "".join(c for c in text if not (c.isspace() or c == "_" or unicodedata.category(c) == "Pd"))


def plugin_name(plugin_root):
    try:
        with open(os.path.join(plugin_root, ".claude-plugin", "plugin.json"), encoding="utf-8") as fh:
            return str(json.load(fh)["name"])
    except (OSError, ValueError, KeyError):
        return "openhora"


def is_implementer(kind, plugin_root):
    if not isinstance(kind, str):
        return False
    if not plugin_root:
        return normalise(kind).endswith(":implementer")
    return normalise(kind) == normalise("%s:implementer" % plugin_name(plugin_root))


# --- the records -------------------------------------------------------------------------------------------------

def state_dir():
    folder = os.environ.get("OPENHORA_HOOK_STATE_DIR")
    if not folder:
        uid = os.getuid() if hasattr(os, "getuid") else "user"
        folder = os.path.join(tempfile.gettempdir(), "openhora-hook-%s" % uid)
    os.makedirs(folder, mode=0o700, exist_ok=True)
    info = os.lstat(folder)
    if not stat.S_ISDIR(info.st_mode):
        raise StateError("%s is not a folder (or is a link)" % folder)
    if hasattr(os, "getuid") and info.st_uid != os.getuid():
        raise StateError("%s is not owned by the current user" % folder)
    if info.st_mode & 0o077:
        raise StateError("%s is accessible to others (mode %o)" % (folder, info.st_mode & 0o777))
    return folder


def record_path(kind, key):
    return os.path.join(state_dir(), hashlib.sha256(("%s:%s" % (kind, key)).encode("utf-8")).hexdigest() + ".json")


def put(kind, key, data):
    path = record_path(kind, key)
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh)


def get(kind, key):
    try:
        with open(record_path(kind, key), encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def drop(kind, key):
    try:
        os.unlink(record_path(kind, key))
    except OSError:
        pass


def sweep(folder):
    now = time.time()
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        try:
            if name.endswith(".json") and now - os.path.getmtime(path) > STALE_SECONDS:
                os.unlink(path)
        except OSError:
            pass


def unclaimed_start(session_id):
    """The oldest stored start of this session, under CLAIM_SECONDS old, that no agent id is linked to yet:
    (tool_use_id, record) or None."""
    if not isinstance(session_id, str) or not session_id:
        return None  # an absent or empty session id never matches
    folder, best = state_dir(), None
    now = time.time()
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            mtime = os.path.getmtime(path)
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or now - mtime > CLAIM_SECONDS or data.get("session_id") != session_id:
            continue
        if data.get("kind") == "start" and not data.get("agent_id") and data.get("tool_use_id"):
            if best is None or mtime < best[0]:
                best = (mtime, data)
    return (best[1]["tool_use_id"], best[1]) if best else None


def state_hash(project):
    try:
        with open(os.path.join(project, STATE_FILE), "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()
    except FileNotFoundError:
        return "absent"
    except OSError as err:
        return "unreadable: %s" % err.__class__.__name__


# --- output ------------------------------------------------------------------------------------------------------

CURRENT_CALL = None  # the tool-use id of the start being checked: a denied call leaves a marker


def deny(reason):
    if CURRENT_CALL:
        try:
            put("denied", CURRENT_CALL, {"kind": "denied"})
        except (OSError, StateError):
            pass
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))
    return 0


def report(event_name, message, context=True):
    out = {"systemMessage": message}
    if context:
        out["hookSpecificOutput"] = {"hookEventName": event_name, "additionalContext": message}
    print(json.dumps(out))
    return 0


CHANGED = ("%s changed while the implementer ran. The implementer never writes it. Do not walk on: tell the person "
           "what changed (git diff, or the file as it is now) and wait until they have looked." % STATE_FILE)
NO_RECORD = ("%s could not be compared: no record of its hash from the start of this implementer exists (it was lost, "
             "or the start was not checked). Do not walk on: ask the person to look at the file." % STATE_FILE)
HEAD = ("The implementer starts only from a brief that passes core-task-brief's checker. Write the brief with "
        "core-task-brief at docs/workbench/tasks/<task>-<step>.md, fix what is listed, and start the implementer "
        "again with that path in its prompt.\n")


# --- the checks --------------------------------------------------------------------------------------------------

def check_one(brief, project, skills_dir, deadline):
    """None when the brief passes, else the text to give the session."""
    script = os.path.join(skills_dir, "core-task-brief", "scripts", "check_brief.py")
    if not os.path.isfile(script):
        return "the checker %s is not installed (is core-task-brief in the installed pack?)" % script
    left = deadline - time.monotonic()
    if left <= 0:
        return "the checks did not finish within %d s" % TOTAL_DEADLINE
    try:
        run = subprocess.run([sys.executable, script, "--brief", brief, "--project", project, "--skills-dir", skills_dir],
                             capture_output=True, text=True, timeout=left, cwd=project)
    except subprocess.TimeoutExpired:
        return "the checks did not finish within %d s" % TOTAL_DEADLINE
    except (OSError, subprocess.SubprocessError) as err:
        return "the checker could not run (%s)" % err.__class__.__name__
    if run.returncode in (0, 1):
        try:
            verdict = json.loads(run.stdout)
        except ValueError:
            return "the checker printed no verdict"
        if run.returncode == 0 and verdict.get("ok") is True:
            return None
        problems = verdict.get("problems")
        if run.returncode == 1 and isinstance(problems, list) and problems:
            return "\n".join("- %s" % p for p in problems)
        return "the checker's verdict could not be read"
    return "the checker could not run (exit %s): %s" % (run.returncode, run.stderr.strip()[:300])


def pre_tool(event, plugin_root):
    tool_input = event.get("tool_input") or {}
    prompt = tool_input.get("prompt")
    project = os.path.realpath(event.get("cwd") or os.getcwd())
    tool_use_id = event.get("tool_use_id")
    if not isinstance(prompt, str) or not isinstance(tool_use_id, str) or not tool_use_id:
        return deny(HEAD + "The call carries no prompt or no tool-use id, so no brief could be checked.")
    if tool_input.get("isolation"):
        return deny("The implementer works in the project folder itself, on the current branch: start it without `isolation`.")
    if tool_input.get("resume"):
        return deny("A started implementer is not resumed: start a new one from a brief.")
    where = tool_input.get("cwd")
    if where and os.path.realpath(str(where)) != project:
        return deny("The implementer works in the project folder (%s): start it without a different `cwd`." % project)
    paths = []
    for found in BRIEF_PATH.findall(prompt):
        if found not in paths:
            paths.append(found)
    if not paths:
        return deny(HEAD + "No brief path (docs/workbench/tasks/<name>.md) was found in the prompt.")
    if len(paths) > MAX_BRIEFS:
        return deny(HEAD + "The prompt names %d briefs; at most %d are checked." % (len(paths), MAX_BRIEFS))
    skills_dir = os.path.join(plugin_root, "skills")
    tasks = os.path.join(project, TASKS_DIR) + os.sep
    deadline = time.monotonic() + TOTAL_DEADLINE
    problems = []
    for rel in paths:
        brief = os.path.realpath(rel if os.path.isabs(rel) else os.path.join(project, rel))
        if not brief.startswith(tasks):
            problems.append("%s:\nthe brief must be a file of %s" % (rel, os.path.join(project, TASKS_DIR)))
        elif not os.path.isfile(brief):
            problems.append("%s:\nthe brief is not a regular file" % rel)
        else:
            found = check_one(brief, project, skills_dir, deadline)
            if found:
                problems.append("%s:\n%s" % (rel, found))
    if problems:
        return deny(HEAD + "\n".join(problems))
    try:
        sweep(state_dir())
        data = {"kind": "start", "tool_use_id": tool_use_id, "project": project, "hash": state_hash(project),
                "session_id": event.get("session_id")}
        name = tool_input.get("name")
        if isinstance(name, str) and name:
            data["name"] = name
            put("impl", normalise(name), {"kind": "impl"})
        put("tool", tool_use_id, data)
    except (OSError, StateError) as err:
        return deny(HEAD + "The hash of %s could not be stored (%s), so the run could not be watched." % (STATE_FILE, err))
    return 0


def send_message(event):
    to = (event.get("tool_input") or {}).get("to")
    if not isinstance(to, str) or not to:
        return 0
    try:
        known = get("impl", normalise(to))
    except StateError as err:
        return deny("The delegation hook cannot read its records (%s), so a message to an agent is not allowed." % err)
    if known:
        return deny("`%s` is an implementer that was started from a brief: it is not given new work by message. Start a "
                    "new implementer from a (rewritten) brief that passes core-task-brief's checker." % to)
    return 0


def post_tool(event):
    tool_use_id = event.get("tool_use_id")
    name = event.get("hook_event_name") or "PostToolUse"
    known = isinstance(tool_use_id, str) and tool_use_id
    if known and get("denied", tool_use_id) is not None:
        drop("denied", tool_use_id)
        return 0  # the start was refused: nothing ran, nothing to compare
    stored = get("tool", tool_use_id) if known else None
    if stored is None:
        return report(name, NO_RECORD)
    response = event.get("tool_response")
    response = response if isinstance(response, dict) else {}
    agent_id = response.get("agentId") or stored.get("agent_id")
    drop("tool", tool_use_id)
    if agent_id:
        put("impl", normalise(agent_id), {"kind": "impl"})
    if response.get("status") == "async_launched":
        if not agent_id:
            return report(name, "The implementer was launched in the background and its agent id is unknown, so %s "
                          "cannot be compared when it stops. Do not walk on until the person has looked at it." % STATE_FILE)
        put("agent", agent_id, {"project": stored["project"], "hash": stored["hash"], "async": True})
        return 0  # the run is watched when the agent stops
    if agent_id:
        put("agent", agent_id, {"done": True})
    if state_hash(stored["project"]) == stored["hash"]:
        return 0
    return report(name, CHANGED)


UNCHECKED_START = ("This implementer started with no checked brief behind it (no allowed start is recorded for it). "
                   "Implementer: stop now and change nothing; say that you were started without a checked brief. "
                   "Session and person: do not walk on; start the implementer again from a brief that passes "
                   "core-task-brief's checker.")


def subagent_start(event, plugin_root):
    """The records and the unchecked-start report are unchanged; every subagent also gets the workbench path, as
    additionalContext, when it is known (the subagent's shell may not hold the variable)."""
    try:
        root = known_root(plugin_root)[0]  # first and on its own: an error here must not lose the records or the report
    except Exception:
        root = None
    unchecked = start_records(event, plugin_root)
    sentence = ROOT_SENTENCE % root if root else None
    if unchecked is None and sentence is None:
        return 0
    out = {}
    if unchecked is not None:
        out["systemMessage"] = unchecked
    out["hookSpecificOutput"] = {"hookEventName": "SubagentStart",
                                 "additionalContext": "\n".join(m for m in (unchecked, sentence) if m)}
    print(json.dumps(out))
    return 0


def start_records(event, plugin_root):
    """Links an allowed start to its agent. Returns the text to report when an implementer has no allowed start, else None."""
    agent_id = event.get("agent_id")
    if not is_implementer(event.get("agent_type"), plugin_root):
        return None
    if agent_id and get("agent", agent_id) is not None:
        return None  # already linked (the call's post event came first): never overwrite it
    claimed = unclaimed_start(event.get("session_id"))
    if claimed is None or not agent_id:
        return UNCHECKED_START
    tool_use_id, record = claimed
    record["agent_id"] = agent_id
    put("tool", tool_use_id, record)
    put("agent", agent_id, {"project": record["project"], "hash": record["hash"], "async": False})
    put("impl", normalise(agent_id), {"kind": "impl"})
    return None


def subagent_stop(event, plugin_root):
    agent_id = event.get("agent_id")
    if not is_implementer(event.get("agent_type"), plugin_root) or not agent_id:
        return 0
    stored = get("agent", agent_id)
    if stored is None:
        return report("SubagentStop", NO_RECORD, context=False)
    if not stored.get("async"):
        return 0  # a foreground run is compared when the call returns
    drop("agent", agent_id)
    if state_hash(stored["project"]) == stored["hash"]:
        return 0
    return report("SubagentStop", CHANGED, context=False)


MAX_ROOT = 4096
ROOT_SENTENCE = "The environment variable WORKBENCH_ROOT is set to %s."


def clean_path(value):
    """The value when it is one clean line, an absolute path of at most MAX_ROOT characters, and a workbench folder
    (holds the flow walker script), else None: the path is data, and the sentence states it as a fact."""
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_ROOT or not os.path.isabs(value):
        return None
    if any(unicodedata.category(c)[0] == "C" or unicodedata.category(c) in ("Zl", "Zp") for c in value):
        return None
    try:
        return value if stat.S_ISREG(os.lstat(os.path.join(value, "runtime", "flow_walk.py")).st_mode) else None
    except (OSError, ValueError):
        return None


UNKNOWN = object()


def env_file_value(target, name):
    """What the env file last assigns to `name`: None (never), the value, or UNKNOWN (set in a form that cannot be read,
    or the file cannot be read). Handles `export`, `declare -x` and several assignments on one line (best effort)."""
    try:
        with open(target, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return UNKNOWN
    found = None
    for line in lines:
        if name not in line:
            continue
        try:
            tokens = shlex.split(line, comments=True)
        except ValueError:
            found = UNKNOWN
            continue
        for token in tokens:
            if token.startswith(name + "="):
                found = token[len(name) + 1:]
            elif token == name:
                found = UNKNOWN
    return found


def append_lines(target, text):
    """Append `text` to the env file, after a newline when the file does not end in one. Raises OSError."""
    with open(target, "a+", encoding="utf-8") as fh:
        fh.seek(0, os.SEEK_END)
        if fh.tell() > 0:
            fh.seek(fh.tell() - 1)
            if fh.read(1) != "\n":
                fh.write("\n")
        fh.write(text)


HOOKS_TAIL = ("adapters", "claude-code", "hooks")


def derive_root(plugin_root):
    """The workbench folder W the running hook belongs to, or None. The only relation used is the one build.py lays out:
    the plugin root is W/adapters/claude-code/build/<pack>, its `hooks` is a link to W/adapters/claude-code/hooks, and the
    running script is that folder's delegation_hook.py. Every part is checked; nothing is searched or guessed, and the
    result must pass the same check as a set WORKBENCH_ROOT (clean_path)."""
    try:
        if not isinstance(plugin_root, str) or not os.path.isabs(plugin_root):
            return None
        link = os.path.join(plugin_root, "hooks")
        if not os.path.islink(link):
            return None
        hooks = os.path.realpath(link)
        if os.path.realpath(__file__) != os.path.join(hooks, "delegation_hook.py"):
            return None  # the link leads to other code than the one running
        parts = hooks.split(os.sep)
        if tuple(parts[-3:]) != HOOKS_TAIL:
            return None
        workbench = os.sep.join(parts[:-3])
        if os.path.dirname(os.path.realpath(plugin_root)) != os.path.join(workbench, "adapters", "claude-code", "build"):
            return None
        return clean_path(workbench or None)
    except (OSError, ValueError):
        return None


def known_root(plugin_root):
    """(path, derived): a valid set WORKBENCH_ROOT, or, when it is unset, the folder derived from the plugin root; else
    (None, False)."""
    given = os.environ.get("WORKBENCH_ROOT")
    if given is None:
        root = derive_root(plugin_root)
        return root, root is not None
    return clean_path(given), False


def session_start(plugin_root=None):
    target = os.environ.get("CLAUDE_ENV_FILE")
    if target and not os.environ.get("WORKBENCH_ADAPTER"):
        try:
            append_lines(target, "export WORKBENCH_ADAPTER=%s\n" % ADAPTER_ID)
        except OSError:
            pass
    root, derived = known_root(plugin_root)  # set by the person: valid or nothing, never replaced; unset: derived or nothing
    if root is None:
        return 0  # nothing valid to say or export
    exported = False  # the env file holds the export (written now, or the same value already there)
    if target:
        current = env_file_value(target, "WORKBENCH_ROOT")
        if current is UNKNOWN or (current is not None and current != root):
            return 0  # never state a value the session's shell may not hold
        exported = current is not None
        if current is None:
            try:
                append_lines(target, "export WORKBENCH_ROOT=%s\n" % shlex.quote(root))
                exported = True
            except OSError:
                pass  # for a set value the export is best effort: commands inherit the process environment anyway
    if derived and not exported:
        return 0  # a derived value is in no process environment: without the export the sentence would state a falsehood
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "SessionStart",
        "additionalContext": ROOT_SENTENCE % root}}))
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("event", choices=("pre-tool", "post-tool", "subagent-start", "subagent-stop", "session-start"))
    parser.add_argument("--plugin-root", default=os.environ.get("CLAUDE_PLUGIN_ROOT"))
    opts = parser.parse_args(argv)
    if opts.event == "session-start":
        return session_start(opts.plugin_root)
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0  # no readable event: nothing is known about the call, so nothing is blocked
    if not isinstance(event, dict):
        return 0
    root = opts.plugin_root
    try:
        if opts.event == "subagent-start":
            return subagent_start(event, root)
        if opts.event == "subagent-stop":
            return subagent_stop(event, root)
        tool = event.get("tool_name")
        tool_input = event.get("tool_input")
        if opts.event == "pre-tool" and tool == "SendMessage":
            return send_message(event)
        if tool not in AGENT_TOOLS:
            return 0
        kind = tool_input.get("subagent_type") if isinstance(tool_input, dict) else None
        if not is_implementer(kind, root):
            return 0
        if opts.event == "pre-tool":
            global CURRENT_CALL
            CURRENT_CALL = event.get("tool_use_id") if isinstance(event.get("tool_use_id"), str) else None
            return deny("The delegation hook has no plugin root.") if not root else pre_tool(event, root)
        return post_tool(event)
    except Exception as err:  # fail closed on the implementer: a start nobody checked is not allowed
        if opts.event == "pre-tool":
            return deny("The delegation hook failed (%s: %s), so the brief was not checked." % (err.__class__.__name__, err))
        return report("PostToolUse", "The delegation hook failed (%s), so %s was not compared. Do not walk on until the "
                      "person has looked at it." % (err.__class__.__name__, STATE_FILE)) if opts.event == "post-tool" else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
