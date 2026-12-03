#!/usr/bin/env python3
"""The delegation hook of the Claude Code adapter (spec DLG, section 5.5, decision D-2).

Usage (the harness runs these from hooks/hooks.json, with the event's JSON on standard input):
  python3 delegation_hook.py pre-tool      --plugin-root <build/<pack>>
  python3 delegation_hook.py post-tool     --plugin-root <build/<pack>>
  python3 delegation_hook.py session-start --plugin-root <build/<pack>>

pre-tool    Only for the subagent tool (`Agent`, `Task` in older versions) with the namespaced agent type of the
            workbench's implementer (`<plugin name>:implementer`). Finds the brief path in the prompt (a path that
            ends `docs/workbench/tasks/<name>.md`), runs core-task-brief's check_brief.py on it with
            --skills-dir <plugin root>/skills, and denies the start when there is no brief path, when a brief
            fails (the checker's problems are the reason), or when the check cannot run (it fails closed). When
            the start is allowed, it stores the hash of docs/workbench/state.md under the tool-use id.
post-tool   For the same call: compares the hash with the stored one and, when it differs, reports it to the
            session and the person; the session is told not to walk on until the person has looked. The file is
            hashed by content, so it does not matter whether it is ignored by git, already modified, or absent.
session-start  Exports WORKBENCH_ADAPTER=claude-code through $CLAUDE_ENV_FILE when the variable is not set.
            It never blocks.

Every other agent type and every other tool is left untouched: no output, exit 0. Standard library only.
OPENHORA_HOOK_STATE_DIR replaces the folder that holds the stored hashes (tests; default: a folder of the user under the
temporary folder).
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time

AGENT_TOOLS = ("Agent", "Task")
STATE_FILE = os.path.join("docs", "workbench", "state.md")
BRIEF_PATH = re.compile(r"[^\s\"'`()<>,;\[\]{}#|]*docs/workbench/tasks/[A-Za-z0-9][A-Za-z0-9._-]*\.md")
ADAPTER_ID = "claude-code"
CHECK_TIMEOUT = 60
STALE_SECONDS = 24 * 3600


def plugin_name(plugin_root):
    try:
        with open(os.path.join(plugin_root, ".claude-plugin", "plugin.json"), encoding="utf-8") as fh:
            return str(json.load(fh)["name"])
    except (OSError, ValueError, KeyError):
        return "openhora"


def state_dir():
    folder = os.environ.get("OPENHORA_HOOK_STATE_DIR")
    if not folder:
        uid = os.getuid() if hasattr(os, "getuid") else "user"
        folder = os.path.join(tempfile.gettempdir(), "openhora-hook-%s" % uid)
    os.makedirs(folder, mode=0o700, exist_ok=True)
    return folder


def record_path(tool_use_id):
    return os.path.join(state_dir(), hashlib.sha256(tool_use_id.encode("utf-8")).hexdigest() + ".json")


def state_hash(project):
    path = os.path.join(project, STATE_FILE)
    try:
        with open(path, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()
    except FileNotFoundError:
        return "absent"
    except OSError as err:
        return "unreadable: %s" % err.__class__.__name__


def sweep(folder):
    now = time.time()
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        try:
            if name.endswith(".json") and now - os.path.getmtime(path) > STALE_SECONDS:
                os.unlink(path)
        except OSError:
            pass


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))
    return 0


def check_one(brief, project, skills_dir):
    """None when the brief passes, else the text to give the session."""
    script = os.path.join(skills_dir, "core-task-brief", "scripts", "check_brief.py")
    if not os.path.isfile(script):
        return "the checker %s is not installed (is core-task-brief in the installed pack?)" % script
    try:
        run = subprocess.run([sys.executable, script, "--brief", brief, "--project", project, "--skills-dir", skills_dir],
                             capture_output=True, text=True, timeout=CHECK_TIMEOUT, cwd=project)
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
    prompt = (event.get("tool_input") or {}).get("prompt")
    project = event.get("cwd") or os.getcwd()
    tool_use_id = event.get("tool_use_id")
    head = ("The implementer starts only from a brief that passes core-task-brief's checker. Write the brief with "
            "core-task-brief at docs/workbench/tasks/<task>-<step>.md, fix what is listed, and start the "
            "implementer again with that path in its prompt.\n")
    if not isinstance(prompt, str) or not isinstance(tool_use_id, str) or not tool_use_id:
        return deny(head + "The call carries no prompt or no tool-use id, so no brief could be checked.")
    paths = []
    for found in BRIEF_PATH.findall(prompt):
        if found not in paths:
            paths.append(found)
    if not paths:
        return deny(head + "No brief path (docs/workbench/tasks/<name>.md) was found in the prompt.")
    skills_dir = os.path.join(plugin_root, "skills")
    problems = []
    for rel in paths:
        brief = rel if os.path.isabs(rel) else os.path.join(project, rel)
        found = check_one(brief, project, skills_dir)
        if found:
            problems.append("%s:\n%s" % (rel, found))
    if problems:
        return deny(head + "\n".join(problems))
    try:
        folder = state_dir()
        sweep(folder)
        with open(record_path(tool_use_id), "w", encoding="utf-8") as fh:
            json.dump({"project": project, "hash": state_hash(project)}, fh)
    except OSError as err:
        return deny(head + "The hash of %s could not be stored (%s), so the run could not be watched." % (STATE_FILE, err))
    return 0


def post_tool(event):
    tool_use_id = event.get("tool_use_id")
    if not isinstance(tool_use_id, str) or not tool_use_id:
        return 0
    try:
        path = record_path(tool_use_id)
        with open(path, encoding="utf-8") as fh:
            stored = json.load(fh)
        os.unlink(path)
    except (OSError, ValueError):
        return 0
    project = event.get("cwd") or stored.get("project") or os.getcwd()
    if state_hash(project) == stored.get("hash"):
        return 0
    message = ("%s changed while the implementer ran. The implementer never writes it. Do not walk on: tell the "
               "person what changed (git diff, or the file as it is now) and wait until they have looked." % STATE_FILE)
    print(json.dumps({
        "systemMessage": message,
        "hookSpecificOutput": {"hookEventName": event.get("hook_event_name") or "PostToolUse",
                               "additionalContext": message}}))
    return 0


def session_start():
    target = os.environ.get("CLAUDE_ENV_FILE")
    if target and not os.environ.get("WORKBENCH_ADAPTER"):
        try:
            with open(target, "a", encoding="utf-8") as fh:
                fh.write("export WORKBENCH_ADAPTER=%s\n" % ADAPTER_ID)
        except OSError:
            pass
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("event", choices=("pre-tool", "post-tool", "session-start"))
    parser.add_argument("--plugin-root", default=os.environ.get("CLAUDE_PLUGIN_ROOT"))
    opts = parser.parse_args(argv)
    if opts.event == "session-start":
        return session_start()
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0  # no readable event: nothing is known about the call, so nothing is blocked
    if not isinstance(event, dict) or event.get("tool_name") not in AGENT_TOOLS:
        return 0
    tool_input = event.get("tool_input")
    kind = tool_input.get("subagent_type") if isinstance(tool_input, dict) else None
    if not opts.plugin_root:
        return deny("The delegation hook has no plugin root.") if opts.event == "pre-tool" and kind and str(kind).endswith(":implementer") else 0
    if kind != "%s:implementer" % plugin_name(opts.plugin_root):
        return 0
    try:
        return pre_tool(event, opts.plugin_root) if opts.event == "pre-tool" else post_tool(event)
    except Exception as err:  # fail closed on the implementer: a start nobody checked is not allowed
        if opts.event == "pre-tool":
            return deny("The delegation hook failed (%s: %s), so the brief was not checked." % (err.__class__.__name__, err))
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
