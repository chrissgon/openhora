#!/usr/bin/env python3
"""The skill-listing budget a pack needs in Claude Code, printed, or written into a settings file when asked.

Usage: python3 adapters/claude-code/listing_budget.py compute --pack <name>
       python3 adapters/claude-code/listing_budget.py apply --pack <name> [--mode print|write]
               [--scope project|local|user] [--project <dir>] [--dry-run]
       python3 adapters/claude-code/listing_budget.py undo [--dry-run]

Claude Code lists the installed skills to the model within a character budget, its bundled skills first, and
lists a skill past the budget by name only. The budget is the variable SLASH_COMMAND_TOOL_CHAR_BUDGET (the one
run-prompt.sh raises for eval runs); a settings file sets it for every session through its "env" object.

compute  the budget of a pack: the larger of 200000 (FIXED_BUDGET, the value the eval runs set) and the pack's
         need, which is each skill counted as the line `- openhora:<name>: <description>`, plus a margin of a
         quarter of that (at least 10000) for what the harness lists before the pack, rounded up to the next
         1000. The skills of the person's own machine are not counted: the installer cannot see the plugin and
         bundled skills that compete with the pack, and the fixed value leaves them room.
apply    print (the default of this script; the installer passes write) prints the line to add and the file it goes in, and writes nothing. write merges
         the value into the settings file of --scope: project (<dir>/.claude/settings.json, the default), local
         (<dir>/.claude/settings.local.json) or user (~/.claude/settings.json, the installer's default without --project). It keeps every
         other key, refuses a file that is not a JSON object, keeps a dated backup of a file it changes, never
         lowers a larger value the person set, and records what it wrote in installed/listing-budget.json
         inside this adapter (git-ignored).
undo     for each recorded write, puts back what was there before, only while the value is still the one
         written; a value changed since is left alone. Removes a file or folder it created and left empty.

`check`, a function and no command, is what scripts/doctor.py calls: whether the skill list of this machine
(and of a project) has room for the descriptions, by the rules Claude Code documents (code.claude.com/docs/en:
skills, settings, settings-reference, env-vars; read 2026-12-23). It only reads.

Prints one JSON object on stdout; the note for the person on stderr.
Exit codes: 0 ok, 1 a settings file refused (not JSON, not an object, or a value that is not a number) or not
writable, 2 usage.
"""
import argparse
import datetime
import errno
import json
import math
import os
import re
import shutil
import stat
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from select_skills import resolve  # noqa: E402
from validate import load_yaml, split_frontmatter  # noqa: E402

VAR = "SLASH_COMMAND_TOOL_CHAR_BUDGET"
RECORD = os.path.join(HERE, "installed", "listing-budget.json")
MARGIN_SHARE = 0.25
MARGIN_MIN = 10000
FIXED_BUDGET = 200000  # the lab's value (run-prompt.sh); maintainer decision 1 (2026-12-04), option a
ROUND_TO = 1000
SCOPES = {"project": ("project", "settings.json"), "local": ("project", "settings.local.json"),
          "user": ("home", "settings.json")}
LIST_CAP = 1536  # characters of one skill's text in the list (skillListingMaxDescChars)
NOT_COUNTED = ("Not counted: Claude Code's own skills, plugins installed another way, skills of a claude.ai account, older "
               "command files, and settings an organisation manages; the spare room is for them.")


class Refused(Exception):
    pass


def plugin_name():
    with open(os.path.join(HERE, "plugin.json"), encoding="utf-8") as f:
        return json.load(f)["name"]


def listing_line(name, description):
    return f"- {name}: {description}\n"


def need(chars):
    """The room `chars` characters of the list ask for: a margin for what is listed beside them, rounded up."""
    return math.ceil((chars + max(MARGIN_MIN, math.ceil(chars * MARGIN_SHARE))) / ROUND_TO) * ROUND_TO


def compute(pack, project=None):
    """The budget of a pack. `project` is accepted and not read: nothing outside the pack is counted."""
    prefix = plugin_name() + ":"
    names = resolve(pack=pack)
    chars = 0
    for name in names:
        fm, _ = split_frontmatter(os.path.join(ROOT, "skills", name, "SKILL.md"))
        description = str(((load_yaml(fm) if fm else None) or {}).get("description") or "").strip()
        chars += len(listing_line(prefix + name, description))
    if not names:
        return {"pack": pack, "skills": 0, "characters": 0, "margin": 0, "budget": 0}
    budget = max(FIXED_BUDGET, need(chars))
    return {"pack": pack, "skills": len(names), "characters": chars, "margin": budget - chars, "budget": budget}


def settings_path(scope, project):
    base, file = SCOPES[scope]
    folder = os.path.expanduser("~") if base == "home" else project
    return os.path.join(os.path.abspath(folder), ".claude", file) if folder else None


def read_settings(path):
    """(data, existed). Refuses a file that is not a JSON object or whose env is not an object."""
    if not os.path.exists(path):
        return {}, False
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        raise Refused(f"{path} could not be read as JSON ({e}); nothing was written. Fix it, add the line by hand, or run the installer with --listing-budget skip.")
    if not isinstance(data, dict) or not isinstance(data.get("env", {}), dict):
        raise Refused(f"{path} is not a JSON object with an \"env\" object; nothing was written.")
    return data, True


def as_number(value, path):
    try:
        return int(str(value).strip())
    except ValueError:
        raise Refused(f"{path} sets {VAR} to {value!r}, which is not a number; it was left as it is. Fix it, or run the installer with --listing-budget skip.")


def write_json(path, data):
    # A settings file may be a link (a dotfiles repository): write beside its target and keep the link.
    real = os.path.realpath(path)
    folder = os.path.dirname(real)
    fd, tmp = tempfile.mkstemp(prefix=".openhora-", dir=folder)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    if os.path.exists(real):
        shutil.copymode(real, tmp)
    else:
        os.chmod(tmp, 0o644)
    os.replace(tmp, real)


def backup(path):
    stamp = datetime.datetime.now().strftime("%Y%m%dT%H%M%S%f")
    dest = f"{path}.openhora-{stamp}.bak"
    shutil.copy2(path, dest)
    return dest


def load_record():
    if not os.path.isfile(RECORD):
        return []
    with open(RECORD, encoding="utf-8") as f:
        return json.load(f)


def save_record(entries):
    if entries:
        os.makedirs(os.path.dirname(RECORD), exist_ok=True)
        write_json(RECORD, entries)
    elif os.path.exists(RECORD):
        os.unlink(RECORD)
        if not os.listdir(os.path.dirname(RECORD)):
            os.rmdir(os.path.dirname(RECORD))


def line(budget):
    return f'"env": {{"{VAR}": "{budget}"}}'


def restore(path, data, entry):
    """Put back what was there before the recorded write. Returns the backup made, or None."""
    env = data.get("env", {})
    if entry["previous"] is None:
        env.pop(VAR, None)
    else:
        env[VAR] = entry.get("previous_raw", entry["previous"])  # the number stays a number
    if entry["created_env"] and not env:
        data.pop("env", None)
    if entry["created_file"] and not data:
        os.unlink(path)
        folder = os.path.dirname(path)
        if entry["created_dir"] and not os.listdir(folder):
            os.rmdir(folder)
        return None
    saved = backup(path)
    write_json(path, data)
    return saved


def apply(opts):
    result = compute(opts.pack)
    budget = result["budget"]
    result.update({"setting": VAR, "scope": opts.scope, "mode": opts.mode})
    if budget == 0:
        result.update({"file": None, "written": False})
        return result
    path = settings_path(opts.scope, opts.project)
    shown = path or os.path.join("<project>", ".claude", SCOPES[opts.scope][1])
    command = (f"bash adapters/claude-code/install.sh --pack {opts.pack} --listing-budget write "
               + ("--settings-scope user" if opts.scope == "user" else
                  f"--project {opts.project or '<project>'}" + (" --settings-scope local" if opts.scope == "local" else "")))
    result.update({"file": shown, "line": line(budget), "apply": command, "written": False})
    head = (f"The skill listing of pack '{opts.pack}' needs {budget} characters ({result['skills']} skills, "
            f"{result['characters']} characters, margin {result['margin']}); Claude Code reads it from {VAR}.")
    if opts.mode == "print":
        print(f"{head}\nNothing was written. To apply it, add this to the top-level object of {shown} "
              f"(or only the key and value inside its \"env\" object, if it has one):\n  {line(budget)}\n"
              f"or let the installer merge it, with a backup:\n  {command}", file=sys.stderr)
        return result
    if path is None:
        raise ValueError("--mode write with --scope project or local needs --project <dir>")
    data, existed = read_settings(path)
    env = data.get("env")
    current = None if env is None else env.get(VAR)
    entries = load_record()
    mine = next((e for e in entries if e["file"] == path), None)
    if mine and current is not None and str(current) == mine["value"]:
        baseline = mine  # the value there is ours: compare with what the person had before
    else:
        entries = [e for e in entries if e is not mine]  # not ours any more, if it ever was
        mine = None
        baseline = {"previous": None if current is None else str(current), "previous_raw": current,
                    "created_file": not existed,
                    "created_env": env is None, "created_dir": not os.path.isdir(os.path.dirname(path))}
    previous = baseline["previous"]
    if previous is not None and as_number(previous, path) >= budget:
        result["kept"] = previous
        if mine and not opts.dry_run:
            result["backup"] = restore(path, data, mine)
            save_record([e for e in entries if e is not mine])
        print(f"{head}\n{path} already allows {previous} characters: left as it is.", file=sys.stderr)
        return result
    result["file"] = path
    if opts.dry_run:
        result["would_write"] = str(budget)
        return result
    # The first write keeps the file as the person had it; a later one only replaces the value written before.
    result["backup"] = backup(path) if existed and not mine else None
    data.setdefault("env", {})[VAR] = str(budget)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    write_json(path, data)
    entry = {"file": path, "value": str(budget), "pack": opts.pack, **{k: baseline.get(k) for k in
             ("previous", "previous_raw", "created_file", "created_env", "created_dir")}}
    save_record([e for e in entries if e is not mine] + [entry])
    result["written"] = True
    print(f"{head}\nWritten into {path}" + (f" (backup: {result['backup']})." if result["backup"] else "."),
          file=sys.stderr)
    return result


def undo(opts):
    undone, left, kept = [], [], []
    for entry in load_record():
        path = entry["file"]
        if not os.path.exists(path):
            left.append({"file": path, "why": "the file no longer exists"})
            continue
        try:
            data, _ = read_settings(path)
        except Refused as e:
            left.append({"file": path, "why": str(e), "refused": True})
            kept.append(entry)
            continue
        if str(data.get("env", {}).get(VAR)) != entry["value"]:
            left.append({"file": path, "why": f"{VAR} was changed since it was written"})
            continue
        if opts.dry_run:
            undone.append({"file": path, "would_restore": entry["previous"]})
            kept.append(entry)
            continue
        undone.append({"file": path, "restored": entry["previous"], "backup": restore(path, data, entry)})
    if not opts.dry_run:
        save_record(kept)
    for item in left:
        print(f"Left {item['file']} as it is: {item['why'].rstrip('.')}.", file=sys.stderr)
    out = {}
    if undone:
        out["undone"] = undone
    if left:
        out["left"] = left
    return out


def _there(path):
    """Whether something is at path, a link whatever it leads to. A path that cannot be looked at raises OSError."""
    try:
        os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def _regular(path):
    """path, when it is a regular file: opening a FIFO or a device would hang or never end."""
    if not stat.S_ISREG(os.stat(path).st_mode):
        raise OSError(f"{path} is not a regular file")
    return path


def _json_object(path):
    with open(_regular(path), encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a JSON object")
    return data


def _settings_files(paths, problems):
    """[(path, data)] of the settings files that are there, in the order given."""
    out = []
    for path in dict.fromkeys(paths):
        try:
            if not _there(path):
                continue
            data = _json_object(path)
            if not isinstance(data.get("env", {}), dict):
                raise ValueError("env is not an object")
        except (OSError, ValueError, RecursionError):
            problems.append(f"{path} is not in a form the doctor can use: repair it (plain JSON, one object, and its \"env\", if there, an object)")
            continue
        out.append((path, data))
    return out


def _entries(folder, problems):
    """The names in a skills folder; [] when nothing is there."""
    try:
        return sorted(os.listdir(folder)) if _there(folder) else []
    except OSError:
        problems.append(f"the folder {folder} cannot be listed: repair it")
        return []


def _is_folder(path, problems, dangling):
    """Whether path is a folder or a link to one; a link that leads nowhere is kept in `dangling`."""
    try:
        return stat.S_ISDIR(os.stat(path).st_mode)
    except OSError as e:
        if os.path.islink(path) and e.errno in (errno.ENOENT, errno.ENOTDIR, errno.ELOOP):
            dangling.append(path)
        else:
            problems.append(f"{path} cannot be looked at: repair it")
        return False


def _loose_header(header):
    """The keys the list needs, from a header outside the workbench's small parser (a nested map, a text on several
    lines): the key at the start of a line, with the lines under it joined."""
    out = {}
    for key in ("description", "when_to_use", "disable-model-invocation"):
        m = re.search(rf"^{key}:[ \t]*(.*(?:\n(?:[ \t].*)?)*)", header, re.M)
        if m:
            text = re.sub(r"^[>|][-+0-9]*[ \t]*(?=\n)", "", m.group(1))
            out[key] = " ".join(text.split()).strip("\"'")
    return out


def _odd_header(header):
    """Whether a one-line value of the header is one YAML refuses: a plain text that holds `: `, or a quoted one with
    more after its closing quote."""
    for value in re.findall(r"^[A-Za-z_-]+:[ \t]+(\S.*)$", header, re.M):
        value = value.split(" #")[0].rstrip()
        if value[0] in "\"'":
            end = re.match(r'"(?:[^"\\]|\\.)*"|\'(?:[^\']|\'\')*\'', value)
            if end and end.end() < len(value):
                return True
        elif value[0] not in "[{>|&*!#" and (": " in value or value.endswith(":")):
            return True
    return False


def _skill_text(path, cap, unsure, odd):
    """The text a skill is listed with ("" for its name alone); None when it is not listed."""
    try:
        header, body = split_frontmatter(_regular(path))
    except (OSError, ValueError):
        unsure.append(path)
        return ""
    if header is None and body.lstrip("\ufeff").startswith("---"):  # a header that is not closed, or a mark before it
        unsure.append(path)
        return ""
    try:
        meta = load_yaml(header) if header else {}
    except Exception:  # noqa: BLE001  (the parser's message holds the file's text: never shown)
        meta = _loose_header(header)
        if "description" not in meta:
            unsure.append(path)
            return ""
    if "description" not in meta and re.search(r"^(?:\{|[\"']?description[\"']?[ \t]*:)", header or "", re.M):
        unsure.append(path)
        return ""
    if header and _odd_header(header):
        odd.append(path)
    elif re.match(r"true\b", str(meta.get("disable-model-invocation")), re.I):
        return None
    text = str(meta.get("description") or "").strip() or next((s.strip() for s in body.splitlines() if s.strip()), "")
    return " ".join(t for t in (text, str(meta.get("when_to_use") or "").strip()) if t)[:cap]


def _plugin_skills(path, plugin, manifest, problems, dangling):
    """[(name, folder)] of a plugin: skills/<name>, the folders its manifest adds, or the one skill at its root."""
    extra = manifest.get("skills")
    extra = [e for e in (extra if isinstance(extra, list) else [extra]) if isinstance(e, str) and (e == "." or e.startswith("./"))]
    default, out = os.path.join(path, "skills"), []
    if not extra and not _there(default):
        extra = ["."]
    for folder in [default] + [os.path.normpath(os.path.join(path, e)) for e in extra]:
        if _there(os.path.join(folder, "SKILL.md")):
            out.append((f"{plugin}:{os.path.basename(folder)}" if folder != path else f"{plugin}:{plugin}", folder))
            continue
        if folder == path and "skills" not in manifest:
            continue
        for skill in _entries(folder, problems):
            sub = os.path.join(folder, skill)
            if _is_folder(sub, problems, dangling) and _there(os.path.join(sub, "SKILL.md")):
                out.append((f"{plugin}:{skill}", sub))
    return out


def _listed(folders, personal, overrides, cap, problems, unsure, odd, dangling):
    """(the lines of the list, whether any skill was found, the plugins' names). A personal skill hides a project's of the same name, and
    a folder reached twice counts once; a plugin's skills are apart, under the plugin's name."""
    lines, personal_names, targets, plugin_names, plugins, found = [], set(), set(), set(), set(), False

    def add(name, folder, override=None):
        if override in ("off", "user-invocable-only"):
            return
        text = "" if override == "name-only" else _skill_text(os.path.join(folder, "SKILL.md"), cap, unsure, odd)
        if text is not None:
            lines.append(listing_line(name, text) if text else f"- {name}\n")

    for folder in folders:
        for entry in _entries(folder, problems):
            path = os.path.join(folder, entry)
            if (entry.lower() == "synced" or not _is_folder(path, problems, dangling)
                    or os.path.realpath(path) in targets):
                continue
            manifest = os.path.join(path, ".claude-plugin", "plugin.json")
            try:
                if _there(manifest):
                    try:
                        data = _json_object(manifest)
                    except (OSError, ValueError, RecursionError):
                        problems.append(f"{manifest} cannot be read as a JSON object: repair it")
                        data = {}
                    plugin = str(data.get("name") or entry)
                    plugins.add(plugin)
                    skills = _plugin_skills(path, plugin, data, problems, dangling)
                    for name, sub in skills:
                        if name not in plugin_names:
                            plugin_names.add(name)
                            add(name, sub)
                    found = found or bool(skills)
                elif (not _there(os.path.join(path, "SKILL.md")) or entry in personal_names
                      or entry.split(":")[0] == "anthropic-skills"):
                    continue
                else:
                    found = True
                    if folder == personal:
                        personal_names.add(entry)
                    add(entry, path, overrides.get(entry))
                targets.add(os.path.realpath(path))
            except OSError:
                problems.append(f"{path} cannot be looked at: repair it")
    return lines, found, plugins


def _main_checkout(root):
    """The main checkout of a linked git worktree; None when root is not one."""
    try:
        with open(_regular(os.path.join(root, ".git")), encoding="utf-8") as f:
            folder = os.path.join(root, f.read().partition("gitdir:")[2].strip())
        with open(_regular(os.path.join(folder, "commondir")), encoding="utf-8") as f:
            common = os.path.realpath(os.path.join(folder, f.read().strip()))
    except (OSError, ValueError):
        return None
    return os.path.dirname(common) if os.path.basename(common) == ".git" else None


def _up_to_root(project):
    """The project folder and each parent up to the repository root; the folder alone outside a repository."""
    chain = [project]
    while not os.path.lexists(os.path.join(chain[-1], ".git")):
        parent = os.path.dirname(chain[-1])
        if parent == chain[-1]:
            return [project]
        chain.append(parent)
    return chain


def _whole_number(value):
    """A whole number above 0, in the spellings Claude Code documents (200000, 200_000, 2e5); None for anything else."""
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,15}(_[0-9]{1,15}){0,5}|[0-9]{1,15}(\.[0-9]{1,15})?[eE]\+?[0-9]{1,2}", text):
        return None
    number = float(text) if "e" in text.lower() else int(text)
    return int(number) if number > 0 and number == int(number) else None


def _state(chars, room):
    return "short" if chars > room else "tight" if room < need(chars) else "fits"


def check(project=None, environ=None):
    """Whether the skill list has room for the descriptions: what scripts/doctor.py prints. Reads only."""
    environ = os.environ if environ is None else environ
    home = environ.get("HOME") or os.path.expanduser("~")
    config = os.path.abspath(environ.get("CLAUDE_CONFIG_DIR") or os.path.join(home, ".claude"))
    personal, user_file = os.path.join(config, "skills"), os.path.join(config, "settings.json")
    result = {"state": "not-known", "detail": "", "skills": 0, "characters": 0, "room": None, "room_from": None,
              "folders": [], "notes": [NOT_COUNTED]}
    chain, files = [], [user_file]
    if project is None:
        result["notes"].append("Only the personal installation was looked at; add --project <dir> to look at a project's too.")
    else:
        project = os.path.realpath(project)
        if not os.path.isdir(project):
            result.update(detail=f"the project folder {project} is not there", fix="give --project a folder that is there")
            return result
        chain = _up_to_root(project)
        main = _main_checkout(chain[-1])
        local_home = main or chain[-1]
        if os.path.realpath(local_home) == os.path.realpath(home):
            local_home = project
        if main and not os.path.isdir(os.path.join(chain[-1], ".claude", "skills")):
            chain = chain + [main]
        files += [os.path.join(project, ".claude", "settings.json"), os.path.join(local_home, ".claude", "settings.local.json")]

    bad_settings, problems, unsure, odd, dangling = [], [], [], [], []
    value, source = environ.get(VAR), "the shell" if VAR in environ else None
    overrides, enabled, cap, share = {}, {}, LIST_CAP, False
    for path, data in _settings_files(files, bad_settings):  # lowest precedence first
        if VAR in data.get("env", {}):
            value, source = data["env"][VAR], path
        if isinstance(data.get("skillOverrides"), dict):
            overrides.update(data["skillOverrides"])
        if isinstance(data.get("enabledPlugins"), dict):
            enabled.update(data["enabledPlugins"])
        if type(data.get("skillListingMaxDescChars")) is int and data["skillListingMaxDescChars"] > 0:
            cap = data["skillListingMaxDescChars"]
        share = share or "skillListingBudgetFraction" in data
    room = None
    if source and not bad_settings:
        room = _whole_number(value)
        if room is None:
            said = "to nothing" if value == "" else f"to {str(value)[:40]!r}, which is not a whole number above 0"
            bad_settings.append(f"{source} sets {VAR} {said}, so the doctor cannot tell the room: set it to a number")

    folders = {}
    for folder in [personal] + [os.path.join(d, ".claude", "skills") for d in chain]:
        folders.setdefault(os.path.realpath(folder), folder)
    lines, found, plugins = _listed(list(folders.values()), personal, overrides, cap, problems, unsure, odd, dangling)
    count, chars = len(lines), sum(len(text) for text in lines)
    wanted, about = need(chars), "at least" if unsure else "about"
    result.update(skills=count, characters=chars, folders=list(folders.values()), room=room,
                  room_from=source if room is not None else None)
    if dangling:
        result["notes"].append(f"Links that lead nowhere: {', '.join(dangling)}. A checkout was likely moved or deleted: "
                               "install again.")
    other = environ.get("CLAUDE_SKILLS_DIR")
    if other and os.path.realpath(other) not in folders:
        result["notes"].append(f"CLAUDE_SKILLS_DIR names {other}: Claude Code does not document reading it, so it was not counted.")

    if odd:
        result["notes"].append(f"The header of these files may not be valid, and Claude Code then ignores the description: {', '.join(odd)}. "
                               "Put the text in quotes.")
    off = sorted(p for p in plugins if any(v is False and k.split("@")[0] == p for k, v in enabled.items()))
    if off:
        result["notes"].append(f"Your settings turn off a plugin of this name, and it was counted all the same: {', '.join(off)}.")
    if environ.get("CLAUDE_CONFIG_DIR"):
        result["notes"].append(f"CLAUDE_CONFIG_DIR is set, so {config} was looked at; the installer uses ~/.claude.")

    if not bad_settings and not problems and not unsure and not chars:
        result.update(state="none", detail=("every skill found is hidden from the model" if found else "no skill was found")
                      + f", in {', '.join(folders.values())}")
        result["notes"].remove(NOT_COUNTED)
        return result
    if unsure:  # a text that cannot be read takes at most the cap: the answer stands when both ends give the same one
        most = chars + len(unsure) * (cap + len(": "))
        result["notes"].append("The doctor could not read the description in these files, and counted the names only (the "
                               "skills themselves may be fine): " + ", ".join(unsure) + ".")
    if not bad_settings and room is not None and _state(chars, room) == "short":
        result.update(state="short", detail=f"the skills ({count:,}) need {about} {chars:,} characters and {source} gives {room:,}: "
                                            "some are listed by name only, the least used first")
        result["notes"] += [f"Not looked at: {text}." for text in problems]
    elif bad_settings or problems:
        wrong = bad_settings + problems
        more = f" (and {len(wrong) - 1:,} more like it)" if len(wrong) > 1 else ""
        result.update(detail=wrong[0] + more, fix="repair what is named, then run the doctor again")
        return result
    elif room is None:
        part = "the share your settings give (skillListingBudgetFraction)" if share else "1%"
        result.update(state="not-set", detail=f"{VAR} is not set; the skills ({count:,}) need {about} {chars:,} characters. The "
                      f"room then depends on the model ({part} of its context, 8,000 characters when unknown) and is "
                      "shared with Claude Code's own skills, so some may be listed by name only")
    elif unsure and _state(chars, room) != _state(most, room):
        wanted = need(most)
        result.update(detail=f"the skills ({count:,}) need between {chars:,} and {most:,} characters and {source} gives {room:,}: "
                             "the doctor cannot tell whether they fit")
    elif _state(chars, room) == "tight":
        result.update(state="tight", detail=f"the skills ({count:,}) need {about} {chars:,} characters of {room:,} ({source}): they fit, but under {wanted:,} "
                                            "there is little room for what is not counted")
    else:
        result.update(state="fits", detail=f"the skills ({count:,}) need {about} {chars:,} characters of {room:,} ({source})")
        return result
    target = source if source and source != "the shell" else (
        os.path.join(project, ".claude", "settings.json") if project else user_file)
    budget = max(FIXED_BUDGET, wanted)
    result["fix"] = (f"set {VAR} to \"{budget}\" in {target}" if target == source else
                     f"add {line(budget)} to {target} (or only the key and value inside its \"env\" object, if it has one)"
                     ) + ", then start a new session"
    return result


class Parser(argparse.ArgumentParser):
    def error(self, message):
        print(f"Error: {message}. See --help.", file=sys.stderr)
        sys.exit(2)


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    parser = Parser(add_help=False)
    parser.add_argument("command", choices=("compute", "apply", "undo"))
    parser.add_argument("--pack", default="default")
    parser.add_argument("--mode", choices=("print", "write"), default="print")
    parser.add_argument("--scope", choices=tuple(SCOPES), default="project")
    parser.add_argument("--project")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("-h", "--help", action="store_true")
    opts = parser.parse_args(argv)
    if opts.help:
        print(__doc__)
        return 0
    try:
        if opts.command == "compute":
            out = compute(opts.pack)
        elif opts.command == "undo":
            out = undo(opts)
        else:
            if opts.mode == "write" and opts.scope != "user" and not opts.project:
                parser.error("--mode write needs --project <dir> (or --scope user)")
            out = apply(opts)
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"Error: {e}; nothing more was written. Run the installer with --listing-budget skip to leave the budget out.",
              file=sys.stderr)
        return 1
    except Refused as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    print(json.dumps(out))
    return 1 if any(item.get("refused") for item in out.get("left", [])) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
