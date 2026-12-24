#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The setting of the conversation (package 1b, issue #1071): what the project's owner accepted, what each sender chose, and the widening `accept-config` shows.

The project's `runtime.json` key `conversation` ({"default": "on"|"off"}; absent means `operations.CONVERSATION_DEFAULT`) is read by `project_config`. This module holds the rest:

  terms_digest(row, secret)   one keyed digest of a route's terms (TERMS): what decides who receives a line and what they may keep. A technical field is not in it, so changing one asks nobody again
  sentences(row, cfg)         (company, kept): what the person is told of a route, or None when runtime/conversation_routes.json has no sentence for it or its `retention` text is not the one the
                              sentence was written from (the route's `retention` changed and nobody read the sentence again)
  accepted(ctx, row)          whether the record `config:conversation` of the project's store holds the terms of this route; any fault is False
  shown_row(cfg)              the route whose sentences a person can be shown, or None
  items(cfg, record, secret)  the widening list's item of the conversation: [] when there is nothing to accept
  record_text(cfg, secret, row)  what `accept-config` writes to the record, or None when it writes nothing (the record stays as it was)
  choice_off(ctx, sender)     whether this sender turned the conversation off; an unreadable store or a value that is not "on" is off
  choice_key(sender, secret)    the cursor of that choice, which `ops_conversation.conversation_command` writes
  told(ctx, sender, row, received) / told_text(...)   whether the notice of this route reached the sender before the line, and the record that says so (package 1c)

Privacy (limit L63): the store holds digests and one word for each sender, never a line. Standard library only. Runs on Python 3.9: python3 runtime/conversation.py --help
"""
from __future__ import annotations

import hashlib
import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import operations  # noqa: E402
import phrases  # noqa: E402
import policy_widening  # noqa: E402
import turn_gate  # noqa: E402

RECORD = "config:conversation"      # the store's cursor: the terms of the route in use at the acceptance
CHOICE = "conversation:choice:"      # + the sender's digest: "on" or "off"; written over and never deleted
TOLD = "conversation:told:"      # + the sender's digest: {"v": 1, "routes": {<terms digest>: <when the notice was delivered>}}
TOLD_MAX = 8      # the newest routes kept of one sender: the cursor stays small
ROUTES_FILE = os.path.join(HERE, "conversation_routes.json")
TERMS = ("kind", "upstream_model", "pin", "base_url", "allow_fallbacks", "data_collection", "zdr", "retention")
DIGEST = 32
ITEM_PREFIX = "conversation="


def project_on(cfg: dict) -> bool:
    """Whether the project's setting leaves the conversation on."""
    return cfg.get("conversation", operations.CONVERSATION_DEFAULT) == "on"


def terms_digest(row: dict, secret: str = "") -> str:
    terms = {key: row[key] for key in TERMS if key in row}
    return policy_widening.digest_of("route_terms\n" + json.dumps(terms, sort_keys=True, separators=(",", ":"), ensure_ascii=True), DIGEST, secret)


def sentences(row: dict, cfg=None):
    try:
        with open(ROUTES_FILE, encoding="utf-8") as handle:
            found = json.load(handle)["routes"][row["id"]]
        if found["retention_sha256"] != hashlib.sha256(row["retention"].encode("utf-8")).hexdigest():
            return None
        return phrases.text(found["company"], cfg), phrases.text(found["kept"], cfg)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _secret(ctx: dict) -> str:
    return ctx["store"].cursor_get(ctx["conn"], policy_widening.KEY) or policy_widening.PENDING_SECRET


def _held(text) -> list:
    """The digests of the record's text; a record that is absent or not readable holds nothing."""
    try:
        data = json.loads(text)
        if type(data["v"]) is int and data["v"] == 1 and isinstance(data["routes"], list) and all(isinstance(route, str) for route in data["routes"]):
            return data["routes"]
    except (ValueError, KeyError, TypeError):
        pass
    return []


def accepted(ctx: dict, row: dict) -> bool:
    try:
        return terms_digest(row, _secret(ctx)) in _held(ctx["store"].cursor_get(ctx["conn"], RECORD))
    except Exception:      # noqa: BLE001 - a store that cannot be read accepted nothing
        return False


def _route_in_use(cfg: dict):
    """The row of the route in use when the project is readable (an enabling entry in force for its language, a time zone this machine names), else None."""
    entry = turn_gate.readable(cfg)
    return None if entry is None else entry["route"]


def _listed(cfg: dict) -> bool:
    """Whether at least one listed messaging sender is covered: by the groups that sender effectively holds (the default of the channel included), `talk` or `interpret`. With none, no words can
    reach the conversation. `talk` alone counts already, so that the owner is not asked a second time when those words go there too."""
    channels = cfg.get("channels")
    for platform, ids in ((cfg.get("messaging") or {}).get("senders") or {}).items():
        for sender in ids:
            key = operations.sender_key(platform, sender)
            if operations.holds("interpret", "messaging", channels, key) or operations.permitted("say", "messaging", channels, None, key):
                return True
    return False


def shown_row(cfg: dict):
    """The route a person can be shown the sentences of: the route in use of a readable project with a covered sender and the conversation on, when it has a sentence; else None. `accept_config`
    reads it once, so that what it records is what it listed."""
    if not project_on(cfg) or not _listed(cfg):
        return None
    row = _route_in_use(cfg)
    return None if row is None or sentences(row, cfg) is None else row


def items(cfg: dict, record, secret: str = "", row=None) -> list:
    """The item `messaging:conversation=<terms digest>` when the conversation is on, a sender is covered, the project is readable and the record does not hold the route in use."""
    row = row or shown_row(cfg)
    if row is None:
        return []
    said = sentences(row, cfg)
    digest = terms_digest(row, secret)
    if digest in _held(record):
        return []
    return [{"place": "messaging", "channel": "messaging", "group": ITEM_PREFIX + digest, "means": phrases.text("CONV_WIDENING", cfg, company=said[0], kept=said[1])}]


def record_text(cfg: dict, secret: str, row):
    """The record after `accept-config`: no route when the project's setting is off (turning it on again is a widening again), the terms of `row` (what `shown_row` gave before the widening list was built), and
    None (the record stays) when the project is not readable, no sender is covered or the route has no sentence: nobody accepts what was not shown."""
    routes = []
    if project_on(cfg):
        if row is None:
            return None
        routes = [terms_digest(row, secret)]
    return json.dumps({"v": 1, "routes": routes}, separators=(",", ":"))


def told_key(sender: str, secret: str) -> str:
    return TOLD + policy_widening.place_id(sender, secret)


def _times(text) -> dict:
    """{terms digest: delivery time} of the record's text; a record that is absent or not readable holds nothing."""
    try:
        data = json.loads(text)
        routes = data["routes"]
        if type(data["v"]) is int and data["v"] == 1 and all(isinstance(k, str) and type(v) in (int, float) for k, v in routes.items()):
            return dict(routes)
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    return {}


def told(ctx: dict, sender: str, row: dict, received) -> bool:
    """Whether the notice of this route reached this sender before `received` (seconds since the epoch). No moment, no record or a fault is "not told"."""
    if type(received) not in (int, float):
        return False
    try:
        secret = _secret(ctx)
        at = _times(ctx["store"].cursor_get(ctx["conn"], told_key(sender, secret))).get(terms_digest(row, secret))
    except Exception:      # noqa: BLE001 - a store that cannot be read told nobody
        return False
    return at is not None and received > at


def told_text(ctx: dict, sender: str, row: dict, secret: str, at: float) -> str:
    """The sender's record after a delivery at `at`. The first delivery of a route's terms stands: what came after it was seen by the person."""
    times = _times(ctx["store"].cursor_get(ctx["conn"], told_key(sender, secret)))
    times.setdefault(terms_digest(row, secret), at)
    return json.dumps({"v": 1, "routes": dict(sorted(times.items(), key=lambda item: item[1])[-TOLD_MAX:])}, separators=(",", ":"))


def choice_key(sender: str, secret: str) -> str:
    return CHOICE + policy_widening.place_id(sender, secret)


def choice_off(ctx: dict, sender: str) -> bool:
    try:
        found = ctx["store"].cursor_get(ctx["conn"], choice_key(sender, _secret(ctx)))
    except Exception:      # noqa: BLE001 - an unreadable setting means off
        return True
    return found is not None and found != "on"


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
