#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The models a person added to their project that evals/eval-gate.json does not list (package ANY-MODEL-1): the check of the key
`other_models` of runtime.json, and the entry a run of such a model is started from.

The form of an id is the adapter's own data, the object `other_models` of its adapter.json: {"form" (a pattern of the whole id), "example",
"helpers" (what the name of a helper model holds: the tool calls it by itself), "limit_usd" (the most one task may cost when the person
wrote no amount), "gone" (how a reply begins when the provider does not offer the model)}. The adapter, the route and the credential are
those of a listed model of that adapter: the person writes none of them, and the name reaches no host and no path.

  {"<full id>": {"price": {...} | "unknown", "limit_usd": n, "limit_tokens": n, "web": true}}      each key optional

  takes(root, name)                 whether a person can add this name
  is_listed(root, name)             whether the gate file names it by now
  checked(root, value)              the key, checked; ValueError with the reason
  entry(root, models, name)         the entry of an outside model in the form of the gate file, or None (a listed model, another form)
  price_entry(settings)             the typed price as an entry of the price table, or None
  parse_price(text, source, today)  the price a person typed in the terminal, in the form `checked` takes; ValueError
  no_limit(settings)                whether the person wrote 0 as the limit in money: no amount stops a run of that model
  typed_limit(text)                 the amount typed in the terminal, 0 for no limit; ValueError
  gone(root, adapter, reply)        whether a failed run's reply is the tool's own words for a model the provider does not offer

Standard library only. Runs on Python 3.9: python3 runtime/other_models.py --help
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys

SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,119}")      # before the adapter's own form: no space, no colon, no bracket
MOST = 20                                                    # models of one project
SETTINGS = {"price", "limit_usd", "limit_tokens", "web"}
KINDS = ("input", "output", "cache_read", "cache_write", "cache_write_1h")
UNKNOWN = "unknown"      # the person's word for a price nobody knows: the run is then limited by tokens alone
NONE = "none"            # the person's word for "no higher price for a long request"
TYPED_TOKENS = 20_000_000      # the second stop beside a typed price, which may be wrong; the person may write another (limit_tokens)
LIMIT_USD, LIMIT_TOKENS = (0.01, 1000), (100_000, 1_000_000_000)
NO_LIMIT = 0             # the person's own word for "no limit in money" (limit_usd): the whole number, which no parse of another amount gives
NO_LIMIT_TYPED = re.compile(r"0(\.0{1,6})?")      # how it is typed: "0.001", "-0", "0e3", an empty text and an amount too small for a float are not it


def rules(root: str) -> dict:
    """{adapter: its `other_models`} of the adapters that take a model the gate file does not list."""
    out = {}
    for path in sorted(glob.glob(os.path.join(root, "adapters", "*", "adapter.json"))):
        try:
            with open(path, encoding="utf-8") as f:
                found = json.load(f).get("other_models")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(found, dict):
            out[os.path.basename(os.path.dirname(path))] = found
    return out


def _adapter(root: str, name):
    """(adapter, its rule) for an id of its form, else (None, None)."""
    if isinstance(name, str) and SAFE.fullmatch(name):
        for adapter, rule in rules(root).items():
            if re.fullmatch(rule["form"], name):
                return adapter, rule
    return None, None


def is_listed(root: str, name) -> bool:
    """Whether evals/eval-gate.json names the model, by its id or an alias: the entry of a person is not read then. False when it cannot be read."""
    try:
        with open(os.path.join(root, "evals", "eval-gate.json"), encoding="utf-8") as f:
            models = json.load(f)["models"]
        return any(name == m or name in ((e.get("aliases") if isinstance(e, dict) else e) or []) for m, e in models.items())
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return False


def takes(root: str, name) -> bool:
    """Whether a person can add this name: the full id of a model of an adapter."""
    return _adapter(root, name)[0] is not None


def _number(value, low, high) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high


def _prices(value, what: str) -> None:
    for kind in KINDS:
        if not _number(value.get(kind), 0, 10_000) or (kind in ("input", "output") and not value[kind]):
            raise ValueError(f"{what} needs {kind}, in dollars for a million tokens")


def _price(value) -> None:
    if value == UNKNOWN:
        return
    if not isinstance(value, dict) or set(value) != {*KINDS, "long", "source", "read"}:
        raise ValueError(f"price is \"{UNKNOWN}\", or an object with {', '.join(KINDS)}, long, source and read")
    _prices(value, "price")
    if value["long"] != NONE:
        if not isinstance(value["long"], dict) or set(value["long"]) != {*KINDS, "over"} or not _number(value["long"]["over"], 1, 10**9):
            raise ValueError(f"price.long is \"{NONE}\", or an object with over (tokens of one request) and {', '.join(KINDS)}")
        _prices(value["long"], "price.long")
    if not isinstance(value["source"], str) or not re.fullmatch(r"https://\S{1,300}", value["source"]):
        raise ValueError("price.source is the https address of the page the price was read on")
    if not isinstance(value["read"], str) or not re.fullmatch(r"20\d\d-\d\d-\d\d", value["read"]):
        raise ValueError("price.read is the day it was read, YYYY-MM-DD")


def no_limit(settings) -> bool:
    """Whether the person wrote 0 as the limit in money of a model. Only the whole number 0 is it: an absent key, None, False, 0.0 (what a
    rounding or a too small number gives) and any error are not."""
    value = (settings or {}).get("limit_usd")
    return type(value) is int and value == NO_LIMIT


def typed_limit(text: str):
    """The amount a person typed for limit_usd: NO_LIMIT for a plain 0, else the number, which `checked` bounds; ValueError."""
    return NO_LIMIT if NO_LIMIT_TYPED.fullmatch(text) else float(text)


def checked(root: str, value) -> dict:
    """The key `other_models`: {} when absent."""
    if value is None:
        return {}
    if not isinstance(value, dict) or len(value) > MOST:
        raise ValueError(f"other_models is an object of at most {MOST} models")
    for name, settings in value.items():
        if _adapter(root, name)[0] is None and is_listed(root, name):      # a listed model: only its limit in money, lower or none (run_ceiling)
            if not isinstance(settings, dict) or set(settings) != {"limit_usd"} or not (no_limit(settings) or _number(settings["limit_usd"], *LIMIT_USD)):
                raise ValueError(f"other_models.{name}: a model of the workbench's own list takes only its limit in money, limit_usd: from {LIMIT_USD[0]} "
                                 f"to its own ceiling, or {NO_LIMIT} for no limit in money")
            continue
        if _adapter(root, name)[0] is None:
            examples = ", ".join(rule["example"] for rule in rules(root).values()) or "none"
            raise ValueError(f"other_models: {name!r} is not the full id of a model that can be added (for example: {examples})")
        if not isinstance(settings, dict) or not set(settings) <= SETTINGS:
            raise ValueError(f"other_models.{name} is an object with the keys {', '.join(sorted(SETTINGS))}, each optional")
        try:
            if "price" in settings:
                _price(settings["price"])
            if "limit_usd" in settings and not no_limit(settings) and not _number(settings["limit_usd"], *LIMIT_USD):
                raise ValueError(f"limit_usd is a number from {LIMIT_USD[0]} to {LIMIT_USD[1]}, or {NO_LIMIT} for no limit in money")
            if "limit_tokens" in settings and (not isinstance(settings["limit_tokens"], int) or not _number(settings["limit_tokens"], *LIMIT_TOKENS)):
                raise ValueError(f"--limit-use (limit_tokens) is a whole number of tokens from {LIMIT_TOKENS[0]} to {LIMIT_TOKENS[1]}")
            if "web" in settings and not isinstance(settings["web"], bool):
                raise ValueError("web is true or false")
        except ValueError as e:
            raise ValueError(f"other_models.{name}: {e}") from None
    return {name: dict(settings) for name, settings in value.items()}


def entry(root: str, models: dict, name):
    """The entry a run of `name` is started from, in the form of the gate file's, with its id; None when the gate file lists the name (its
    own entry holds then) or no adapter takes it."""
    if any(name == m or name in ((e.get("aliases") if isinstance(e, dict) else e) or []) for m, e in models.items()):
        return None
    adapter, rule = _adapter(root, name)
    like = [e for e in models.values() if isinstance(e, dict) and adapter and e.get("adapter") == adapter and e.get("route")]
    if not like:
        return None
    base = like[0]
    helpers = sorted({m for e in like for m in e["upstream_models"] if rule["helpers"] in m})
    return {"id": name, "aliases": [], "adapter": adapter, "pass_env": list(base["pass_env"]), "route": base["route"], "provider_pin": None,
            "upstream_models": [name] + helpers, "price_source": base["price_source"], "run_token_budget": base["run_token_budget"],
            "task_ceiling_usd": float(rule["limit_usd"])}


def price_entry(settings):
    """The typed price in the names of runtime/prices.json, or None when there is none."""
    price = (settings or {}).get("price")
    if not isinstance(price, dict):
        return None
    out = {f"{kind}_usd_per_mtok": price[kind] for kind in KINDS}
    if isinstance(price["long"], dict):
        out.update({f"long_{kind}_usd_per_mtok": price["long"][kind] for kind in KINDS}, long_over_prompt_tokens=price["long"]["over"])
    return {**out, "source": price["source"], "accessed": price["read"]}


def parse_price(text: str, source, today: str):
    """`unknown`, or "input=4 output=20 cache-read=0.2 cache-write=5 cache-write-1h=8 long=none" (or, for a model that costs more in a
    long request, long-over=100000 long-input=... and the four others in place of long=none)."""
    if text.strip() == UNKNOWN:
        return UNKNOWN
    out, long = {"source": source, "read": today}, {}
    for part in text.replace(",", " ").split():
        name, sign, value = part.partition("=")
        name = name.replace("-", "_")
        if not sign or name in out or name in long:
            raise ValueError(f"the price has {part!r}, which is not one name=value")
        if name == "long" and value == NONE:
            out["long"] = NONE
            continue
        try:
            number = float(value)
        except ValueError:
            raise ValueError(f"the price has {part!r}, which is not a number") from None
        if name.startswith("long_"):
            long[name[5:]] = number
        else:
            out[name] = number
    if long and "long" not in out:
        out["long"] = long
    if "long" not in out:
        raise ValueError(f"the price says whether a long request costs more: long={NONE}, or long-over=<tokens> and its five prices")
    _price(out)
    return out


def gone(root: str, adapter: str, reply) -> bool:
    marks = rules(root).get(adapter, {}).get("gone") or []
    return isinstance(reply, str) and any(reply.lstrip().startswith(mark) for mark in marks)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
