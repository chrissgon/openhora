"""What the video review says and lists (API-B6, corrections D and E): the sound section has its own line, a sound is said to be kept only when it was, a download names
where each file comes from, the picks are asked only of the slots that have candidates, a refused download hides nothing that stands, and every effect of the review is
listed with "Remove". The real dialog under the fake document with a stand-in client. No browser, no service, no model. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_said_and_listed.py
"""
from __future__ import annotations

import sys
import re
from pathlib import Path

from test_interface_steps_running import KIT
from interface_kit import needs_node, run_lobby_node as run_node  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import captions  # noqa: E402

SOUND = KIT + r"""
// no picture slot at all: what the sound search and the keeping say is still drawn, inside the sound section
const bare = { ...VIEW(), slots: [], audio: { bed: null, events: [], sfx: [], library: { music: [{ id: "bed-1" }], sfx: [] } } };
const sounds = ["video-audio-approve", "audio-find", "audio-fetch", "audio-keep", "audio-listen-file"];
let kept = { stored: false, message: "That sound is over the size limit." };
const api = { audioFind: async (p, kind, words, confirm) => { const id = ++jobs; end[id] = { result: confirm ? { confirmed: true, find: "f1", kind, message: "1 sound found.", candidates: [{ candidate: "c1", title: "A", source: "shelf", licence: "cc0-1.0" }] } : { confirmed: false, sha256: "c".repeat(64), kind, message: "These words would be sent: rain." } }; return { job: id }; },
  audioFetch: async (p, find, candidate, confirm) => { const id = ++jobs; end[id] = { result: confirm ? { confirmed: true, fetched: true, message: "Downloaded." } : { confirmed: false, sha256: "c".repeat(64), fetched: false, message: "A file would be downloaded." } }; return { job: id }; },
  audioKeep: async (p, find, candidate, role, confirm) => (confirm ? kept : { stored: false, preview: { id: "rain-1", licence: "cc0-1.0" } }) };
const x = make({ view: bare, allowed: [...ALL, ...sounds], director: DIRECTOR });
Object.assign(x.api, extra(), api);
const review = createCaptionReview({ api: x.api, project: "proj", entry: () => null, host: () => "127.0.0.1", refresh: async () => {} });
const sect = () => tag(review.el, "section").find((s) => tag(s, "h4").some((h) => textOf(h) === "Sound"));
const lines = () => byClass(sect(), "wb-cr-sound-line").map(textOf);
await review.open(1, "review"); await settle();
const field = tag(review.el, "input").find((i) => i.attrs["aria-label"] === "Words to search music online");
field.value = "rain"; (field.listeners.input || []).forEach((fn) => fn({}));
click(btn(review.el, "Find music")); await settle(); click(btn(review.el, "Send the words and search")); await settle();
out.found = { lines: lines(), role: byClass(sect(), "wb-cr-sound-line").map((n) => n.attrs.role) };
click(btn(review.el, "Listen")); await settle(); click(btn(review.el, "Download to listen")); await settle();
const keepIt = async () => { click(btn(review.el, "Keep")); await settle(); click(btn(review.el, "Keep this sound")); await settle(); return lines(); };
out.refused = await keepIt();
kept = { stored: false };
out.silent = await keepIt();
kept = { stored: true, replayed: false };
out.kept = await keepIt();
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_sound_section_says_what_happened_and_never_that_a_sound_was_kept_when_it_was_not(tmp_path):
    got = run_node(tmp_path, SOUND)
    assert got["found"] == {"lines": ["1 sound found."], "role": ["status"]}
    assert got["refused"] == ["That sound is over the size limit."]
    assert got["silent"] == ["The sound was not kept."]
    assert got["kept"] == ["The sound is kept in the library."]


PICKS = KIT + r"""
const two = { ...view, slots: [view.slots[0], { ...view.slots[0], slot: "beat9" }, { ...view.slots[0], slot: "beat11" }] };
two.slots[0] = { ...two.slots[0], pick: "web:item-1" };
const rows = [{ slot: "beat7", candidates: [{ col: 1, pick: "web:item-1", source: "web", licence: "unverified", title: "A", page_host: "pages.example" }] },
  { slot: "beat9", candidates: [{ col: 1, pick: "shelf:item-2", source: "shelf", licence: "cc0-1.0", title: "B" }] }, { slot: "beat11", candidates: [] }];
async function search(shown) {
  const r = open({ view: shown });
  await r.review.open(1, "review"); await settle();
  click(btn(r.el, "Find media")); await settle(); click(btn(r.el, "Send the words and search")); await settle();
  finish(jobs, { result: { ...found, slots: rows } }); await settle();
  return r;
}
let r = await search(two);
out.missing = { fetch: off(r.el, "Fetch the picks"), line: byClass(r.el, "wb-cr-missing").map(textOf) };
r.review.el.close(); await settle();
two.slots[1] = { ...two.slots[1], pick: "shelf:item-2" };
r = await search(two);
out.ready = { fetch: off(r.el, "Fetch the picks"), line: byClass(r.el, "wb-cr-missing").map(textOf) };
click(btn(r.el, "Fetch the picks")); await settle();
out.words = byClass(r.el, "wb-cr-fetch-words").map(textOf);
// a download that the service refused: the set that stood is read again and stays on the page; one that voided it stays hidden
const downloaded = { confirmed: true, sheet: "sheet.png", message: "2 files downloaded.", assets: [{ slot: "beat7", file: "asset-aaaaaaaaaaaa.png" }] };
let stands = true;
r.api.videoMediaApprove = async () => { sent.push(["read"]); if (!stands) throw new Error("no_set: find the media first"); return { approved: false, sha256: "a".repeat(64), set: { assets: [{ slot: "beat7", sha256: "a".repeat(64), source: "shelf", licence: "cc0-1.0" }] } }; };
const fetchAgain = async (answer) => { click(btn(r.el, "Fetch the picks")); await settle(); click(btn(r.el, "Download them")); await settle(); finish(jobs, answer); await settle(); };
const slotPictures = () => tag(r.el, "img").filter((i) => /for slot/.test(i.attrs.alt || "")).length;
await fetchAgain({ result: downloaded });
out.downloaded = slotPictures();
await fetchAgain({ state: "failed", error: { message: "source_off: a pick comes from a source this project no longer uses" } });
out.stood = { pictures: slotPictures(), said: says(r.el, "source_off"), reads: sent.filter((c) => c[0] === "read").length, approve: off(r.el, "Read the media set") };
stands = false;
await fetchAgain({ state: "failed", error: { message: "too_large: the files are over the limit" } });
out.voided = { pictures: slotPictures(), said: says(r.el, "too_large") };
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_download_asks_for_the_picks_that_can_be_made_names_their_source_and_hides_nothing_that_stands(tmp_path):
    got = run_node(tmp_path, PICKS)
    assert got["missing"] == {"fetch": True, "line": ["Slot beat9 still needs a pick."]}
    assert got["ready"] == {"fetch": False, "line": []}, "beat11 has no candidate: it is left without a picture"
    assert got["words"] == ["1 file, from shelf."], "the line is the service's own"
    assert got["downloaded"] == 1
    assert got["stood"]["pictures"] == 1 and got["stood"]["said"] and got["stood"]["reads"] >= 1, got["stood"]
    assert got["voided"] == {"pictures": 0, "said": True}


EFFECTS = KIT + r"""
const effects = KINDS.map((kind, n) => ({ id: `e${n + 1}`, kind, word_from: n, word_to: n + 1, lost: false }));
const r = open({ view: { ...view, effects } });
await r.review.open(1, "review"); await settle();
const list = tag(r.el, "ul").find((u) => u.attrs["aria-label"] === "Effects");
out.lines = list.children.map((li) => textOf(tag(li, "p")[0]));
click(btn(list.children[0], "Remove")); await settle();
out.sent = r.calls.filter((c) => c[0] === "edit").map((c) => c[4]);
console.log(JSON.stringify(out));
"""


@needs_node
def test_every_kind_of_effect_is_listed_by_a_plain_name_with_its_place_and_remove(tmp_path):
    got = run_node(tmp_path, EFFECTS.replace("KINDS", repr(list(captions.EFFECT_KINDS))))
    names = ["Zoom in", "Flash", "Dip", "Black and white", "Colour tint"]
    assert len(captions.EFFECT_KINDS) == len(names), "a new kind of effect needs a plain name"
    assert got["lines"] == [f"{name} over words {n} to {n + 1}" for n, name in enumerate(names)]
    assert got["sent"] == [[{"op": "effect", "id": "e1", "remove": True}]]


# ---- LIVE-FIX 3 (fault 11): no sentence sends a person to a terminal, or names "this machine", but the listed ones ---------------------

# why each stays: the token is read where the platform runs (#1303); what only the person who looks after the platform does, with the command the
# README records (#1308); the sound library's two lines (W2-165); a video's files and approval are taken only where the platform runs (LAN policy)
WHY_ENTRY, WHY_THERE, WHY_SOUND, WHY_LAN = "#1303", "#1308", "W2-165", "video over the local network"
TERMINAL_EXCEPTIONS = {
    "app/models/board.js": {WHY_THERE: ["The eval image is not on this machine.", "run it from the terminal (run-next or run-step)", "Run the next task from the terminal",
                                         "Get past it from the terminal"]},
    "app/models/control.js": {WHY_THERE: ['"the terminal"']},
    "app/models/drawer.js": {WHY_THERE: ["accept it in the terminal with accept-config", '"terminal"', "Run in the terminal"]},
    "app/models/tour.js": {WHY_THERE: ["the consent to give in the terminal"]},
    "app/mount/longform.js": {WHY_THERE: ["in the terminal"]},
    "blocks/agent-settings.js": {WHY_THERE: ["It is ended in the terminal.", "A wider mode is set in the terminal", "Consent, given in the terminal"]},
    "blocks/audit-model.js": {WHY_THERE: ['"terminal"']},
    "blocks/copy.js": {WHY_ENTRY: ["run it in a terminal", "It prints the token in the terminal"]},
    "screens/entry_gate.js": {WHY_ENTRY: ["Run this in a terminal"]},
    "blocks/place-channel.js": {WHY_THERE: ["It is accepted in the terminal."]},
    "screens/control_connections.js": {WHY_THERE: ["It is accepted in the terminal."]},
    "blocks/place-forms.js": {WHY_LAN: ["sent only through this computer's own page"]},
    "blocks/place-new-source.js": {WHY_THERE: ['"This computer"']},
    "control-model.js": {WHY_THERE: ['"this machine"']},
    "longform/lobby-captions-model.js": {WHY_LAN: ["watched and approved on this computer's own page"], WHY_SOUND: ["Add a sound in the terminal"]},
    "longform/lobby-captions.js": {WHY_LAN: ["on this computer's own page"]},
    "longform/lobby-instructions.js": {WHY_THERE: ["is done in the terminal"]},
    "longform/lobby-routines.js": {WHY_THERE: ["done in the terminal"]},
    "permissions.js": {WHY_THERE: ["a wider mode is a terminal command to copy"]},
}
STRINGS = re.compile(r'"(?:[^"\\]|\\.)*"|`(?:[^`\\]|\\.)*`|\'(?:[^\'\\]|\\.)*\'')


def said_of_the_computer() -> list:
    """(file, string) of every string of the page's modules that names a terminal or the computer; the demo's and the old page's own modules are left out."""
    root = Path(__file__).resolve().parents[2] / "interface" / "js"
    found = []
    for path in sorted(root.rglob("*.js")):
        name = path.relative_to(root).as_posix()
        if name.split("/")[0] in ("mocks", "cards", "vendor"):
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            code = line.strip()
            if code.startswith(("//", "*", "/*")):
                continue
            code = re.sub(r"/\*.*?\*/", "", re.sub(r"(?<![:\\])//.*$", "", code))
            found += [(name, s) for s in STRINGS.findall(code) if re.search(r"terminal|this machine|this computer|127\.0\.0\.1", s, re.I)
                      and s.strip("\"'`") != "127.0.0.1"]
    return found


def test_no_sentence_of_the_page_sends_a_person_to_a_terminal_but_the_listed_ones():
    found = said_of_the_computer()
    listed = [(name, part) for name, reasons in TERMINAL_EXCEPTIONS.items() for parts in reasons.values() for part in parts]
    unlisted = [(name, s) for name, s in found if not any(n == name and part in s for n, part in listed)]
    assert unlisted == [], "change the sentence, or list it here with the issue that keeps it"
    stale = [(name, part) for name, part in listed if not any(n == name and part in s for n, s in found)]
    assert stale == [], "a listed exception the page no longer says"
