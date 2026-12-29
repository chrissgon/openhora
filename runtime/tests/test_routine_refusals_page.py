"""The two refusals of a routine's form, said to the page without the terminal's words (runtime/ops_routines.py): a missing value of the flow, and `auto` with no provider.
The terminal's sentences do not change. The world is test_social_week_routine.py's. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_routine_refusals_page.py
"""
from __future__ import annotations

import pytest

import standin_tree as st
from test_social_week_routine import clock, make, ops, ops_core, ops_routines, social, world  # noqa: F401  (the fixtures)

phrases = st.load("phrases")


def refused(world, **given):  # noqa: F811
    with pytest.raises(ops_core.OpsError) as e:
        make(world, **given)
    assert e.value.code == 2 and ops.routines_read(world["path"])["routines"] == []
    return str(e.value)


def test_a_missing_value_is_said_to_the_page_with_the_forms_own_words(social):
    said = refused(social, params=[], channel="page")
    assert said == phrases.en("ROUTINE_NEEDS_VALUE").format(names="platform", example="platform=...") and "--" not in said
    assert "(--param name=value)" in refused(social, params=[], channel="terminal")


def test_auto_with_no_provider_names_the_providers_on_the_page_and_chooses_none(social):
    said = refused(social, model=None, channel="page")
    names = ", ".join(ops_routines._providers_for(ops_core.context(social["path"])["cfg"], ops_routines._flow(ops_core.context(social["path"]), "social-week")))
    assert names and said == phrases.en("ROUTINE_NEEDS_PROVIDER").format(providers=names) and "--" not in said
    assert "(--provider, repeated)" in refused(social, model=None, channel="terminal")


def test_the_providers_named_are_those_with_a_reliable_model_for_the_flows_skills(social, monkeypatch):
    pairs = [{"provider": "openrouter", "band": "reliable"}, {"provider": None, "band": "watch"}]
    monkeypatch.setattr(ops_routines.proof_rules, "row", lambda cfg, skill: {"pairs": pairs})
    loaded = ops_routines._flow(ops_core.context(social["path"]), "social-week")
    assert ops_routines._providers_for(ops_core.context(social["path"])["cfg"], loaded) == ["openrouter"]


@pytest.mark.parametrize("by_skill, named", [
    ({"mkt-content-plan": ["anthropic", "openrouter"], "mkt-social-copy": ["openrouter"], "design-brief": ["openrouter", "anthropic"], "design-execute": ["openrouter"]}, ["openrouter"]),
    ({"mkt-content-plan": ["anthropic"], "mkt-social-copy": ["openrouter"], "design-brief": ["anthropic"], "design-execute": ["anthropic"]}, ["anthropic", "openrouter"]),
])
def test_the_providers_named_serve_every_skill_and_else_any_of_them(social, monkeypatch, by_skill, named):
    monkeypatch.setattr(ops_routines.proof_rules, "row", lambda cfg, skill: {"pairs": [{"provider": p, "band": "reliable"} for p in by_skill[skill]]})
    cfg = ops_core.context(social["path"])["cfg"]
    assert ops_routines._providers_for(cfg, ops_routines._flow(ops_core.context(social["path"]), "social-week")) == named
