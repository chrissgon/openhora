#!/usr/bin/env python3
"""Build the folder that Cloudflare publishes as the public website: the pages of site/, the demo and the response headers.

Usage:
  python3 scripts/build_site.py --out <dir>             write the website into <dir> (it must not exist, or be empty)
  python3 scripts/build_site.py --out <dir> --replace   first remove <dir> when it holds an earlier build of the website
  python3 scripts/build_site.py --help

What it does, with the standard library only:
  1. copies what of site/ is public: the pages and text files at its top, assets/ and fonts/. LEFT_OUT stays behind (the tests, the tools, the
     notes for contributors, the source of the stylesheets). A name of any other kind at the top of site/ is refused, so that nothing becomes
     public because nobody thought of it;
  2. builds the demo of the Interface page into <dir>/demo (scripts/build_demo.py);
  3. copies cloudflare/_headers, which Cloudflare reads and does not serve.

Prints one JSON line to stdout: {"out", "files", "total_bytes"}. Diagnostics go to stderr.
Exit codes: 0 built, 1 the build failed (the output folder is not usable), 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_demo  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"
HEADERS = REPO / "cloudflare" / "_headers"
FOLDERS = {"assets", "fonts"}
SUFFIXES = {".html", ".txt", ".xml"}
LEFT_OUT = {"README.md", "tests", "tools", "demo", "fonts/README.md", "assets/css/src"}      # demo: built here, never copied
MAX_FILES, MAX_BYTES = 20_000, 25 * 1024 * 1024      # Cloudflare's free plan: the files of a site, and one file


def public(site: Path = SITE) -> list:
    """The public files of the folder, relative, in order. ValueError for a name at its top that is of no known kind, and for a link."""
    out = []
    for top in sorted(site.iterdir()):
        if top.name in LEFT_OUT or top.name.startswith("."):
            continue
        if not (top.name in FOLDERS if top.is_dir() else top.suffix in SUFFIXES):
            raise ValueError(f"site/{top.name} is of no kind this build knows: name it in FOLDERS or SUFFIXES if it is public, in LEFT_OUT if it is not")
        for path in sorted(top.rglob("*")) if top.is_dir() else [top]:
            rel = path.relative_to(site)
            if path.is_symlink():
                raise ValueError(f"site/{rel.as_posix()} is a link: the website is made of plain files")
            hidden = any(part.startswith(".") for part in rel.parts)
            if path.is_file() and not hidden and not any(p.as_posix() in LEFT_OUT for p in (rel, *rel.parents)):
                out.append(rel)
    return out


def build(out: Path, replace: bool = False) -> dict:
    if out.exists() and not (out.is_dir() and not any(out.iterdir())):
        if not (replace and (out / "_headers").is_file() and (out / build_demo.MARKER.parent / build_demo.MARKER).is_file()):
            raise FileExistsError(f"{out} exists and is not empty: give another folder, or --replace for an earlier build of the website")
        shutil.rmtree(out)
    for rel in public():
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SITE / rel, out / rel)
    build_demo.build(out / "demo")
    shutil.copyfile(HEADERS, out / "_headers")
    files = [p for p in out.rglob("*") if p.is_file()]
    big = [p.relative_to(out).as_posix() for p in files if p.stat().st_size > MAX_BYTES]
    if big or len(files) > MAX_FILES:
        raise ValueError(f"over a limit of Cloudflare's free plan ({MAX_FILES} files, {MAX_BYTES} bytes a file): {len(files)} files, too big: {big}")
    return {"out": str(out), "files": len(files), "total_bytes": build_demo.size_of(out)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True, help="the folder to write the website into")
    parser.add_argument("--replace", action="store_true", help="remove an earlier build of the website first")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(build(Path(args.out).resolve(), args.replace)))
    except (OSError, ValueError) as e:
        print(f"build_site: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
