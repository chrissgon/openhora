#!/usr/bin/env python3
"""PreToolUse hook: at `small`, block a file edit until the skill the task file chose is loaded.

Usage: python3 skill_gate.py pre-tool        (the hook's JSON on standard input)
       python3 skill_gate.py --help

Reads <project>/.workbench-local/task.md and the last line of its gate.json. It blocks (exit 2, one line on
standard error) only when all of these hold: the task file exists; the last gate.json line is a GO record whose
task_sha256 is the sha256 of the task file's bytes; the task is at small; and `Skill:` names a skill other than
none. The skill counts as loaded when the session's transcript, the agent's own transcript (agent_transcript_path),
the main transcript when the session is a subagent's, or a subagent's transcript when the session is the main one,
holds a Skill call for it, a Read of its SKILL.md or the person's slash command for it. A target outside the
project is allowed. Every other case, and any error of the hook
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
MAX_SUBAGENT_FILES = 20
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


def transcripts(path, agent_path=None):
    """The transcripts to search: the one given, the agent's own when the input has it, the main one when the
    given one is a subagent's, and (bounded, newest first) the subagents' files when it is the main one."""
    found = [path]
    if agent_path and agent_path not in found:
        found.append(agent_path)
    norm = path.replace(os.sep, "/")
    m = SUBAGENT_RE.match(norm)
    if m:
        found.append(f"{m.group('dir')}/{m.group('session')}.jsonl")
    elif norm.endswith(".jsonl"):
        folder = os.path.join(norm[:-len(".jsonl")], "subagents")
        try:
            files = [os.path.join(folder, n) for n in os.listdir(folder) if n.endswith(".jsonl")]
            files.sort(key=lambda f: os.stat(f).st_mtime, reverse=True)
            found.extend(files[:MAX_SUBAGENT_FILES])
        except OSError:
            pass
    return found


def user_text(event):
    content = (event.get("message") or {}).get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(b.get("text") or "") for b in content if isinstance(b, dict))
    return ""


def loaded(paths, name):
    read_end = f"/skills/{name}/SKILL.md"
    for p in paths:
        try:
            f = open(p, encoding="utf-8", errors="replace")
        except OSError:
            continue
        with f:
            for raw in f:
                if "tool_use" not in raw and "command-name" not in raw:
                    continue
                try:
                    event = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(event, dict) and event.get("type") == "user" and re.search(
                        r"<command-name>/?(?:[A-Za-z0-9_-]+:)?" + re.escape(name) + r"</command-name>",
                        user_text(event)):
                    return True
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
        if not absolute.startswith(os.path.realpath(project) + os.sep):
            return None  # a file outside the project is not the task's change
    with open(task, "rb") as f:
        raw = f.read()
    record = last_record(os.path.join(project, LOCAL, "gate.json"))
    if not record or record.get("result") != "GO" or record.get("task_sha256") != hashlib.sha256(raw).hexdigest():
        return None
    text = raw.decode("utf-8", errors="replace").replace("\r\n", "\n")
    level = re.search(LEVEL_RE, text, re.M)
    skill = re.search(SKILL_RE, text, re.M)
    if not level or level.group(1) != "small" or not skill or skill.group(1) == "none":
        return None
    name = skill.group(1)
    transcript = data.get("transcript_path")
    if transcript and loaded(transcripts(transcript, data.get("agent_transcript_path")), name):
        return None
    root = os.environ.get("CLAUDE_PLUGIN_ROOT")
    how = f"use the skill, or read {root}/skills/{name}/SKILL.md" if root else "use the skill, or read its SKILL.md"
    return (f"openhora: the task file chose the skill {name} at small; load it before you change a file "
            f"({how}), then make this change again. "
            f"When the task file is not for the person's current request, run gate.py first.")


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
