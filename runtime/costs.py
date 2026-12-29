#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The cost of the runs, recomputed from the token counts the adapter left in a run folder and the prices of the one price
table of the workbench (runtime/prices.json, read by runtime/prices.py; the project's `model_prices` is retired).

The cost the store records for a run is the adapter's own number, kept only for a run on a metered credential (an API
key: its cost is billed). A run on a subscription or a free credential carries no cost, and the pinned tool does not
price every model either. So the page and the report recompute it: the tokens of each kind times the price of
that kind per million, summed. Arithmetic only. Nothing here guesses: a run whose folder holds no usage, or whose model
has no price, has no recomputed cost; it is `unknown`, and the summary counts it (`unknown_runs`).

  usage_of(run_dir)               the token counts of one run by kind, or None: the key proxy's count when the run has one
  metered_usage(run_dir)          the key proxy's count alone (the run could not change it), a lower bound when it
                                  names answers it could not count ("unknown_responses" above 0), or None
  attempt_cost(folder, price)  what one attempt a run set aside spent, in dollars, or None when it is not known
  recompute(usage, price)         the cost in dollars of one usage at one price (None when a kind used has no price)
  summary(runs, table, since)     rows by day, agent, model and adapter

Usage (a library): python3 runtime/costs.py --help

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prices as price_table  # noqa: E402  (the same folder: the one price table)

KINDS = price_table.KINDS
# An adapter that keeps the CLI's result event as outputs/raw.json has a `usage` object with these four
# names. An adapter that keeps only its event stream, outputs/stream.jsonl, one `step_finish` event per step.
REFERENCE_NAMES = {"input": "input_tokens", "output": "output_tokens", "cache_read": "cache_read_input_tokens",
                   "cache_write": "cache_creation_input_tokens"}
RAW = os.path.join("outputs", "raw.json")
STREAM = os.path.join("outputs", "stream.jsonl")
RAW_MAX = 8 * 1024 * 1024      # a result event is small; a larger file is not one
STREAM_MAX = 256 * 1024 * 1024  # a stream carries every tool result; a larger one is not read
PER_MILLION = 1_000_000


# The recomputation of a run's cost from its token counts and the prices in the workbench's price table stays by
# design (T23, workaround 3, dropped on 2026-10-16): the key proxy meters every request, subagents included, and the
# runtime prices from the one price table, whatever the pinned tool knows of the model. Two limits: a run made again after a failed
# attempt keeps only the last attempt's files (an earlier one is set aside beside them), so the tokens of such a run
# are understated; and the floor adapter's reasoning tokens have no kind of their own, so a stream that reports any is
# read as unknown rather than priced short.
def usage_of(run_dir) -> dict | None:
    """The token counts of one run by kind, {"input", "output", "cache_read", "cache_write"}, read from what the
    adapter left in the run folder: outputs/raw.json (the reference adapter's result event: `usage` with
    input_tokens, output_tokens, cache_read_input_tokens, cache_creation_input_tokens; a list of events is read at
    its `result` event) or, when there is no raw.json, outputs/stream.jsonl (the floor adapter: the `part.tokens` of
    each `step_finish` event summed). None when the folder holds neither, when a file is a link, is not a regular
    file or is over its size limit, or when what it holds is not in one of these two forms (a missing or negative
    count, a count that is not a whole number). A cache count the reference form leaves out is 0, as the adapter
    sums it; the input and output counts must be there. Never a guess.

    The key proxy's own count comes first (metered_usage): when the run has one, the usage is that count, which the
    run could not change, with "unknown_responses" above 0 when it is a lower bound; only a run without a meter has
    its own output read."""
    if not isinstance(run_dir, str) or not run_dir or not os.path.isabs(run_dir):
        return None
    metered = metered_usage(run_dir)
    if metered is not None:
        return metered
    raw = _text(os.path.join(run_dir, RAW), RAW_MAX)
    if raw is not None:
        return _from_result(raw)
    if os.path.lexists(os.path.join(run_dir, RAW)):
        return None  # a raw.json that cannot be read is unknown; the stream is not asked in its place
    stream = _text(os.path.join(run_dir, STREAM), STREAM_MAX)
    return None if stream is None else _from_stream(stream)


METER = "meter.json"  # what the run's key proxy counted, which the lab leaves beside the run's other outputs
ATTEMPT_PREFIXES = ("failed-", "early-end-", "paused-")  # the folders of the attempts a run set aside, as the lab keeps them
METER_MAX = 1024 * 1024


def metered_usage(run_dir) -> dict | None:
    """The token counts of one run by kind as its key proxy counted them: the sum of <run_dir>/outputs/meter.json and
    of the meter of each attempt the run set aside (failed-<n>/, early-end-<n>/, paused-<n>/ under run_dir), which spent
    too. {"input", "output", "cache_read", "cache_write", "unknown_responses"}, or None when the run has no meter
    file at all (a run without a key proxy).

    Once the run has a meter file it is the count, and the run's own report is never read in its place, since the run
    could have written that one. What the proxy could not count is not guessed: the counts are then a LOWER BOUND, and
    "unknown_responses" says how many answers (and set-aside attempts with no readable meter) are not in them; it is 0
    when the count is whole. When the run's own outputs hold no meter, the meters of the set-aside attempts alone are
    summed, and one more is unknown: the running attempt may have spent and left no file (a kill, a crash)."""
    if not isinstance(run_dir, str) or not run_dir or not os.path.isabs(run_dir):
        return None
    main, missing = os.path.join(run_dir, "outputs"), 0
    try:
        names = sorted(os.listdir(run_dir))
    except OSError:
        names = []
    folders = [os.path.join(run_dir, n, "outputs") for n in names if n.startswith(ATTEMPT_PREFIXES)
               and not os.path.islink(os.path.join(run_dir, n)) and os.path.isdir(os.path.join(run_dir, n, "outputs"))]
    if os.path.lexists(os.path.join(main, METER)):
        folders.insert(0, main)
    else:  # what the earlier attempts spent is counted; the running one left no count (a stop between two, a kill, a crash)
        folders = [folder for folder in folders if os.path.lexists(os.path.join(folder, METER))]
        if not folders:
            return None
        missing = 1  # no file is not "spent none": the figure is "at least"
    total, unknown = {kind: 0 for kind in KINDS}, missing
    for folder in folders:
        text = _text(os.path.join(folder, METER), METER_MAX)
        try:
            meter = json.loads(text) if text is not None else None
        except ValueError:
            meter = None
        counts = [_count(meter.get(kind)) for kind in KINDS] if isinstance(meter, dict) else [None]
        if None in counts:  # no readable meter for this attempt: its spend is not in the counts
            unknown += 1
            continue
        for kind, value in zip(KINDS, counts):
            total[kind] += value
        said = _count(meter.get("unknown_responses"))
        unknown += said if said is not None else 1
        in_flight = meter.get("in_flight")
        if (_count(in_flight) or 0) > 0 or meter.get("failed") is True:  # a request still under way, or a file the proxy could not write
            unknown += 1  # the final state is not the whole count: a lower bound, flagged like an answer it could not read
    return {**total, "unknown_responses": unknown}


ABSURD_USD = 10_000      # no attempt spends this: a figure over it is not a cost, and no note prints it


def attempt_cost(folder, price):
    """What one attempt spent, in dollars: folder is the set-aside folder of the attempt (failed-<n>/, early-end-<n>/ or paused-<n>/,
    absolute). The dollars the key proxy counted (counted_usd), when it was given a limit in dollars. Else the larger of the adapter's own `cost_usd` (outputs/timing.json) and the key proxy's count (metered_usage) at `price`
    (an entry of the price table, or None). With no figure of the adapter (a killed one leaves none), the count is priced at the
    highest price the entry holds for each kind (prices.ceiling), since the count does not say which tier a request was; a higher tier counts only when the
    attempt's prompt tokens together pass its threshold. 0 when the
    model was never reached (_never_started). None when the folder has neither figure, when the count is a lower bound (answers the
    proxy could not count) or cannot be priced, when the adapter's figure is over ABSURD_USD, or when a number is past what a number holds: never a guess. A count of no token
    is 0, with or without a price."""
    outputs = os.path.join(folder, "outputs")
    if _never_started(outputs):
        return 0.0
    dollars = counted_usd(outputs)
    if dollars is not None:
        return dollars
    text = _text(os.path.join(outputs, "timing.json"), RAW_MAX)
    try:
        timing = json.loads(text) if text is not None else None
    except ValueError:
        timing = None
    reported = timing.get("cost_usd") if isinstance(timing, dict) else None
    try:
        if isinstance(reported, bool) or not isinstance(reported, (int, float)) or not math.isfinite(reported) or reported < 0:
            reported = None
        if reported is not None and reported > ABSURD_USD:
            return None
        counted = None
        metered = metered_usage(folder)
        if metered is not None:
            if metered["unknown_responses"]:
                return None
            at = price if reported is not None else price_table.ceiling(price, sum(metered[kind] for kind in KINDS if kind != "output"))
            counted = recompute(metered, at) if any(metered[kind] for kind in KINDS) else 0.0
            if counted is None:
                return None
    except OverflowError:
        return None
    known = [value for value in (counted, reported) if value is not None]
    return max(known) if known else None


def attempt_tokens(folder):
    """The tokens one attempt used, by the key proxy's count (the four kinds together); 0 when it never started; None when the count is not whole."""
    if _never_started(os.path.join(folder, "outputs")):
        return 0
    counted = metered_usage(folder)
    return None if counted is None or counted["unknown_responses"] else sum(counted[kind] for kind in KINDS)


def counted_usd(outputs: str):
    """The dollars the key proxy counted for one attempt (outputs/meter.json, "usd": each answer at the price of its own model and size,
    a figure the run cannot change), or None when it counted none, or could not count every answer."""
    text = _text(os.path.join(outputs, METER), METER_MAX)
    try:
        meter = json.loads(text) if text is not None else None
    except ValueError:
        meter = None
    usd = meter.get("usd") if isinstance(meter, dict) else None
    if isinstance(usd, bool) or not isinstance(usd, (int, float)) or not 0 <= usd <= ABSURD_USD:
        return None
    return None if _count(meter.get("unknown_responses")) != 0 or _count(meter.get("in_flight")) != 0 or meter.get("failed") is True else float(usd)


def metered_dollars(run_dir):
    """The dollars the key proxy counted for one run, all its starts together (counted_usd of outputs/ and of each attempt set aside), at the
    prices in force when it ran; a start that never began (_never_started) spent none. None when another has no whole count in dollars: a run
    limited in tokens alone has none, nor one that was stopped before its count was whole."""
    if not isinstance(run_dir, str) or not os.path.isabs(run_dir) or not os.path.isdir(run_dir):
        return None
    kept = [n for n in sorted(os.listdir(run_dir)) if n.startswith(ATTEMPT_PREFIXES) and not os.path.islink(os.path.join(run_dir, n))]
    starts = [os.path.join(run_dir, *folder, "outputs") for folder in [(), *((n,) for n in kept)]]
    found = [0.0 if _never_started(outputs) else counted_usd(outputs) for outputs in starts]
    return None if None in found else sum(found)


def _never_started(outputs: str) -> bool:
    """True for an attempt that failed before anything could call the model (the key proxy or its network could not start): its
    folder holds no meter.json, timing.json or stream.jsonl, and its error.log begins as the executor's own failure is written,
    an empty standard output and then "Error: " (evals/execution.py, run_group and run_failure). Anything else is not."""
    if any(os.path.lexists(os.path.join(outputs, name)) for name in (METER, "timing.json", os.path.basename(STREAM))):
        return False
    return (_text(os.path.join(outputs, "error.log"), RAW_MAX) or "").startswith("\nError: ")


def _text(path: str, limit: int):
    """The text of a regular file that is not a link and not over limit; None otherwise."""
    try:
        if os.path.islink(path) or not os.path.isfile(path) or os.path.getsize(path) > limit:
            return None
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def _count(value):
    """A whole number of 0 or more, never a boolean; else None."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _from_result(text: str):
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if isinstance(data, list):
        data = next((e for e in reversed(data) if isinstance(e, dict) and e.get("type") == "result"), None)
    usage = data.get("usage") if isinstance(data, dict) else None
    if not isinstance(usage, dict):
        return None
    out = {}
    for kind in KINDS:
        name = REFERENCE_NAMES[kind]
        value = _count(usage[name]) if name in usage else (0 if kind.startswith("cache") else None)
        if value is None:
            return None
        out[kind] = value
    return out


def _from_stream(text: str):
    out, seen = {kind: 0 for kind in KINDS}, False
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict) or event.get("type") != "step_finish":
            continue
        part = event.get("part")
        tokens = part.get("tokens") if isinstance(part, dict) else None
        if not isinstance(tokens, dict):
            return None
        cache = tokens.get("cache") if isinstance(tokens.get("cache"), dict) else {}
        found = {"input": tokens.get("input"), "output": tokens.get("output"), "cache_read": cache.get("read"),
                 "cache_write": cache.get("write")}
        reasoning = tokens.get("reasoning")
        if reasoning not in (None, 0):
            return None  # no kind of its own: priced short if it were left out
        for kind, value in found.items():
            if value is None and kind.startswith("cache"):
                value = 0
            if _count(value) is None:
                return None
            out[kind] += value
        seen = True
    return out if seen else None


def nothing_known(usage) -> bool:
    """True when a usage counted no token and says something was not counted (a count that was lost)."""
    return bool(usage) and bool(usage.get("unknown_responses")) and not any(usage.get(kind) for kind in KINDS)


def recompute(usage: dict, price: dict):
    """The cost in dollars of one usage at one price: for each kind, its tokens times its price per million
    (price["<kind>_usd_per_mtok"]), summed (runtime/prices.py, expected_cost). Arithmetic only. None when a kind the usage
    holds tokens of has no price in the entry: the cost is unknown, never a guess."""
    return price_table.expected_cost(usage, price)


def day_of(started_at) -> str:
    """The local calendar day (YYYY-MM-DD) of a stored ISO-8601 time, the day the daily caps count by."""
    moment = datetime.datetime.fromisoformat(str(started_at).strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=datetime.timezone.utc)
    return moment.astimezone().date().isoformat()


def summary(runs, table: dict, since=None, *, today=None, max_days: int = price_table.MAX_AGE_DEFAULT, names_of=None, own=None) -> list:
    """Rows by day, agent, model and adapter, oldest day first: {"day", "agent", "model", "adapter", "runs",
    "tokens", "recorded_usd", "recomputed_usd", "unknown_runs", "lower_bound_runs", "price"}.

    runs are rows of task_runs with an "agent" (the task's); a row needs started_at, model, adapter, cost_usd,
    tokens and run_dir. table is the one price table (prices.load()); a model's price is found by its id and, with
    names_of(model) -> [ids], by its aliases. today (a date, else today's) and max_days (the project's price_max_age_days)
    decide whether a price is stale. since is None or a day YYYY-MM-DD: earlier days are left out. `tokens` is the sum of the recorded totals (None when none was recorded); `recorded_usd` the sum of
    the recorded costs, None when every one is NULL; `recomputed_usd` the sum of recompute() over the group's runs,
    None when the model has no price or any run of the group has no usage (usage_of); `unknown_runs` is the number
    of runs of the group with no usage; `lower_bound_runs` the number whose key proxy could not count every answer (their
    tokens are a lower bound, and the run's own report is never read in their place); `price` is {"source", "accessed",
    "age_days", "stale"} of the model's entry in the table (runtime/prices.py, summary), else None.
    A run whose key proxy counted dollars (metered_dollars) has those in place of recompute(), at the prices in force when it ran.
    own: the models the person added, {model: {"price": the price they typed as an entry of the table, or None, "price_from": "you" for that
    price, "unknown" when they said that nobody knows it, None when the table has it}}. The dollars of such a model, and of one the table does not
    price, are those its key proxy counted (metered_dollars): each model of the run, the small ones too, at its own price of that day. A run with no
    whole count in dollars then counts in `unknown_runs`, unless nobody knows the price. The row has "price_from" when it is "you" or "unknown"."""
    today = today or datetime.date.today()
    groups = {}
    for run in runs:
        day = day_of(run["started_at"])
        if since is not None and day < since:
            continue
        key = (day, run.get("agent"), run["model"], run["adapter"])
        groups.setdefault(key, []).append(run)
    rows = []
    for (day, agent, model, adapter), members in sorted(groups.items(), key=lambda item: (item[0][0], str(item[0][1]),
                                                                                         item[0][2], item[0][3])):
        costs = [r["cost_usd"] for r in members if r.get("cost_usd") is not None]
        tokens = [r["tokens"] for r in members if r.get("tokens") is not None]
        usages = [usage_of(r.get("run_dir")) for r in members]
        lower_bound = sum(1 for u in usages if u is not None and u.get("unknown_responses"))  # "at least" for the tokens
        usages = [None if nothing_known(u) else u for u in usages]  # and no cost: zero counted is not zero spent
        unknown = sum(1 for u in usages if u is None)
        price = price_table.price_of(table, names_of(model) if names_of else [model])
        added = (own or {}).get(model)
        said = added["price_from"] if added else None
        if added or price is None:
            costs_of = [metered_dollars(r.get("run_dir")) for r in members]
            price = added["price"] if said else price
            if price is not None or any(c is not None for c in costs_of):
                unknown = costs_of.count(None)      # the runs that take the dollars of the group away
        else:
            # The key proxy's dollars first: the count does not say which cache writes were for an hour, nor how long each prompt was, and both have their own price.
            counted = [metered_dollars(r.get("run_dir")) for r in members]
            unknown = sum(1 for u, usd in zip(usages, counted) if u is None and usd is None)
            costs_of = [] if unknown else [recompute(u, price) if usd is None else usd for u, usd in zip(usages, counted)]
        recomputed = round(sum(costs_of), 6) if costs_of and None not in costs_of else None
        rows.append({"day": day, "agent": agent, "model": model, "adapter": adapter, "runs": len(members),
                     "tokens": sum(tokens) if tokens else None,
                     "recorded_usd": round(sum(costs), 6) if costs else None, "recomputed_usd": recomputed,
                     "unknown_runs": unknown, "lower_bound_runs": lower_bound,
                     "price": price_table.summary(price, today, max_days), **({"price_from": said} if said else {})})
    return rows


if __name__ == "__main__":
    print(__doc__.strip())
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
