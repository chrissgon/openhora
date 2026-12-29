#!/usr/bin/env python3
"""Compare the website at two addresses, path by path: the status, where a redirect goes, the type and the headers of each answer.

Usage:
  python3 scripts/compare_sites.py --old https://openhora.dev --new https://<test address>
  python3 scripts/compare_sites.py --help

It asks both addresses for every file this checkout publishes (scripts/build_site.py, built into a temporary folder), for each page by its clean
address, for the redirects and the not-found page, and for the files that are left out. It only reads: GET requests, nothing is sent.
What is meant to differ between Netlify (--old) and Cloudflare (--new) is in EXPECTED, each with its reason; anything else is a difference.
It also says which files the new address serves with other bytes than this checkout: run it at the commit that was published.

Prints one line for each difference and a JSON line with the counts. Exit codes: 0 no difference, 1 a difference or an address that does not
answer, 2 usage error.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import http.client
import json
import sys
import tempfile
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site  # noqa: E402

AGENT = "openhora-site-check/1.0"      # a plain name: Cloudflare refuses the default name of some libraries
HEADERS = ("content-security-policy", "x-content-type-options", "referrer-policy", "x-robots-tag", "strict-transport-security", "cache-control",
           "access-control-allow-origin", "speculation-rules")      # the last one: a setting of Cloudflare (Speed Brain) adds it, and it is meant to be off
TEST_ADDRESS = ".workers.dev"      # it sends one more "noindex" than the site does (cloudflare/_headers)
EXPECTED = {
    "clean": "the address with .html now redirects to the clean one",
    "left-out": "a file for contributors, public today and left out of the new site",
    "case": "the new address does not forgive capital letters",
}
TIMEOUT = 30


def paths(out: Path) -> list:
    """[(path, what may differ or None, the file or None)] for a built website."""
    asked = []
    for file in sorted(p for p in out.rglob("*") if p.is_file() and p.name != "_headers"):
        rel = "/" + file.relative_to(out).as_posix()
        if file.name == "index.html":
            folder = rel[:-len("index.html")]
            asked += [(folder, None, file), (rel, "clean", None)] + ([(folder[:-1], None, None)] if folder != "/" else [])
        elif rel == "/404.html":      # not a page to ask for: a path that does not exist shows it
            asked += [("/no-such-page", None, None), ("/no/such/page", None, None), ("/demo/no-such-page", None, None)]
        elif file.suffix == ".html":
            asked += [(rel[:-len(".html")], None, file), (rel, "clean", None), (rel[:-len(".html")] + "/", None, None)]
        else:
            asked.append((rel, None, file))
    asked += [("/" + p.relative_to(build_site.SITE).as_posix(), "left-out", None) for name in sorted(build_site.LEFT_OUT - {"demo"})
              for p in [build_site.SITE / name, *sorted((build_site.SITE / name).rglob("*"))] if p.is_file()]
    return asked + [("/Proof", "case", None), ("/_headers", None, None), ("/assets/", None, None)]


def ask(base: str, path: str) -> dict:
    """{"status", "to", "type", "headers", "body"} of one GET, with no redirect followed."""
    url = urllib.parse.urlsplit(base)
    make = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
    link = make(url.netloc, timeout=TIMEOUT)
    try:
        link.request("GET", urllib.parse.quote(path), headers={"User-Agent": AGENT})
        got = link.getresponse()
        body = got.read()
        said = {k: ", ".join(got.headers.get_all(k) or []) for k in HEADERS}
        said["x-robots-tag"] = robots(url.hostname or "", said["x-robots-tag"])
        to = urllib.parse.urlsplit(got.headers.get("location") or "")
        return {"status": got.status, "to": to.path, "away": to.netloc not in ("", url.netloc), "type": kind(got.headers.get("content-type") or ""),
                "headers": {k: ",".join(p.strip() for p in v.split(",")) for k, v in said.items()}, "body": body}
    finally:
        link.close()


def robots(host: str, value: str) -> str:
    """The X-Robots-Tag of an answer without the "noindex" that the test address adds to every answer; words that differ from any value when it is not there."""
    if not host.endswith(TEST_ADDRESS):
        return value
    said = [p.strip() for p in value.split(",") if p.strip()]
    if "noindex" not in said:
        return "none, and the test address must say noindex"
    said.remove("noindex")
    return ", ".join(said)


def kind(value: str) -> str:
    """A content type in one spelling: small letters, one space, and the names each side has for JavaScript and for a .ts file as one."""
    said = "; ".join(p.strip() for p in value.lower().split(";") if p.strip())
    return "typescript" if said.startswith(("text/vnd.trolltech.linguist", "video/mp2t")) else said.replace("application/javascript", "text/javascript")


def differences(old: dict, new: dict, may) -> list:
    """What differs between two answers, in words; [] when nothing does, or only what `may` (a key of EXPECTED) allows, checked too."""
    if may == "left-out" or may == "case":
        return [] if new["status"] == 404 else [f"status {new['status']}, and it should be 404: {EXPECTED[may]}"]
    if may == "clean":
        clean = new["status"] in (301, 302, 307, 308) and not new["away"] and not new["to"].endswith(".html")
        return [] if clean else [f"status {new['status']} to {new['to'] or 'nowhere'}: {EXPECTED[may]}"]
    moves = [300 <= r["status"] < 400 for r in (old, new)]
    if all(moves):
        return [] if (old["to"], old["away"]) == (new["to"], new["away"]) else [f"redirects to {new['to']}, not {old['to']}"]
    out = [f"status {old['status']} -> {new['status']}"] if old["status"] != new["status"] else []
    out += [f"type {old['type']} -> {new['type']}"] if not out and old["type"] != new["type"] else []
    return out + [f"{k}: {old['headers'][k] or 'none'} -> {new['headers'][k] or 'none'}" for k in HEADERS if not any(moves) and old["headers"][k] != new["headers"][k]]


def compare(old: str, new: str, jobs: int = 8) -> dict:
    """{"paths", "different": [(path, words)], "other_bytes": [path]}. OSError or http.client.HTTPException when an address does not answer."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "site"
        build_site.build(out)
        asked = paths(out)
        with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
            answers = list(pool.map(lambda one: (ask(old, one[0]), ask(new, one[0])), asked))
        different, other = [], []
        for (path, may, file), (was, now) in zip(asked, answers):
            different += [(path, words) for words in differences(was, now, may)]
            if file is not None and now["status"] == 200 and now["body"] != file.read_bytes():
                other.append(path)
    return {"paths": len(asked), "different": different, "other_bytes": other}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--old", required=True, help="the address of today, https://...")
    parser.add_argument("--new", required=True, help="the test address, https://...")
    parser.add_argument("--jobs", type=int, default=8, help="requests at once (default 8)")
    args = parser.parse_args(argv)
    for value in (args.old, args.new):
        url = urllib.parse.urlsplit(value)
        if url.scheme not in ("https", "http") or not url.netloc or url.path not in ("", "/"):
            parser.error(f"{value!r} is not an address with nothing after the name, like https://openhora.dev")
    if args.jobs < 1:
        parser.error("--jobs is 1 or more")
    try:
        found = compare(args.old, args.new, args.jobs)
    except (OSError, ValueError, http.client.HTTPException) as e:
        print(f"compare_sites: {e}", file=sys.stderr)
        return 1
    for path, words in found["different"]:
        print(f"{path}: {words}")
    for path in found["other_bytes"]:
        print(f"{path}: the new address serves other bytes than this checkout")
    print(json.dumps({"paths": found["paths"], "different": len(found["different"]), "other_bytes": len(found["other_bytes"])}))
    return 1 if found["different"] or found["other_bytes"] else 0


if __name__ == "__main__":
    sys.exit(main())
