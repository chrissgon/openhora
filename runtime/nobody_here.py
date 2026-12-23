#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The sentence of a request that asks for work nobody in the project does (the simple router named a skill or flow the project
lacks: ops_requests._nobody_here stores the ids in the decision's payload). The words are the phrase keys of
runtime/phrases_parts/nobody-here.*.json: one `WORK_<ID>` for each flow and skill, so that no person reads an id.

  ids(item)        the ids of a decision's payload["nobody_here"], [] when it holds none
  alone(item)      whether that is the whole decision: ids, and no delivery of the request that was refused for another reason
  title(cfg)       the decision's title, in the project's language
  text(ids, cfg)   the sentence; the works of several ids joined with "; ", each once; no work named when one id has no phrase

Standard library only. Runs on Python 3.9: python3 runtime/nobody_here.py --help
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phrases  # noqa: E402  (the same folder)


def ids(item: dict) -> list:
    payload = item.get("payload") if isinstance(item, dict) else None
    found = payload.get("nobody_here") if isinstance(payload, dict) else None
    return [i for i in found if isinstance(i, str)] if isinstance(found, list) else []


def alone(item: dict) -> bool:
    """`payload["endings"]` has one word for each delivery of a request of several; a request of one delivery has none."""
    if not ids(item):
        return False
    return all(ending == "missing" for ending in item["payload"].get("endings") or [])


def title(cfg=None) -> str:
    return phrases.text("NOBODY_HERE_TITLE", cfg)


def _work(ident: str, cfg):
    try:
        return phrases.text("WORK_" + ident.upper().replace("-", "_"), cfg)
    except KeyError:
        return None


def text(ids: list, cfg=None) -> str:
    works = [_work(i, cfg) for i in ids]
    if not works or None in works:
        return phrases.text("NOBODY_HERE_PLAIN", cfg)
    return phrases.text("NOBODY_HERE", cfg, work="; ".join(dict.fromkeys(works)))


if __name__ == "__main__":
    asked = sys.argv[1:] in (["--help"], ["-h"])
    print(__doc__.strip(), file=sys.stdout if asked else sys.stderr)
    sys.exit(0 if asked else 2)
