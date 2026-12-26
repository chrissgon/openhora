"""Tests of the page's words for the models (js/models.js, package P3, decision D38): the pickers' labels, a band, a cost, a recommendation
and a community-only pair, and the client's consent call. The old Floor's Agent tab that drew the model section is deleted with the old
page (X-1); the new page's consent guard is test_interface_app_approvals_consent.py. Offline, with the fake DOM of the other interface
tests; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_models.py
"""
from __future__ import annotations

from interface_kit import INTERFACE, needs_node, run_adjustments_node as run_node

# The model section of the old Floor's Agent tab (floor/agent-tab.js, floor-model.js) is deleted with the old page (X-1). The consent's
# exact-content guard of the new page is test_interface_app_approvals_consent.py (C-3); the client's half stays here.


def test_the_client_sends_the_consent_with_the_warnings_hash_and_never_accepts_for_the_person():
    api = (INTERFACE / "js" / "api.js").read_text(encoding="utf-8")
    assert "/consent`" in api and "warning_sha256" in api and "accept" not in api.split("export function giveConsent")[1].split("}\n")[0]


LABELS = r"""
import { agentModelLabel, communityWords, modelLabel, modelOptions } from "@JS@/models.js";

const price = { input: 0.14, output: 0.42, accessed: "2026-10-15", age_days: 0, stale: false };
const line = (model, extra = {}) => ({ model, skills: 5, reliable: 5, community_only: 0, expected_cost: 0.00042, band: "reliable", price, ...extra });
const out = {};
out.request = modelOptions([line("cheap"), line("dear", { reliable: 3, expected_cost: 0.0123 }), line("shared", { community_only: 5 }), line("bare", { price: null, expected_cost: null, reliable: 0 })], null, "cheap").map((o) => [o.value, o.label]);
out.noRecommendation = modelLabel(line("cheap"));
out.stale = modelLabel(line("old", { price: { ...price, stale: true, age_days: 106, accessed: "2026-07-01" } }));
out.community = [communityWords(line("a", { community_only: 1 })), communityWords(line("a", { community_only: 5 })), communityWords(line("a"))];
out.agent = [line("cheap"), line("dear", { reliable: 3 }), line("shared", { community_only: 5 }), { model: "auto" }, { model: "default" }, { model: "bare-old-service" }]
  .map((l) => agentModelLabel(l, "cheap"));
console.log(JSON.stringify(out));
process.exit(0);
"""


@needs_node
def test_the_pickers_say_each_models_band_its_cost_a_recommendation_and_that_a_community_only_pair_is_reviewed(tmp_path):
    got = run_node(tmp_path, LABELS)
    request = dict(got["request"])
    assert request[""].startswith("Chosen for you") and request["auto"].startswith("auto")
    assert request["cheap"] == ("cheap · reliable for 5 of 5 skills · about $0.00042 a run · $0.14 in, $0.42 out per million tokens (read 2026-10-15) · recommended"), request["cheap"]
    assert request["dear"].startswith("dear · reliable for 3 of 5 skills · about $0.01 a run") and "recommended" not in request["dear"]
    assert request["shared"].endswith("5 skills through community evidence alone: output reviewed") and "recommended" not in request["shared"]
    assert request["bare"] == "bare · reliable for 0 of 5 skills · no cost estimate: no price known · no price known"
    assert got["noRecommendation"].count("recommended") == 0
    assert "stale (106 days)" in got["stale"]
    assert got["community"] == ["one skill through community evidence alone: output reviewed", "5 skills through community evidence alone: output reviewed", ""]
    assert got["agent"] == ["cheap · reliable for 5 of 5 skills · about $0.00042 a run · recommended", "dear · reliable for 3 of 5 skills · about $0.00042 a run",
                            "shared · reliable for 5 of 5 skills · about $0.00042 a run · 5 skills through community evidence alone: output reviewed",
                            "auto (the cheapest model that is reliable for each skill)", "default (the request's, else the project's)", "bare-old-service"]


def test_the_models_module_decides_nothing_it_only_words_what_the_service_sent():
    source = (INTERFACE / "js" / "models.js").read_text(encoding="utf-8")
    assert "recommended_model" in source or "recommended" in source
    assert "Math.min" not in source and ".sort(" not in source, "no ranking on the page: the recommendation is the service's"


@needs_node
def test_the_words_of_the_language_chosen_for_a_request(tmp_path):
    got = run_node(tmp_path, r"""
import { requestLanguageWords } from "@JS@/models.js";
console.log(JSON.stringify(["pt-BR", "en", "", null, undefined, 3, {}].map((v) => requestLanguageWords(v))));
""")
    assert got == ["Language: pt-BR", "Language: en", "", "", "", "", ""]
