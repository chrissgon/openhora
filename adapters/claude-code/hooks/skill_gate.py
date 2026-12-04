#!/usr/bin/env python3
"""PreToolUse hook: at `small`, block a file edit until the skill the task file chose is loaded.

Usage: python3 skill_gate.py pre-tool        (the hook's JSON on standard input)
       python3 skill_gate.py --help

Reads <project>/.workbench-local/task.md and the last line of its gate.json. It blocks (exit 2, one line on
standard error) only when all of these hold: the task file exists; the last gate.json line is a GO record whose
task_sha256 is the sha256 of the task file's bytes; the task is at small; and `Skill:` names a skill other than
none. The skill counts as loaded when the session's transcript, or the main transcript when the session is a
subagent's, holds a Skill call for it or a Read of its SKILL.md. Every other case, and any error of the hook
itself, exits 0. It checks small only, and a Bash write passes. Standard library only.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

# The literals of the sizing spec, 2.2; the skill name is SKILL_RE's group 1.
LEVEL_RE = r"^Level:[ \t]*(small|standard|large)\b"
SKILL_RE = r"^Skill:[ \t]*(?:[A-Za-z0-9_-]+:)?([a-z0-9][a-z0-9-]*)[ \t]*$"
LOCAL = ".workbench-local"
SUBAGENT_RE = re.compile(r"^(?P<dir>.+)/(?P<session>[^/]+)/subagents/[^/]+\.jsonl$")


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


def last_record(path):
    try:
        with open(path, encoding="utf-8") as f:
            lines = [l for l in f.read().splitlines() if l.strip()]
        rec = json.loads(lines[-1])
    except (OSError, ValueError, IndexError):
        return None
    return rec if isinstance(rec, dict) else None


def transcripts(path):
    found = [path]
    m = SUBAGENT_RE.match(path.replace(os.sep, "/"))
    if m:
        found.append(f"{m.group('dir')}/{m.group('session')}.jsonl")
    return found


def loaded(paths, name):
    read_end = f"/skills/{name}/SKILL.md"
    for p in paths:
        try:
            f = open(p, encoding="utf-8", errors="replace")
        except OSError:
            continue
        with f:
            for raw in f:
                if "tool_use" not in raw:
                    continue
                try:
                    event = json.loads(raw)
                except ValueError:
                    continue
                content = (event.get("message") or {}).get("content") if isinstance(event, dict) else None
                for block in content if isinstance(content, list) else []:
                    if not isinstance(block, dict) or block.get("type") != "tool_use":
                        continue
                    inp = block.get("input") or {}
                    if block.get("name") == "Skill":
                        value = str(inp.get("skill") or inp.get("command") or "").lstrip("/")
                        value = value.split(":", 1)[1] if ":" in value else value
                        if value == name:
                            return True
                    elif block.get("name") == "Read" and str(inp.get("file_path") or "").endswith(read_end):
                        return True
    return False


def decide(data):
    """Return the stderr line to block with, or None to allow."""
    cwd = data.get("cwd") or os.getcwd()
    project = project_of(cwd)
    task = os.path.join(project, LOCAL, "task.md")
    if not os.path.isfile(task):
        return None
    tool_input = data.get("tool_input") or {}
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    if target:
        absolute = os.path.realpath(target if os.path.isabs(target) else os.path.join(cwd, target))
        if absolute.startswith(os.path.realpath(os.path.join(project, LOCAL)) + os.sep):
            return None
    with open(task, "rb") as f:
        raw = f.read()
    record = last_record(os.path.join(project, LOCAL, "gate.json"))
    if not record or record.get("result") != "GO" or record.get("task_sha256") != hashlib.sha256(raw).hexdigest():
        return None
    text = raw.decode("utf-8", errors="replace")
    level = re.search(LEVEL_RE, text, re.M)
    skill = re.search(SKILL_RE, text, re.M)
    if not level or level.group(1) != "small" or not skill or skill.group(1) == "none":
        return None
    name = skill.group(1)
    transcript = data.get("transcript_path")
    if transcript and loaded(transcripts(transcript), name):
        return None
    root = os.environ.get("CLAUDE_PLUGIN_ROOT")
    how = f"use the skill, or read {root}/skills/{name}/SKILL.md" if root else "use the skill, or read its SKILL.md"
    return (f"openhora: the task file chose the skill {name} at small; load it before you change a file "
            f"({how}), then make this change again.")


def main(argv):
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise ValueError("the hook's input is not a JSON object")
        line = decide(data)
    except Exception as e:  # fail open
        print(f"openhora skill hook: {e}; not checked", file=sys.stderr)
        return 0
    if line:
        print(line, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
