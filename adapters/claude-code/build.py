#!/usr/bin/env python3
"""Build an installable Claude Code plugin for one pack.

Usage: python3 adapters/claude-code/build.py [--pack <name>] [--prune] [--dry-run]
       python3 adapters/claude-code/build.py --clean [--dry-run]

Creates build/<pack>/ inside this adapter:
  .claude-plugin/plugin.json   copied from plugin.json
  skills/<name>                one symlink per selected skill into ../../skills; core-project-init is a copy holding harness.json (adapter.json's instruction_imports)
  shared/references            one symlink into ../../shared, so that a skill's
                               ../../shared/references/<file> resolves by the installed path
  agents/<name>.md             core agents merged with overrides/<name>.yaml

--prune   after the build, remove the builds of every other pack (install.sh does this: one pack
          is installed at a time, and an old build would keep skills the new pack dropped)
--clean   remove every build and exit (install.sh --uninstall does this)

The build folder is ignored by git; the adapter tracks no symlinks. Default pack: default.
Prints one JSON line. Exit codes: 0 ok, 2 usage error (unknown pack or option, a flag without its value).
"""
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from select_skills import resolve  # noqa: E402

CORE_AGENTS = os.path.join(ROOT, "agents")
CORE_SKILLS = os.path.join(ROOT, "skills")
OVERRIDES = os.path.join(HERE, "overrides")
MANIFEST = os.path.join(HERE, "adapter.json")
DATA_SKILL = "core-project-init"
IMPORT_FILE_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\.md")


def harness_data(manifest=MANIFEST):
    """{"instruction_imports": [...]} from adapter.json, or None when the file or the key is missing."""
    if not os.path.isfile(manifest):
        return None
    with open(manifest, encoding="utf-8") as f:
        imports = json.load(f).get("instruction_imports")
    if imports is None:
        return None
    if not isinstance(imports, list):
        raise ValueError("must be a list")
    seen = set()
    for e in imports:
        if not isinstance(e, dict) or set(e) != {"file", "line"} \
                or not isinstance(e["file"], str) or not isinstance(e["line"], str):
            raise ValueError("each entry must be an object with exactly the string keys file and line")
        file, line = e["file"], e["line"]
        if not IMPORT_FILE_RE.fullmatch(file) or file.upper() == "AGENTS.MD":
            raise ValueError(f"file {file!r} must be a plain *.md name other than AGENTS.md")
        if not line.strip() or len(line.strip()) > 200 or "\r" in line or "\n" in line:
            raise ValueError("line must be one non-empty line of at most 200 characters")
        if "AGENTS.md" not in line:
            raise ValueError("line must contain AGENTS.md")
        if file in seen:
            raise ValueError(f"file {file!r} appears twice")
        seen.add(file)
    return {"instruction_imports": imports}


def place_skill(name, skills_out, data):
    """Link skill `name` into skills_out; core-project-init is copied, holding harness.json, when `data` is set."""
    src, dst = os.path.join(CORE_SKILLS, name), os.path.join(skills_out, name)
    if data and name == DATA_SKILL:
        def skip(d, names):
            top = os.path.realpath(d) == os.path.realpath(src)
            out = [n for n in names if n in ("__pycache__", ".DS_Store") or n.endswith(".pyc")]
            if top:
                out += [n for n in names if n == "evals"]
            if os.path.realpath(d) == os.path.realpath(os.path.join(src, "scripts")):
                out += [n for n in names if n == "tests"]
            return out
        shutil.copytree(src, dst, ignore=skip)
        with open(os.path.join(dst, "harness.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(data, indent=2) + "\n")
        return True
    os.symlink(os.path.relpath(src, skills_out), dst)
    return False


def read_overrides(name):
    p = os.path.join(OVERRIDES, f"{name}.yaml")
    if not os.path.isfile(p):
        return []
    with open(p, encoding="utf-8") as f:
        return [l.rstrip("\n") for l in f if l.strip() and not l.lstrip().startswith("#")]


def build_agents(out_dir, dry):
    built = []
    if not os.path.isdir(CORE_AGENTS):
        return built
    for fn in sorted(os.listdir(CORE_AGENTS)):
        if not fn.endswith(".md"):
            continue
        with open(os.path.join(CORE_AGENTS, fn), encoding="utf-8") as f:
            content = f.read()
        if not content.startswith("---\n"):
            raise ValueError(f"{fn} has no frontmatter")
        end = content.find("\n---", 4)
        fm, body = content[4:end], content[end + 4:]
        extra = read_overrides(fn[:-3])
        merged = fm.rstrip("\n") + ("\n" + "\n".join(extra) if extra else "") + "\n"
        built.append({"agent": fn[:-3], "overrides": len(extra)})
        if not dry:
            with open(os.path.join(out_dir, fn), "w", encoding="utf-8") as f:
                f.write(f"---\n{merged}---{body}")
    return built


def remove_builds(build_root, keep, dry):
    """Remove every entry of build/ except `keep`; returns the names removed. Links are unlinked, never followed."""
    removed = []
    if not os.path.isdir(build_root):
        return removed
    for name in sorted(os.listdir(build_root)):
        if name == keep:
            continue
        path = os.path.join(build_root, name)
        removed.append(name)
        if dry:
            continue
        if os.path.islink(path) or not os.path.isdir(path):
            os.unlink(path)
        else:
            shutil.rmtree(path)
    return removed


def main(argv):
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    pack, dry = "default", "--dry-run" in argv
    known = ("--pack", "--prune", "--clean", "--dry-run")
    unknown = [a for i, a in enumerate(argv) if a not in known and not (i > 0 and argv[i - 1] == "--pack")]
    if unknown:
        print(f"Error: unknown option {unknown[0]!r}. See --help.", file=sys.stderr)
        return 2
    if "--clean" in argv:
        removed = remove_builds(os.path.join(HERE, "build"), None, dry)
        if not dry and os.path.isdir(os.path.join(HERE, "build")):
            os.rmdir(os.path.join(HERE, "build"))
        print(json.dumps({"dry_run": dry, "cleaned": removed}))
        return 0
    if "--pack" in argv:
        i = argv.index("--pack")
        if i + 1 >= len(argv):
            print("Error: --pack needs a value.", file=sys.stderr)
            return 2
        pack = argv[i + 1]
    try:
        names = resolve(pack=pack)
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    # resolve() accepts only a known pack name made of [a-z0-9-]; this check keeps the rmtree below
    # inside build/ even if that rule changes.
    build_root = os.path.realpath(os.path.join(HERE, "build"))
    out = os.path.join(HERE, "build", pack)
    if os.path.dirname(os.path.realpath(out)) != build_root or os.path.islink(out):
        print(f"Error: pack {pack!r} would build outside {build_root}.", file=sys.stderr)
        return 2
    try:
        data = harness_data()
    except ValueError as e:
        print(f"Error: adapter.json instruction_imports: {e}", file=sys.stderr)
        return 2
    copied = []
    if not dry:
        shutil.rmtree(out, ignore_errors=True)
        os.makedirs(os.path.join(out, ".claude-plugin"))
        os.makedirs(os.path.join(out, "skills"))
        os.makedirs(os.path.join(out, "agents"))
        shutil.copy(os.path.join(HERE, "plugin.json"), os.path.join(out, ".claude-plugin", "plugin.json"))
        for n in names:
            if place_skill(n, os.path.join(out, "skills"), data):
                copied.append(n)
        os.makedirs(os.path.join(out, "shared"))
        os.symlink(os.path.relpath(os.path.join(ROOT, "shared", "references"), os.path.join(out, "shared")),
                   os.path.join(out, "shared", "references"))
    agents = build_agents(os.path.join(out, "agents"), dry)
    pruned = remove_builds(build_root, pack, dry) if "--prune" in argv else []
    print(json.dumps({"dry_run": dry, "pack": pack, "output": os.path.relpath(out, ROOT), "skills": len(names),
                      "shared": ["references"], "copied": copied, "agents": agents, "pruned": pruned}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
