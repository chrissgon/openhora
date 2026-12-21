#!/usr/bin/env python3
"""Reads the frontmatter of the skills next to this one (standard library only).

gate.py and verify.py use it to know which skill writes which path, which skills are step skills and which of them
the installed pack holds. It runs from the skills folder of a checkout and from an installed copy, where the
repository's scripts/ folder does not exist, so the few helpers it needs are copied here: the YAML subset parser
and `split_frontmatter` of scripts/validate.py, `first_sentence` of scripts/skill_catalog.py and the pack rule of
scripts/select_skills.py. A test keeps each copy equal to its original. It has one command,
`python3 frontmatter.py installed <name>`, which says whether a skill is installed and where its SKILL.md is.
"""
import fnmatch
import os
import re

DOES_MAX = 200
PREAMBLE = "Use this skill first, before"
LISTS = ("outputs", "updates", "side_effects")
SELECTOR = "select_skills"


# ---- copied from scripts/validate.py ----------------------------------------------------------------------------

def _scalar(v):
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        return [] if not inner else [_scalar(x) for x in inner.split(",")]
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v


def parse_yaml_subset(text):
    lines = text.splitlines()
    return _parse_map(lines, 0, len(lines), 0)[0]


def _indent(s):
    return len(s) - len(s.lstrip(" "))


def _parse_map(lines, start, end, indent):
    out = {}
    i = start
    while i < end:
        raw = lines[i]
        if not raw.strip() or raw.lstrip().startswith("#"):
            i += 1
            continue
        if _indent(raw) < indent:
            break
        if _indent(raw) > indent:
            raise ValueError(f"unexpected indentation at line {i + 1}: {raw!r}")
        if ":" not in raw:
            raise ValueError(f"expected key: value at line {i + 1}: {raw!r}")
        key, _, rest = raw.strip().partition(":")
        rest = rest.strip()
        if rest in (">", "|", ">-", "|-"):
            j = i + 1
            block = []
            while j < end and (not lines[j].strip() or _indent(lines[j]) > indent):
                block.append(lines[j].strip())
                j += 1
            sep = " " if rest.startswith(">") else "\n"
            out[key] = sep.join(b for b in block if b).strip()
            i = j
        elif rest == "":
            j = i + 1
            while j < end and not lines[j].strip():
                j += 1
            if j < end and lines[j].strip().startswith("- "):
                items = []
                while j < end and (not lines[j].strip() or lines[j].strip().startswith("- ")):
                    if lines[j].strip():
                        items.append(_scalar(lines[j].strip()[2:]))
                    j += 1
                out[key] = items
                i = j
            elif j < end and _indent(lines[j]) > indent:
                out[key], i = _parse_map(lines, j, end, _indent(lines[j]))
            else:
                out[key] = None
                i = j
        else:
            out[key] = _scalar(rest)
            i += 1
    return out, i


FENCE_RE = re.compile(r"^---[ \t]*$", re.M)


def split_frontmatter(content):
    """(frontmatter text or None, body) of the text of a SKILL.md."""
    if not content.startswith("---\n"):
        return None, content
    m = FENCE_RE.search(content, 4)
    if m is None:
        return None, content
    return (content[4:m.start()].rstrip("\n") if m.start() > 4 else ""), content[m.end():]


# ---- the skills -------------------------------------------------------------------------------------------------

def read(path):
    """The frontmatter of a SKILL.md as a dict ({} when it has none or cannot be read)."""
    try:
        with open(path, encoding="utf-8") as f:
            content = f.read()
        text, _ = split_frontmatter(content)
        data = parse_yaml_subset(text) if text else {}
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def one_line(text):
    return re.sub(r"\s+", " ", str(text)).strip()


def as_list(value):
    if isinstance(value, list):
        return [str(v) for v in value if str(v).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def skills(folder):
    """{name: {description, area, kind, outputs, updates, side_effects}} for every subfolder with a SKILL.md."""
    found = {}
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return found
    for name in names:
        path = os.path.join(folder, name, "SKILL.md")
        if not os.path.isfile(path):
            continue
        data = read(path)
        meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
        entry = {"description": one_line(data.get("description") or ""), "area": meta.get("area"),
                 "kind": meta.get("kind")}
        for key in LISTS:
            entry[key] = as_list(meta.get(key))
        found[name] = entry
    return found


def covers(item, path):
    """True when the artifact item of a skill (`outputs` or `updates`) matches the path (contracts/project-layout.md).

    A `<placeholder>` stands for one path part; an item ending in `/` covers everything below it, placeholders or not.
    """
    parts = re.split(r"<[^<>/]+>", item)
    pattern = "[^/]+".join(re.escape(p) for p in parts) + (".*" if item.endswith("/") else "")
    return re.fullmatch(pattern, path, re.S) is not None


def one_line_catalog(text):
    """Copied from scripts/skill_catalog.py: a pipe would break the catalog grammar."""
    text = re.sub(r"\s+", " ", str(text).replace("\\|", "|")).strip()
    parts = re.split(r"(`[^`]*`)", text)
    return "".join(p.replace("|", "\\|") if p.startswith("`") and p.endswith("`") and len(p) > 1 else p.replace("|", "/")
                   for p in parts)


def first_sentence(text, limit=DOES_MAX):
    """Copied from scripts/skill_catalog.py: the first sentence, at most `limit` characters, cut on a word."""
    text = one_line_catalog(text)
    match = re.search(r"(?<=[.!?])\s", text)
    if match:
        text = text[:match.start()]
    if len(text) <= limit:
        return text
    cut = text[:limit - 3]
    if text[limit - 3] != " " and " " in cut:
        cut = cut[:cut.rindex(" ")]
    return cut.rstrip(" ,;:") + "..."


def short_text(description):
    """The description without its preamble: one that opens `Use this skill first, before` starts at the first word
    `when` or `whenever` after that opening, with that letter in upper case."""
    text = one_line(description)
    if text.startswith(PREAMBLE):
        m = re.search(r"\b(when(?:ever)?)\b", text[len(PREAMBLE):], re.I)
        if m:
            text = text[len(PREAMBLE) + m.start():]
            text = text[0].upper() + text[1:]
    return text


def list_line(name, area, description):
    """A line of the short list of gate.py."""
    return f"- {name} ({area}): {first_sentence(short_text(description))}"


def in_pack(skills_folder):
    """(names, pack): the skills of the pack, or (None, "") outside a checkout.

    A checkout is a folder whose parent holds `packs/` and `scripts/select_skills.py`. The pack is the variable
    WORKBENCH_PACK, else `default`; a person who installed another pack sets it. The names follow the rule of
    scripts/select_skills.py: the patterns of packs/<pack>.txt, then the `!` exclusions.
    """
    parent = os.path.dirname(os.path.realpath(skills_folder))
    packs = os.path.join(parent, "packs")
    marker = os.path.join(parent, "scripts", SELECTOR + ".py")  # a marker of a checkout: only its existence is read
    if not os.path.isdir(packs) or not os.path.isfile(marker):
        return None, ""
    pack = os.environ.get("WORKBENCH_PACK") or "default"
    path = os.path.join(packs, pack + ".txt")
    if not re.fullmatch(r"[a-z0-9-]+", pack) or not os.path.isfile(path):
        return None, ""
    include, exclude = [], []
    with open(path, encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            (exclude if s.startswith("!") else include).append(s.lstrip("!"))
    catalog = skills(skills_folder)

    def matches(pattern, name):
        if pattern.startswith("area:"):
            return catalog[name]["area"] == pattern[5:]
        return fnmatch.fnmatchcase(name, pattern)

    chosen = {n for n in catalog if any(matches(p, n) for p in include)}
    chosen -= {n for n in catalog if any(matches(p, n) for p in exclude)}
    return chosen, pack


def installed(skills_folder, name):
    """The path of the SKILL.md of an installed skill, or None.

    Installed means the file exists and the skill is in the pack (`in_pack`), or, outside a checkout, is any sibling.
    """
    if not re.fullmatch(r"[a-z0-9-]+", name):
        return None
    path = os.path.join(skills_folder, name, "SKILL.md")
    if not os.path.isfile(path):
        return None
    names, _ = in_pack(skills_folder)
    if names is not None and name not in names:
        return None
    return os.path.abspath(path)


def main(argv=None):
    """`installed <name>`: print `installed: <path of SKILL.md>` (exit 0) or `not installed: <name>` (exit 1)."""
    import argparse
    parser = argparse.ArgumentParser(
        prog="frontmatter.py",
        description="Library of gate.py and verify.py: reads the frontmatter of the skills next to it. Its one "
                    "command is `installed <name>`: it prints `installed: <absolute path of the skill's SKILL.md>` "
                    "and exits 0 when the skill is in the pack (any sibling folder outside a checkout), else prints "
                    "`not installed: <name>` and exits 1.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("installed", help="is this skill installed, and where is its SKILL.md").add_argument("name")
    args = parser.parse_args(argv)
    skills_folder = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
    path = installed(skills_folder, args.name)
    if path is None:
        print(f"not installed: {args.name}")
        return 1
    print(f"installed: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
