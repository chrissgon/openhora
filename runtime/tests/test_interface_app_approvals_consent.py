"""The exact-content guard of the consent (path 5 of the interface plan's section 7.3, package C-3): `give-consent` carries the sha256 of the warning
string the agent drawer's Model section drew (the service's `agents.consent_warning`, drawn verbatim) and the `config_sha256` of the same `agents`
answer, never a hash or a configuration read at the click, and never the service's constant (`autonomy.CONSENT_WARNING_SHA256`). Where the browser has
no `crypto.subtle` (a plain-http origin other than the loopback) no "I consent" button is drawn, only the terminal command; the same where the project's
policy does not list `give-consent`.

The mount runs under Node over the kit's fake document with the real read cache and a fake client (the harness of test_interface_app_drawer.py). The
case gives the drawn warning a sentence of its own, so that the hash of what was drawn and the service's constant differ, and changes the client's
answers after the section is drawn, so that a value read at the click differs from the drawn one. The same guard is run over two planted mounts (one
that sends the constant, one that reads the agents again at the click) and must fail on each, so that it is known to catch them.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_approvals_consent.py
"""
from __future__ import annotations

import copy
import hashlib
import json

import pytest

import standin_tree as st
from test_interface_app_drawer import AGENTS, OTHER, PID, data, drive
from test_interface_blocks import needs_node

AUTONOMY = st.load("autonomy")
WARNING = AGENTS["consent_warning"] + " This sentence is the case's own, so the drawn text is not the service's constant."
LATER_WARNING = WARNING + " Changed after the section was drawn."
LATER_CONFIG = hashlib.sha256(b"a configuration changed after the section was drawn").hexdigest()


def agents_for_consent() -> dict:
    """The agents answer with one agent in an autonomous mode, every gate-file model of it needing the consent, and the case's warning."""
    answer = copy.deepcopy(AGENTS)
    for row in answer["agents"]:
        if row["name"] == OTHER:
            row["mode"] = "autonomous"
            row["consent_warning"] = WARNING
            for command in row["model_commands"]:
                command["consent"] = command["model"] not in ("auto", "default")
    return answer


ANSWER = agents_for_consent()
ROW = next(a for a in ANSWER["agents"] if a["name"] == OTHER)
MODEL = next(c["model"] for c in ROW["model_commands"] if c["consent"])
COMMAND = next(c["command"] for c in ROW["model_commands"] if c["model"] == MODEL)

PICK_AND_CONSENT = r"""
await tab("Settings");
const radio = Array.from(drawer().querySelectorAll("input")).filter((i) => i.attrs["aria-label"] === MODEL)[0];
(radio.listeners.change || []).forEach((fn) => fn({}));
await settle();
out.drawnWarning = Array.from(body().querySelectorAll(".wb-blk-note-text")).filter((n) => n.textContent === DRAWN).length;
out.text = body().textContent;
out.button = byText(drawer(), "I consent") !== null;
out.before = writes();
// the service's answers change after the section was drawn: a value read at the click would be these
const later = answers.agents.agents.find((a) => a.name === AGENT);
later.consent_warning = LATER_WARNING;
later.config_sha256 = LATER_CONFIG;
answers.agents.config_sha256 = LATER_CONFIG;
const at = mark();
if (out.button) {
  byText(drawer(), "I consent").click();
  await waitFor(() => since(at).some((c) => c[0] === "giveConsent"), () => since(at));      // the mount hashes the warning first
}
await settle();
out.after = since(at);
"""


def run(tmp_path, *, plant: str = "null", cannot: list | None = None, subtle: bool = True, setup: str = "", agents: dict = ANSWER) -> dict:
    body = PICK_AND_CONSENT
    if not subtle:
        body = 'Object.defineProperty(globalThis, "crypto", { value: undefined, configurable: true });\nmounted.update(ctx());\n' + body
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in
                     (("MODEL", MODEL), ("DRAWN", WARNING), ("LATER_WARNING", LATER_WARNING), ("LATER_CONFIG", LATER_CONFIG)))
    return drive(tmp_path, consts + body, agent=OTHER, answers=data(agents=copy.deepcopy(agents)), plant=plant, cannot=cannot, setup=setup)


def guard(out: dict) -> None:
    """The consent sent is bound to what the Model section drew: its warning's sha256, its model, its mode, its answer's configuration; nothing read at the click."""
    assert out["before"] == [], "picking a model that needs the consent sends nothing: the consent is its own write"
    sent = [c for c in out["after"] if c[0] == "giveConsent"]
    assert len(sent) == 1, "one click of I consent sends one give-consent"
    assert [c[0] for c in out["after"]] == ["giveConsent"], "nothing is read at the click: no agents, no configuration"
    _, project, agent, fields = sent[0]
    assert (project, agent) == (PID, OTHER)
    assert fields["warning_sha256"] == hashlib.sha256(WARNING.encode("utf-8")).hexdigest(), "the sha256 of the warning the section drew"
    assert fields["warning_sha256"] != AUTONOMY.CONSENT_WARNING_SHA256, "never the service's constant"
    assert fields["config_sha256"] == ROW["config_sha256"], "the configuration's hash of the agents answer that drew the section"
    assert fields["model"] == MODEL and fields["mode"] == ROW["mode"]


@needs_node
def test_the_consent_sends_the_hash_of_the_warning_it_drew_and_the_configuration_of_that_answer(tmp_path):
    out = run(tmp_path)
    assert out["drawnWarning"] == 1, "the Model section draws the service's warning verbatim, and no sentence of its own"
    assert "I consent" in out["text"] and COMMAND in out["text"], "the button and the terminal command that gives the same consent"
    guard(out)


@needs_node
def test_a_model_with_no_limit_in_money_says_it_beside_the_warning_and_the_hash_stays_the_warnings(tmp_path):
    line = f"{MODEL} works with no limit in money, as you chose."
    answer = copy.deepcopy(ANSWER)
    for row in answer["agents"]:
        for command in row["model_commands"]:
            if row["name"] == OTHER and command["model"] == MODEL:
                command["no_limit"] = line
    out = run(tmp_path, agents=answer)
    assert line in out["text"] and out["text"].index(WARNING) < out["text"].index(line) < out["text"].index("I consent") and out["drawnWarning"] == 1
    guard(out)      # the sha256 is of the warning alone
    assert line not in run(tmp_path)["text"]


# A digest that answers after 100 ms, as one of a loaded machine may: longer than the turns `settle` waits.
SLOW_DIGEST = """const digest = crypto.subtle.digest.bind(crypto.subtle);
crypto.subtle.digest = async (...args) => { await new Promise((r) => setTimeout(r, 100)); return digest(...args); };
"""


@needs_node
def test_the_consent_is_awaited_however_long_the_digest_takes(tmp_path):
    guard(run(tmp_path, setup=SLOW_DIGEST))


@needs_node
def test_a_planted_mount_that_sends_the_services_constant_fails_the_guard(tmp_path):
    constant = AUTONOMY.CONSENT_WARNING_SHA256
    plant = ("(api) => ({ ...api, giveConsent: (p, n, f) => api.giveConsent(p, n, { ...f, warning_sha256: " + json.dumps(constant) + " }) })")
    out = run(tmp_path, plant=plant)
    with pytest.raises(AssertionError):
        guard(out)


@needs_node
def test_a_planted_mount_that_reads_the_agents_at_the_click_fails_the_guard(tmp_path):
    plant = r"""(api) => ({ ...api, giveConsent: async (p, n, f) => {
  const fresh = await api.agents(p);
  const row = fresh.agents.find((a) => a.name === n);
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(row.consent_warning));
  const hex = Array.from(new Uint8Array(bytes)).map((b) => b.toString(16).padStart(2, "0")).join("");
  return api.giveConsent(p, n, { ...f, config_sha256: row.config_sha256, warning_sha256: hex });
} })"""
    out = run(tmp_path, plant=plant)
    with pytest.raises(AssertionError):
        guard(out)


@needs_node
def test_without_crypto_subtle_no_consent_button_is_drawn_only_the_command(tmp_path):
    out = run(tmp_path, subtle=False)
    assert out["button"] is False and out["after"] == [], "a page that cannot hash the warning it drew draws no button and sends nothing"
    assert WARNING in out["text"] and COMMAND in out["text"], "the warning and the terminal command stay"


@needs_node
def test_a_policy_without_give_consent_draws_no_button(tmp_path):
    out = run(tmp_path, cannot=["give-consent"])
    assert out["button"] is False and out["after"] == []
    assert COMMAND in out["text"]
