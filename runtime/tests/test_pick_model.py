"""Tests of runtime/pick_model.py, the model recommendation and its reviewer rule (acceptance criterion 5 of the delegation
spec). Offline: the facade's lab.standing, lab.models and lab.names_of and the price table are replaced by stand-ins of
invented models, so no eval image, no gate file and no network are needed; any call to the image or measurement checks, or to
proof.route, fails the test.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_pick_model.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st

lab = st.load("lab")
proof = st.load("proof")
prices = st.load("prices")
pick = st.load("pick_model")
REAL_ROUTE, REAL_ROW = proof.route, proof.row  # the fixture replaces both; the parity test puts them back

USAGE = {"input": 1000.0, "output": 200.0, "cache_read": 0.0, "cache_write": 0.0}
ALIASES = {"mid": ["mid", "mid-alias"]}


def figures(score, band="reliable", source="lab", usage=USAGE):
    return {"band": band, "cause": None, "score": score, "mean": 0.9, "runs": 10, "web_measured": False,
            "usage_mean": usage, "source": source}


def table(**by_model):
    """Invented prices: the first number is the price of input, the second of output, per million tokens."""
    given = {"cheap": (1.0, 2.0), "mid": (3.0, 6.0), "dear": (10.0, 20.0), "other": (0.5, 1.0), **by_model}
    return {"models": {m: {"input_usd_per_mtok": p[0], "output_usd_per_mtok": p[1], "cache_read_usd_per_mtok": 0.1,
                           "cache_write_usd_per_mtok": 1.0} for m, p in given.items() if p is not None}}


ADAPTERS = {"cheap": "h1", "mid": "h1", "dear": "h1", "other": "h2", "free": "h1"}


@pytest.fixture
def world(monkeypatch, tmp_path):
    """The knobs of a test: the figures by source, the adapters, the aliases and the price table."""
    knobs = {"lab": {"cheap": figures(0.80), "mid": figures(0.85), "dear": figures(0.88), "other": figures(0.95)},
             "local": {}, "community": {}, "adapters": dict(ADAPTERS), "table": table(), "route_calls": 0, "standing_calls": 0}

    def standing(skill):
        knobs["standing_calls"] += 1
        return {"skill": skill, "version": "1.0.0", "lab_models": list(knobs["adapters"]), "adapters": dict(knobs["adapters"]),
                "models": knobs["lab"], "local": knobs["local"], "community": knobs["community"], "web_cases": [],
                "evidence_images": []}

    def forbidden(*a, **k):
        raise AssertionError("pick_model must not touch the image or measurement checks nor the release")

    def route(*a, **k):
        knobs["route_calls"] += 1
        raise AssertionError("proof.route was called")

    monkeypatch.setattr(lab, "standing", standing)
    monkeypatch.setattr(lab, "models", lambda: list(knobs["adapters"]))
    monkeypatch.setattr(lab, "names_of", lambda model: list(ALIASES.get(model, [model])) if model in knobs["adapters"] else (
        list(ALIASES["mid"]) if model == "mid-alias" else [model]))
    (tmp_path / "skills" / "review").mkdir(parents=True)
    monkeypatch.setattr(lab, "ROOT", str(tmp_path))
    monkeypatch.setattr(lab, "image", forbidden)
    monkeypatch.setattr(lab, "measurement_problem", forbidden)
    monkeypatch.setattr(lab, "reference", forbidden)
    monkeypatch.setattr(proof, "route", route)
    monkeypatch.setattr(proof, "row", forbidden)
    monkeypatch.setattr(prices, "load", lambda path=None: knobs["table"])
    return knobs


def run(skill="review", adapter="h1", *authors):
    return pick.recommend(skill, adapter, list(authors))


# --- without --stronger-than -------------------------------------------------------------------------------------------


def test_the_cheapest_reliable_pair_of_the_adapter_is_the_first_pair_auto_ranks(world):
    r = run()
    assert (r["model"], r["rule"], r["band"], r["score"], r["author_score"]) == ("cheap", "cheapest", "reliable", 0.80, None)
    # the same pair proof.expected_cost and proof._best rank first for those figures
    standing = lab.standing("review")
    pairs = []
    for model in lab.models():
        fig = proof._best(standing["models"].get(model), None, None)
        pairs.append({"model": model, "names": lab.names_of(model), "adapter": standing["adapters"][model], **fig})
    reliable = [p for p in pairs if p["adapter"] == "h1" and p["band"] == "reliable"]
    first = min(reliable, key=lambda p: (proof.expected_cost(p, world["table"]), -p["score"], p["model"]))
    assert first["model"] == r["model"]


def test_pairs_of_other_adapters_are_ignored(world):
    world["lab"]["other"] = figures(0.99)  # the cheapest model, but on another adapter
    assert run(adapter="h1")["model"] == "cheap"
    assert run(adapter="h2")["model"] == "other"
    world["adapters"]["z"] = "h3"  # an adapter the gate file knows, with no evidence
    world["lab"]["z"] = figures(0.9, band="watch")
    assert run(adapter="h3")["model"] is None and run(adapter="h3")["rule"] == "none"


def test_a_pair_that_is_not_reliable_is_not_a_candidate(world):
    world["lab"]["cheap"] = figures(0.80, band="watch")
    assert run()["model"] == "mid"


def test_pairs_without_a_price_or_a_usage_are_dropped_and_said(world):
    world["table"] = table(cheap=None)
    world["lab"]["mid"] = figures(0.85, usage=None)
    r = run()
    assert r["model"] == "dear"
    assert "cheap has no price" in r["why"] and "mid has no measured usage" in r["why"]


def test_a_price_lacking_a_kind_the_runs_used_drops_the_pair(world):
    world["table"] = table()
    del world["table"]["models"]["cheap"]["output_usd_per_mtok"]
    r = run()
    assert r["model"] == "mid" and "cheap has no price for a kind its runs used" in r["why"]


def test_the_order_is_cost_then_higher_score_then_model_id(world):
    world["table"] = table(cheap=(1.0, 2.0), mid=(1.0, 2.0), dear=(1.0, 2.0))
    world["lab"].update({"cheap": figures(0.80), "mid": figures(0.90), "dear": figures(0.90)})
    assert run()["model"] == "dear"  # same cost, the two highest scores tie, the id decides
    world["lab"]["dear"] = figures(0.70)
    assert run()["model"] == "mid"  # same cost, the higher score
    world["table"] = table(cheap=(2.0, 2.0), mid=(1.0, 2.0), dear=(1.0, 2.0))
    assert run()["model"] == "mid"  # the lower cost beats the score


def test_the_source_order_of_best_decides_which_figures_a_pair_shows(world):
    world["lab"]["cheap"] = figures(0.50, band="watch")
    world["local"] = {"cheap": figures(0.82, source="local")}  # reliable by the person's own tests
    r = run()
    assert (r["model"], r["score"]) == ("cheap", 0.82) and "local evidence" in r["why"]
    world["local"] = {}
    world["community"] = {"cheap": figures(0.84, source="community")}  # ranks only
    r = run()
    assert (r["model"], r["score"]) == ("cheap", 0.84) and "community figures only" in r["why"]


def test_it_works_without_the_eval_image_and_never_calls_proof_route(world):
    # lab.image, lab.measurement_problem, lab.reference and proof.row all fail the test if called (see the fixture)
    run()
    run("review", "h1", "dear")
    assert world["route_calls"] == 0
    import ast
    from pathlib import Path
    tree = ast.parse((Path(pick.__file__)).read_text(encoding="utf-8"))
    called = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "proof"}
    assert "route" not in called and "row" not in called


# --- the reviewer rule ---------------------------------------------------------------------------------------------------


def test_stronger_is_the_cheapest_candidate_scoring_higher_than_the_author(world):
    world["lab"] = {"cheap": figures(0.80), "mid": figures(0.88), "dear": figures(0.90)}
    r = run("review", "h1", "cheap")
    assert (r["model"], r["rule"], r["score"], r["author_score"]) == ("mid", "stronger", 0.88, 0.80)
    r = run("review", "h1", "mid")
    assert (r["model"], r["rule"], r["author_score"]) == ("dear", "stronger", 0.88)


def test_equivalent_is_within_the_margin_and_not_the_author(world):
    world["lab"] = {"cheap": figures(0.83), "mid": figures(0.86), "dear": figures(0.88)}
    r = run("review", "h1", "dear")  # nobody is higher; mid is 0.02 below, cheap 0.05 below
    assert (r["model"], r["rule"], r["score"], r["author_score"]) == ("mid", "equivalent", 0.86, 0.88)


def test_the_margin_is_0_03_inclusive_and_a_larger_gap_gives_null(world):
    world["lab"] = {"cheap": figures(0.85), "mid": figures(0.84), "dear": figures(0.88)}
    r = run("review", "h1", "dear")
    assert (r["model"], r["rule"]) == ("cheap", "equivalent")  # 0.88 - 0.85 is exactly the margin
    world["lab"]["cheap"] = figures(0.849)
    world["lab"]["mid"] = figures(0.84)
    r = run("review", "h1", "dear")
    assert r["model"] is None and r["rule"] == "none" and r["author_score"] == 0.88
    assert "ask the person" in r["why"]


def test_the_author_is_never_its_own_reviewer(world):
    world["lab"] = {"cheap": figures(0.88), "mid": figures(0.86), "dear": figures(0.80)}
    r = run("review", "h1", "cheap")  # cheap is cheapest and equivalent to itself: it must be left out
    assert (r["model"], r["rule"]) == ("mid", "equivalent")
    world["lab"] = {"cheap": figures(0.88), "mid": figures(0.50), "dear": figures(0.50)}
    r = run("review", "h1", "cheap")
    assert r["model"] is None and r["rule"] == "none"


def test_an_author_with_no_figures_gives_null_with_a_reason(world):
    r = run("review", "h1", "free")  # a model of the gate file with no evidence
    assert r["model"] is None and r["rule"] == "none" and "free has no figures" in r["why"]
    r = run("review", "h1", "unlisted")  # a model outside the gate file
    assert r["model"] is None and "unlisted has no figures" in r["why"]
    r = run("review", "h1", "dear", "free")  # one author without figures is enough
    assert r["model"] is None and "free has no figures" in r["why"]


def test_with_two_authors_the_one_with_the_higher_score_counts_and_both_are_left_out(world):
    world["lab"] = {"cheap": figures(0.80), "mid": figures(0.86), "dear": figures(0.88), "other": figures(0.99)}
    world["adapters"]["x"] = "h1"
    world["lab"]["x"] = figures(0.87)
    world["table"] = table(x=(20.0, 40.0))
    r = run("review", "h1", "cheap", "mid")
    assert (r["model"], r["rule"], r["author_score"]) == ("dear", "stronger", 0.86)  # x also beats 0.86 but costs more
    r = run("review", "h1", "mid", "cheap")  # the order of the flags does not matter
    assert r["author_score"] == 0.86
    world["lab"] = {"cheap": figures(0.80), "mid": figures(0.86), "dear": figures(0.50)}
    r = run("review", "h1", "mid", "cheap")  # cheap is within no margin of mid and is an author anyway
    assert r["model"] is None


def test_aliases_are_accepted_for_the_author(world):
    world["lab"] = {"cheap": figures(0.80), "mid": figures(0.85), "dear": figures(0.88)}
    r = run("review", "h1", "mid-alias")
    assert (r["model"], r["rule"], r["author_score"]) == ("dear", "stronger", 0.85)


def test_the_bias_of_the_pessimistic_score_is_stated_when_an_author_is_given(world):
    world["lab"] = {"cheap": figures(0.80), "mid": figures(0.85), "dear": figures(0.88)}
    assert "more evidence" in run("review", "h1", "cheap")["why"]
    assert "more evidence" in run("review", "h1", "dear")["why"]  # also for null


# --- the output and the shell --------------------------------------------------------------------------------------------


def test_the_output_has_the_keys_of_the_spec_and_the_condition(world, capsys):
    assert pick.main(["--skill", "review", "--adapter", "h1", "--stronger-than", "cheap"], {}) == 0
    out = json.loads(capsys.readouterr().out)
    assert list(out) == ["model", "rule", "score", "author_score", "band", "why", "condition"]
    assert out["condition"] == "measured in the eval container; this run is not contained, and is supervised"


def test_a_null_recommendation_exits_zero(world, capsys):
    world["adapters"]["z"] = "h3"
    assert pick.main(["--skill", "review", "--adapter", "h3"], {}) == 0
    assert json.loads(capsys.readouterr().out)["model"] is None


def test_the_adapter_comes_from_the_environment_and_the_flag_wins(world, capsys):
    assert pick.main(["--skill", "review"], {"WORKBENCH_ADAPTER": "h2"}) == 0
    assert json.loads(capsys.readouterr().out)["model"] == "other"
    assert pick.main(["--skill", "review", "--adapter", "h1"], {"WORKBENCH_ADAPTER": "h2"}) == 0
    assert json.loads(capsys.readouterr().out)["model"] == "cheap"


def test_without_an_adapter_it_exits_2_asking_for_it(world, capsys):
    assert pick.main(["--skill", "review"], {}) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "--adapter" in captured.err and "WORKBENCH_ADAPTER" in captured.err
    assert world["standing_calls"] == 0


def test_a_lab_that_cannot_be_read_exits_1(world, monkeypatch, capsys):
    def broken(skill):
        raise lab.LabError("config", "the gate file is missing")

    monkeypatch.setattr(lab, "standing", broken)
    assert pick.main(["--skill", "review", "--adapter", "h1"], {}) == 1
    assert "the gate file is missing" in capsys.readouterr().err


def test_an_unknown_skill_exits_2_naming_it(world, capsys):
    assert pick.main(["--skill", "no-such-skill", "--adapter", "h1"], {}) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "no-such-skill" in captured.err


def test_an_adapter_no_model_uses_exits_2_but_a_known_one_without_a_reliable_pair_exits_0(world, capsys):
    assert pick.main(["--skill", "review", "--adapter", "nowhere"], {}) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "nowhere" in captured.err
    world["lab"] = {m: figures(0.8, band="watch") for m in world["lab"]}  # h1 is known, nothing is reliable on it
    assert pick.main(["--skill", "review", "--adapter", "h1"], {}) == 0
    assert json.loads(capsys.readouterr().out)["rule"] == "none"


def test_a_reliable_lab_figure_beats_a_reliable_local_one_and_local_beats_community(world):
    world["lab"]["cheap"] = figures(0.80)
    world["local"] = {"cheap": figures(0.90, source="local")}
    world["community"] = {"cheap": figures(0.95, source="community")}
    r = run()
    assert (r["model"], r["score"]) == ("cheap", 0.80) and "lab evidence" in r["why"]
    world["lab"]["cheap"] = figures(0.60, band="watch")
    r = run()
    assert (r["model"], r["score"]) == ("cheap", 0.90) and "local evidence" in r["why"]


def test_an_author_in_band_watch_with_a_score_is_the_baseline(world):
    world["lab"] = {"cheap": figures(0.70, band="watch"), "mid": figures(0.85), "dear": figures(0.88)}
    r = run("review", "h1", "cheap")
    assert (r["model"], r["rule"], r["author_score"]) == ("mid", "stronger", 0.70)


@pytest.mark.parametrize("scores,prices", [
    ({"cheap": 0.80, "mid": 0.85, "dear": 0.88}, {}),
    ({"cheap": 0.90, "mid": 0.90, "dear": 0.88}, {"mid": (1.0, 2.0)}),  # a tie on cost and on score: the id decides
    ({"cheap": 0.70, "mid": 0.86, "dear": 0.88}, {"cheap": (5.0, 5.0)}),
])
def test_the_first_candidate_is_the_model_proof_route_chooses(world, monkeypatch, tmp_path, scores, prices):
    """Parity: on the same figures, the real proof.route in mode auto and pick_model's first candidate agree."""
    image = "sha256:" + "a" * 64
    world["adapters"] = {m: "h1" for m in scores}
    world["lab"] = {m: {**figures(s), "images": [image]} for m, s in scores.items()}
    world["table"] = table(**prices)
    monkeypatch.setattr(proof, "route", REAL_ROUTE)
    monkeypatch.setattr(proof, "row", REAL_ROW)
    monkeypatch.setattr(lab, "proof_inputs", lambda skill: "inputs")
    monkeypatch.setattr(lab, "measurement_problem", lambda: None)
    monkeypatch.setattr(lab, "image", lambda: {"name": "img", "digest": image, "platform": "p", "source": "local", "setup": None})
    monkeypatch.setattr(lab, "reference", lambda model=None: {"model": model, "adapter": "h1", "route": "r"})
    cfg = {"data_dir": str(tmp_path / "data"), "default_model": None}
    chosen = proof.route(cfg, "review", {"web": False}, model="auto", key_found=lambda m: True, table=world["table"])
    ranked, _ = pick.candidates(pick.pairs("review"), "h1", world["table"])
    assert chosen["mode"] == "auto" and chosen["model"] == ranked[0]["model"] == run()["model"]
