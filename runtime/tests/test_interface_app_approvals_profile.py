"""The exact-content guard of the profile (path 6 of the interface plan's section 7.3, package C-3): in the agent drawer's Profile section,
`profile-set` carries the `base_sha256` of the `profile` answer that drew the text (the word `none` for a profile not written yet), and
`profile-accept` and `profile-reject` carry the sha256 of the proposal that answer drew; never a hash read at the click. A base belongs to the text it
guards: the Profile field (`blocks/agent-profile.js`) keeps the hash of the text it was filled from and Save gives it back with the text, so a draft kept
over a newer answer (another tab's save, a proposal accepted in the terminal) is saved over the older hash, and the service refuses it rather than write
over the change (SEC-1); the proposal's hash is the mount's, of the drawn answer.

The mount runs under Node over the kit's fake document with the real read cache and a fake client (the harness of test_interface_app_drawer.py). The
names and hashes are read from the demo fixture `interface/js/mocks/fixtures/profile.json` (the real operation's answer). After the section is drawn the
client's answer changes (another sha256, another proposal), so that a hash read at the click differs from the drawn one. The same guard is run over a
planted mount that reads the profile again at the click and sends its hashes, and must fail on it.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_approvals_profile.py
"""
from __future__ import annotations

import copy
import hashlib
import json

import pytest

from test_interface_app_drawer import PID, PROFILE, data, drive
from test_interface_blocks import needs_node

AGENT = PROFILE["agent"]
LATER_SHA = hashlib.sha256(b"the profile changed after the section was drawn").hexdigest()
LATER_PROPOSAL = hashlib.sha256(b"another proposal after the section was drawn").hexdigest()
NEWEST_PROPOSAL = hashlib.sha256(b"a proposal after the read that followed the Save").hexdigest()
EDITED = PROFILE["text"] + "\n## Added on the page\nOne line the person typed.\n"

SAVE_ACCEPT_REJECT = r"""
await tab("Profile");
const field = Array.from(drawer().querySelectorAll("textarea")).filter((t) => t.attrs["aria-label"] === "Profile text")[0];
out.drawnText = field.value;
out.proposal = drawer().textContent.includes(PROPOSAL_TEXT);
out.before = writes();
// the service's answer changes after the section was drawn: a hash read at the click would be these
answers.profile.sha256 = LATER_SHA;
if (answers.profile.proposal) answers.profile.proposal.sha256 = LATER_PROPOSAL;
field.value = EDITED;
(field.listeners.input || []).forEach((fn) => fn({}));
out.after = {};
for (const word of ["Save", "Accept", "Reject"]) {
  const at = mark();
  const button = byText(drawer(), word);
  if (button) button.click();
  await settle();
  out.after[word] = since(at);
  // the Save is followed by a read, which draws the section anew; the answer changes again after that drawing
  if (word === "Save" && answers.profile.proposal) answers.profile.proposal.sha256 = NEWEST_PROPOSAL;
}
out.final = body().textContent;
"""


def run(tmp_path, *, profile: dict | None = None, plant: str = "null", cannot: list | None = None) -> dict:
    answer = copy.deepcopy(profile if profile is not None else PROFILE)
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in (
        ("PROPOSAL_TEXT", (answer.get("proposal") or {}).get("text") or "no proposal"), ("LATER_SHA", LATER_SHA), ("LATER_PROPOSAL", LATER_PROPOSAL), ("NEWEST_PROPOSAL", NEWEST_PROPOSAL),
        ("EDITED", EDITED)))
    return drive(tmp_path, consts + SAVE_ACCEPT_REJECT, agent=AGENT, answers=data(profile=answer), plant=plant, cannot=cannot)


def guard(out: dict, base: str, proposal: str | None) -> None:
    """Each write carries the hash of the profile answer that drew the section, and nothing is read at the click. An accepted Save is followed by one
    read of the profile, the one that ends the wait for what was written (KEEP-TYPED)."""
    assert out["before"] == [], "drawing the Profile section sends nothing"
    assert out["after"]["Save"] == [["profileSet", PID, AGENT, EDITED, base], ["profile", PID, AGENT]], "Save sends the text with the base hash of the drawn answer"
    if proposal is None:
        assert out["after"]["Accept"] == [] and out["after"]["Reject"] == [], "no proposal drawn, nothing to accept or reject"
        return
    assert out["after"]["Accept"] == [["profileAccept", PID, AGENT, proposal]], "Accept sends the drawn proposal's sha256"
    assert out["after"]["Reject"] == [["profileReject", PID, AGENT, proposal]], "Reject sends the drawn proposal's sha256"


@needs_node
def test_save_accept_and_reject_send_the_hashes_of_the_answer_that_drew_the_profile(tmp_path):
    out = run(tmp_path)
    assert out["drawnText"] == PROFILE["text"] and out["proposal"] is True
    guard(out, PROFILE["sha256"], LATER_PROPOSAL)


@needs_node
def test_a_profile_not_written_yet_is_saved_over_the_base_none(tmp_path):
    absent = {**copy.deepcopy(PROFILE), "present": False, "sha256": None, "text": "", "template": PROFILE["text"], "proposal": None}
    out = run(tmp_path, profile=absent)
    assert out["drawnText"] == PROFILE["text"], "the text drawn is the starting template"
    guard(out, "none", None)


@needs_node
def test_a_planted_mount_that_reads_the_profile_at_the_click_fails_the_guard(tmp_path):
    plant = r"""(api) => {
  const fresh = async (p, n) => api.profile(p, n);
  return { ...api,
    profileSet: async (p, n, text) => api.profileSet(p, n, text, (await fresh(p, n)).sha256),
    profileAccept: async (p, n) => api.profileAccept(p, n, (await fresh(p, n)).proposal.sha256),
    profileReject: async (p, n) => api.profileReject(p, n, (await fresh(p, n)).proposal.sha256),
  };
}"""
    out = run(tmp_path, plant=plant)
    with pytest.raises(AssertionError):
        guard(out, PROFILE["sha256"], LATER_PROPOSAL)


@needs_node
def test_a_policy_without_the_profile_writes_sends_nothing_and_says_so(tmp_path):
    out = run(tmp_path, cannot=["profile-set", "profile-accept", "profile-reject"])
    assert out["after"] == {"Save": [], "Accept": [], "Reject": []}
    assert "The project's settings do not allow this on the page: profile-reject." in out["final"], "the refusal of the last one is said in the section"



NEWER = r"""
await tab("Profile");
const field = Array.from(drawer().querySelectorAll("textarea")).filter((t) => t.attrs["aria-label"] === "Profile text")[0];
if (MODE === "typed") { field.value = EDITED; (field.listeners.input || []).forEach((fn) => fn({})); }
if (MODE === "focused") field.focus();
// the profile changes elsewhere (another tab's save, a proposal accepted in the terminal) and the read brings the newer answer: the drawer draws again
answers.profile.text = NEWER_TEXT;
answers.profile.sha256 = LATER_SHA;
const handle = reads.use({ project: PID, read: "profile" }, api.profile, PID, AGENT);
await handle.reload();
handle.release();
mounted.update(ctx());
await settle();
if (MODE === "focused") document.activeElement = null;
out.shown = field.value;
const at = mark();
byText(drawer(), "Save").click();
await settle();
out.save = since(at).filter((c) => c[0] === "profileSet");
"""


def newer(tmp_path, mode: str) -> dict:
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in (("MODE", mode), ("EDITED", EDITED), ("LATER_SHA", LATER_SHA),
                                                                    ("NEWER_TEXT", NEWER_TEXT)))
    return drive(tmp_path, consts + NEWER, agent=AGENT, answers=data(profile=copy.deepcopy(PROFILE)))


NEWER_TEXT = PROFILE["text"] + "\n## Accepted in the terminal\nA line another writer added.\n"


@needs_node
def test_a_draft_kept_over_a_newer_profile_is_saved_with_the_base_it_was_typed_over(tmp_path):
    out = newer(tmp_path, "typed")
    assert out["shown"] == EDITED, "the draft stays in the field when the newer answer arrives"
    assert out["save"] == [["profileSet", PID, AGENT, EDITED, PROFILE["sha256"]]], \
        "Save sends the base of the text the draft was typed over, so the service refuses it rather than write over the newer file"


@needs_node
def test_an_older_text_still_shown_in_a_focused_field_is_saved_with_its_own_base(tmp_path):
    out = newer(tmp_path, "focused")
    assert out["shown"] == PROFILE["text"], "a focused field keeps the text it shows"
    assert out["save"] == [["profileSet", PID, AGENT, PROFILE["text"], PROFILE["sha256"]]], "the older text goes with its own base, never the newer one"


@needs_node
def test_an_untouched_field_follows_the_newer_profile_and_saves_with_its_base(tmp_path):
    out = newer(tmp_path, "untouched")
    assert out["shown"] == NEWER_TEXT, "an untouched field that is not focused shows the newer text"
    assert out["save"] == [["profileSet", PID, AGENT, NEWER_TEXT, LATER_SHA]], "the newer text goes with the newer base"
