#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The model recommendation for a skill on one harness: the cheapest model it is reliable on, or, for a review, a stronger one than the author's.

It recommends and releases nothing: it reads the proof's figures through lab.standing (which needs no configured runtime
and no eval image), ranks them as `auto` does (runtime/proof.py: the source order of `_best` and `expected_cost`, used as
they are) and never calls `proof.route`, so what releases a run is unchanged. Two rules of `route` live outside those
helpers and are copied here, each with a test: a pair with no price or no measured usage is dropped, and the order is
(expected cost, higher score, model id). The pair loop of `proof.row` needs a configuration, so it is rebuilt here, and each
candidate names the source of its figures (lab, local, community: a pair reliable only through community evidence may rank,
and the output says so).

  python3 runtime/pick_model.py --skill <name> [--adapter <harness>] [--stronger-than <model>]...

--adapter defaults to the environment variable WORKBENCH_ADAPTER; with neither, the exit status is 2. A candidate is a pair
of the skill whose band is `reliable` and whose adapter, as the gate file gives it, is the one asked for: evidence holds for
the pair it was measured on. Without --stronger-than the recommendation is the candidate of lowest expected cost
("cheapest"). With it (the reviewer rule, once for each task the review covers; the author is the one with the highest
score, and every author is left out) it is the lowest-cost candidate with a higher pessimistic score than the author's
("stronger"), else one within MARGIN of it ("equivalent"), else null ("none"), with the reason: the session then asks the
person. An author with no figures on the skill gives null. A model may be written as its id or one of its aliases.

It prints one JSON object: {"model", "rule", "score", "author_score", "band", "why", "condition"}. The pessimistic score
grows with the number of runs, so a model can rank "stronger" partly because it has more evidence; `why` says so.

Exit status: 0 (also for a null recommendation, and for an adapter the gate file knows that has no reliable pair), 1 when the lab
cannot be read, 2 when the adapter is not given, a skill has no folder under skills/, or no model of the gate file uses the adapter.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lab  # noqa: E402  (the same folder)
import prices as price_table  # noqa: E402
import proof  # noqa: E402

MARGIN = 0.03  # decision D-3 of the delegation spec: "equivalent" means within this on the pessimistic score
ADAPTER_ENV = "WORKBENCH_ADAPTER"
CONDITION = "measured in the eval container; this run is not contained, and is supervised"
BIAS = ("The score is pessimistic and grows with the number of runs, so a model can rank higher partly because it has "
        "more evidence.")
EPSILON = 1e-9  # a difference of 0.03 written as two scores is not exactly 0.03 in floating point


class UsageError(Exception):
    """The request names a skill or an adapter that does not exist: exit status 2."""


def pairs(skill: str) -> list:
    """One pair for each model the gate file lists (the pair loop of proof.row, with no configuration): {"model", "adapter",
    "names" (the id, then its aliases), "band", "score", "usage_mean", "source"}, the figures being proof._best's."""
    standing = lab.standing(skill)
    local, community = standing.get("local") or {}, standing.get("community") or {}
    found = []
    for model in lab.models():
        figures = proof._best((standing.get("models") or {}).get(model), local.get(model), community.get(model))
        found.append({"model": model, "adapter": (standing.get("adapters") or {}).get(model), "names": lab.names_of(model),
                      **{k: figures.get(k) for k in ("band", "score", "usage_mean", "source")}})
    return found


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def candidates(found: list, adapter: str, table: dict) -> tuple:
    """(candidates, left_out): the pairs reliable on `adapter` that have a price and a measured usage, each as {"model",
    "expected_cost", "score", "source"}, in the order of `route` (expected cost, higher score, model id); and why each
    reliable pair of the adapter that is not one was left out."""
    chosen, left_out = [], []
    for pair in found:
        if pair["adapter"] != adapter or pair["band"] != proof.RELIABLE:
            continue
        names = pair.get("names") or [pair["model"]]
        if price_table.price_of(table, names) is None:  # the drop of proof.route, lines 287-292
            left_out.append(f"{pair['model']} has no price")
        elif not pair.get("usage_mean"):
            left_out.append(f"{pair['model']} has no measured usage")
        elif (cost := proof.expected_cost(pair, table)) is None:
            left_out.append(f"{pair['model']} has no price for a kind its runs used")
        else:
            chosen.append({"model": pair["model"], "expected_cost": cost, "score": pair.get("score") or 0.0,
                           "source": pair.get("source")})
    chosen.sort(key=lambda c: (c["expected_cost"], -c["score"], c["model"]))  # the order key of proof.route, line 303
    return chosen, left_out


def _author(found: list, name: str):
    """The pair `name` (an id or an alias) is, or None."""
    wanted = set(lab.names_of(name)) | {name}
    for pair in found:
        if wanted & set(pair.get("names") or [pair["model"]]):
            return pair
    return None


def _answer(model, rule, score, author_score, band, why) -> dict:
    return {"model": model, "rule": rule, "score": score, "author_score": author_score, "band": band, "why": why,
            "condition": CONDITION}


def _said(chosen: dict, left_out: list, rule: str, text: str, authors: list) -> str:
    """The sentence of a recommendation: what it is, where its figures come from, what was left out, the bias."""
    parts = [text, f"Its figures are {chosen['source'] or 'unknown'} evidence."]
    if chosen["source"] == "community":
        parts.append("They are community figures only: they rank and release nothing.")
    if left_out:
        parts.append("Left out of the ranking: " + "; ".join(left_out) + ".")
    if authors:
        parts.append(BIAS)
    return " ".join(parts)


def recommend(skill: str, adapter: str, stronger_than=(), table: dict | None = None) -> dict:
    """The recommendation for `skill` on `adapter` (see the module docstring), as the JSON object it prints."""
    if not os.path.isdir(os.path.join(lab.ROOT, "skills", skill)):
        raise UsageError(f"{skill!r} is not a skill: there is no folder skills/{skill}")
    table = price_table.load() if table is None else table
    found = pairs(skill)
    known = sorted({p["adapter"] for p in found if p["adapter"]})
    if adapter not in known:
        raise UsageError(f"no model of the gate file uses the adapter {adapter!r}" + (f" (adapters: {', '.join(known)})" if known else ""))
    # The runtime's key check is left out on purpose: in a harness session the harness runs the subagent on its own account.
    ranked, left_out = candidates(found, adapter, table)
    by_model = {c["model"]: c for c in ranked}
    asked = list(stronger_than)
    if not asked:
        if not ranked:
            why = f"no model is reliable on {skill} through {adapter} with a price and a measured usage"
            return _answer(None, "none", None, None, None, _said_none(why, left_out))
        top = ranked[0]
        text = f"{top['model']} has the lowest expected cost among the models reliable on {skill} through {adapter}."
        return _answer(top["model"], "cheapest", top["score"], None, proof.RELIABLE, _said(top, left_out, "cheapest", text, []))
    authors = []
    for name in asked:
        pair = _author(found, name)
        if pair is None or not _number(pair.get("score")):
            return _answer(None, "none", None, None, None,
                           f"{name} has no figures on {skill}, so no model can be compared with it: ask the person which model to use.")
        authors.append(pair)
    top_author = max(authors, key=lambda p: p["score"])
    author_score = top_author["score"]
    authored = {p["model"] for p in authors}
    others = [c for c in ranked if c["model"] not in authored]
    named = "the author" if len(authors) == 1 else f"the author with the highest score ({top_author['model']})"
    stronger = [c for c in others if c["score"] > author_score]
    if stronger:
        top = stronger[0]
        text = (f"{top['model']} scores {top['score']} on {skill}, higher than {named} at {author_score}, and costs the least "
                "among the models that do.")
        return _answer(top["model"], "stronger", top["score"], author_score, proof.RELIABLE, _said(top, left_out, "stronger", text, authors))
    equivalent = [c for c in others if c["score"] >= author_score - MARGIN - EPSILON]
    if equivalent:
        top = equivalent[0]
        text = (f"No model scores higher on {skill} than {named} at {author_score}; {top['model']} scores {top['score']}, within "
                f"{MARGIN} of it, and costs the least among those.")
        return _answer(top["model"], "equivalent", top["score"], author_score, proof.RELIABLE, _said(top, left_out, "equivalent", text, authors))
    best = max((c["score"] for c in others), default=None)
    why = (f"no other model reliable on {skill} through {adapter} scores higher than {named} at {author_score} or within "
           f"{MARGIN} of it" + (f" (the best of them scores {best})" if best is not None else "") + ": ask the person which model to use.")
    return _answer(None, "none", None, author_score, None, _said_none(why, left_out) + " " + BIAS)


def _said_none(why: str, left_out: list) -> str:
    return why + (". Left out of the ranking: " + "; ".join(left_out) + "." if left_out else "")


def main(argv=None, environ=None) -> int:
    environ = os.environ if environ is None else environ
    parser = argparse.ArgumentParser(prog="pick_model.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--skill", required=True, help="the skill the model is for")
    parser.add_argument("--adapter", default=None, help=f"the harness; default: ${ADAPTER_ENV}")
    parser.add_argument("--stronger-than", action="append", default=[], metavar="MODEL",
                        help="the author's model (id or alias); repeat it once for each task a review covers")
    args = parser.parse_args(argv)
    adapter = args.adapter or environ.get(ADAPTER_ENV)
    if not adapter:
        print(f"pick_model.py: give --adapter <harness> or set {ADAPTER_ENV}", file=sys.stderr)
        return 2
    try:
        result = recommend(args.skill, adapter, args.stronger_than)
    except UsageError as exc:
        print(f"pick_model.py: {exc}", file=sys.stderr)
        return 2
    except lab.LabError as exc:
        print(f"pick_model.py: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
