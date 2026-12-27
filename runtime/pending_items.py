#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The store of the questions a conversation leaves open for one asker (slice S4, decision 229 (1) of 2026-10-20): the bindings of the conversation layer, in memory only.

Salvaged from the stopped CONV-1a work (the store of SPEC-CONVERSATION-LAYER 2.3), reduced to the three kinds this layer uses. An ITEM binds an open question to the
person it was asked of, so that only that person's plain line on that channel may answer it:

  {"id": "c7f3a1",                       6 hexadecimal characters, unique in the process
   "kind": "router",                     one of KINDS: `router` (the router's question, S4), `plan-confirm` (the "Posso?" of a plan code stated, BL2a, runtime/plan_confirm.py) or
                                         `research-run` (the web search this sender has running, which the sender's stop word ends, BL2a, runtime/ops_research.py); a reminder
                                         draft, a write draft and a file choice wait for IX-6
   "project", "channel", "sender"        the key; `sender` is "" for a channel that names none
   "subject": ["pending", 12],           the router's question (a decision of the project's store); None for the other kinds
   "state": {"request_id": 7, "asked_at": "<the decision's created_at, ISO 8601>"},      the router's; each other kind keeps its own state (plan_confirm, ops_research)
   "asked_at", "expires_at"              monotonic seconds; `expires_at` is None: the window is read by the caller (ROUTER_WINDOW; plan_confirm.PLAN_TTL)
   "origin": "memory"}

A key holds at most ONE item of each kind: `put` of a new one replaces the key's old item of that kind (never another kind's) and returns the old id;
one that an accepted OK is about to take stays beside it until that OK took it or gave it back (`accept`, `give_back`: LINE-ONCE-2). At most MAX_ITEMS items;
the oldest goes first. Nothing here is logged, written to a file or sent to a model; `repr` of an item shows its kind and id only (a failed test or a log line never prints the
question or the plan's words); a restart loses every item, and the next line of the person is a new line. The store holds no policy beyond the constants below. Standard library only.
Runs on Python 3.9: python3 runtime/pending_items.py --help
"""
from __future__ import annotations

import secrets
import sys
import threading
import time

import drafts

MAX_ITEMS = 200            # items in memory (this spec's choice, not measured): the oldest goes first
ROUTER_WINDOW = 3600       # seconds a bound router question may be answered by its asker's plain line (the maintainer's, 2026-10-20: one hour)
KINDS = ("router", "plan-confirm", "research-run")
clock = time.monotonic     # a test replaces it
_LOCK = threading.RLock()
_ITEMS = {}                # id -> item, in the order they were put


class Item(dict):
    """An item; its `repr` shows the kind and the id only, so that a log line or a failed test never prints the person's words."""

    def __repr__(self):
        return f"<item {self.get('kind')} {self.get('id')}>"


def key_of(item: dict) -> tuple:
    return (item["project"], item["channel"], item["sender"] or "")


def new_item(kind: str, project: str, channel: str, sender, *, subject=None, state=None, now=None) -> dict:
    """An item of `kind` for this sender, not yet kept (`put` keeps it). The id is six hexadecimal characters of the system's secret source, not one of a live item."""
    if kind not in KINDS:
        raise ValueError(f"no such kind of item: {kind!r}")
    when = clock() if now is None else now
    with _LOCK:
        for _ in range(100):
            item_id = secrets.token_hex(3)
            if item_id not in _ITEMS:
                break
        else:  # pragma: no cover  (sixteen million ids, two hundred items)
            raise RuntimeError("no free item id")
    item = Item(id=item_id, kind=kind, project=project, channel=channel, sender=sender or "", subject=subject, asked_at=when, expires_at=None,
                state=state if state is not None else {}, origin="memory")
    item["order"] = drafts.stamp()      # when it was asked, in the one count (CARD-CANCEL)
    return item


def put(item: dict, limit=None):
    """Keep `item`, replacing the key's item of the same kind; the id of what it replaced is returned (None when nothing was). The oldest item goes when the store is full (`limit`,
    default MAX_ITEMS)."""
    if item.get("kind") not in KINDS:
        raise ValueError(f"no such kind of item: {item.get('kind')!r}")
    with _LOCK:
        replaced = None
        for old_id, old in list(_ITEMS.items()):
            if key_of(old) == key_of(item) and old["kind"] == item["kind"]:
                if old.get("accepted") and old_id != item["id"]:      # an OK given before is about to take it: it is no longer the key's, and goes with that OK
                    old["spent"] = True
                    continue
                del _ITEMS[old_id]
                replaced = old_id
        cap = MAX_ITEMS if limit is None else limit
        while len(_ITEMS) >= cap:
            del _ITEMS[next(iter(_ITEMS))]
        _ITEMS[item["id"]] = item
        return replaced


def items(key: tuple) -> list:
    """The items of the key (project, channel, sender), the newest first."""
    with _LOCK:
        mine = [item for item in _ITEMS.values() if key_of(item) == (key[0], key[1], key[2] or "")]
    return sorted(mine, key=lambda item: item["asked_at"], reverse=True)


def find(key: tuple, kind: str):
    """The key's newest item of `kind`, or None."""
    return next((item for item in items(key) if item["kind"] == kind), None)


def accepted(key: tuple, item_id: str, token):
    """The key's item that the OK `token` was accepted for, also when a newer one took its place, or None."""
    return next((item for item in items(key) if item["id"] == item_id and token in item.get("accepted", ())), None)


def close(key: tuple, kind: str, token: str):
    """Close the key's item of `kind` for the line `token` (LINE-ONCE-2) and return it, or None: a closed item stays where it is, for that line to read, and `pop_open` gives it to nobody until
    every line that closed it has let it go (`release`)."""
    with _LOCK:
        item = find(key, kind)
        if item is not None:
            item.setdefault("closed", set()).add(token)
        return item


def release(item_id: str, token: str, ends) -> bool:
    """The line `token` lets the item go, once; then the item is removed when `ends(item)` says so. True when it was removed. Nothing happens for a line that did not close it, or let it go before."""
    with _LOCK:
        item = _ITEMS.get(item_id)
        if item is None or token not in item.get("closed", ()):
            return False
        item["closed"].discard(token)
        if not ends(item):
            return False
        if item.get("accepted"):      # an OK given before the line came is about to take it: it is that OK's, and goes when the OK is given back
            item["spent"] = True
            return False
        del _ITEMS[item_id]
        return True


def accept(item_id: str, token: str) -> bool:
    """Mark the item for the OK `token`, unless a line closed it: a line that comes later takes nothing from that OK (`pop_open`). False, and no mark, when it is gone or closed."""
    with _LOCK:
        item = _ITEMS.get(item_id)
        if item is None or item.get("closed") or item.get("spent"):
            return False
        item.setdefault("accepted", set()).add(token)
        return True


def give_back(item_id: str, token: str) -> bool:
    """The OK `token` took nothing (its job did not start, or was refused): the mark goes, and the item with it when a line ended it meanwhile. True when it was removed."""
    with _LOCK:
        item = _ITEMS.get(item_id)
        if item is None or token not in item.get("accepted", ()):
            return False
        item["accepted"].discard(token)
        if item["accepted"] or not item.get("spent"):
            return False
        del _ITEMS[item_id]
        return True


def pop_open(item_id: str, token=None):
    """`pop`, unless a line closed or ended the item and the OK `token` was not accepted before that (`accept`): None, and it stays."""
    with _LOCK:
        item = _ITEMS.get(item_id)
        if item is None or ((item.get("closed") or item.get("spent")) and token not in item.get("accepted", ())):
            return None
        return _ITEMS.pop(item_id)


def put_over(item: dict, takes) -> None:
    """`put`; when `takes(old)` says that the key's item of the kind is the same question, `item` keeps its id, stays closed for the lines that closed it, and
    stays marked for an OK that was accepted."""
    with _LOCK:
        old = find(key_of(item), item["kind"])
        if old is not None and takes(old):
            item["id"] = old["id"]
            item["closed"] = set(old.get("closed", ()))
            item["accepted"] = set(old.get("accepted", ()))
        put(item)


def pop(item_id: str):
    """Remove the item with this id and return it, or None when there is none."""
    with _LOCK:
        return _ITEMS.pop(item_id, None)


def drop_key(key: tuple, kind=None, item_id=None, when=None) -> list:
    """Remove every item of the key (only those of `kind`, only the one with `item_id`, only those `when(item)` is true of, when they are given); the ids removed."""
    with _LOCK:
        gone = [i for i, item in _ITEMS.items() if key_of(item) == (key[0], key[1], key[2] or "") and (kind is None or item["kind"] == kind) and (item_id is None or i == item_id) and (when is None or when(item))]
        for item_id in gone:
            del _ITEMS[item_id]
        return gone


def clear() -> None:
    """Forget every item (a test; a process that stops)."""
    with _LOCK:
        _ITEMS.clear()


def count() -> int:
    with _LOCK:
        return len(_ITEMS)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
