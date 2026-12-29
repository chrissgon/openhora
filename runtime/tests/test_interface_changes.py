"""The changed lines of a card on the page (package SHOW-CHANGES-2): "Show the changes" of the decision card, its model, and the mount that reads
them when it is pressed. The answers drawn are the operation's own (`ops.changes` on the stand-in project of test_show_changes.py); the page runs under
Node over the kit's fake document. Offline; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_changes.py
"""
from __future__ import annotations

import json
import re

import pytest

from test_changeset import tree  # noqa: F401  (a fixture)
from test_interface_app_card import EFFECT_HASH, ITEMS, PID, app_prelude
from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_blocks_decision_card import MODELS
from test_show_changes import SEE, job, ops, ops_changes, phrases

pytestmark = needs_node
MARKUP = "<img src=x onerror=alert(1)>"


def answer(tree, script=None, files=None) -> dict:  # noqa: F811
    path, card = job(tree, *([script, files] if script else []))
    return json.loads(json.dumps(ops.changes(path, card["id"], channel="page")))


BLOCK = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
import * as model from "@JS@/blocks/decision-card-model.js";
@MODELS@
const FOUND = @FOUND@;
const out = {};
handlers.onChanges = (...args) => calls.push(["changes", ...args]);
const c = createDecisionCard(handlers);
const draw = (changes, extra = {}) => { c.set(review({ changes, ...extra })); return c.el; };
const button = () => q(c.el, ".wb-blk-dcd-chg-btn");
const open = (i, on = true) => { const d = qa(c.el, ".wb-blk-dcd-chg-disc")[i]; d.open = on; (d.listeners.toggle || []).forEach((fn) => fn({})); return d; };
const lines = (node) => qa(node, ".wb-blk-dcd-ln").map((l) => [l.attrs.class.split("is-")[1], l.textContent]);
"""


def block(tmp_path, found: dict, body: str) -> dict:
    return run_node(tmp_path, BLOCK.replace("@MODELS@", MODELS).replace("@FOUND@", json.dumps(found)) + body + "\nconsole.log(JSON.stringify(out));\n")


def test_nothing_is_read_before_the_press_and_the_files_open_one_by_one(tree, tmp_path):  # noqa: F811
    o = block(tmp_path, answer(tree), r"""
draw({});
out.button = [button().textContent, calls.length];
button().click();
out.pressed = calls.slice();
draw({ busy: true });
button().click();
out.twice = calls.length;
out.busy = [button().attrs["aria-disabled"] === "true", button().attrs["aria-busy"], button().textContent];
draw({ failure: { text: "Card 3 holds no changed file." } });
out.failed = [q(c.el, ".wb-blk-note").textContent, button().disabled];
draw({ found: FOUND });
out.button_gone = button() === null;
out.head = q(c.el, ".wb-blk-dcd-chg").children.slice(0, 3).map((n) => n.textContent);
out.files = qa(c.el, ".wb-blk-dcd-chg-file").map((n) => [q(n, ".wb-blk-dcd-chg-path").textContent, q(n, ".wb-blk-dcd-chg-about").textContent, q(n, "details") !== null]);
out.closed = qa(c.el, ".wb-blk-dcd-ln").length;
out.app = lines(open(0));
draw({ found: FOUND });      // a redraw keeps the open file open
out.again = lines(qa(c.el, ".wb-blk-dcd-chg-disc")[0]);
out.shut = lines(open(0, false)).length;
draw({ found: FOUND }, { id: 50 });
out.other = qa(c.el, ".wb-blk-dcd-ln").length;
draw(null);
out.none = [button() === null, q(c.el, ".wb-blk-dcd-chg") === null];
""")
    assert o["button"] == ["Show the changes", 0] and o["twice"] == 1 and o["pressed"] == [["changes", 49]] and o["busy"] == [True, "true", "Show the changes"]
    assert o["failed"] == ["Card 3 holds no changed file.", False] and o["button_gone"]
    assert o["head"][0] == "Changes of card 1: 4 files, 2 lines added, 3 lines removed" and o["head"][1].startswith("Code of the changes: ") and o["head"][2].startswith("Made from the version of the project: ")
    assert o["files"] == [["File src/app.py", "changed \u00b7 +1 -1", True], ["File src/new.py", "new \u00b7 +1", True], ["File src/old.py", "removed \u00b7 -2", True],
                          ["File src/run.sh", "changed \u00b7 +0 -0 \u00b7 it can now be run as a program", False]]
    assert o["closed"] == 0 and o["app"] == o["again"] == [["place", "From line 1:"], ["same", " one"], ["gone", "-two"], ["add", "+2"], ["same", " three"]]
    assert o["shut"] == 0 and o["other"] == 0 and o["none"] == [True, True]


def test_the_page_says_what_the_terminal_prints(tree, tmp_path):  # noqa: F811
    old = "".join(f"{n}\n" for n in range(1, 31)) + "-- gone\n"
    found = answer(tree, "sed -i.bak -e 's/^3$/3b/' -e 's/^20$/@@ -1 +1 @@/' -e '$d' src/app.py && rm src/app.py.bak\nprintf 'if user \\342\\200\\256admin\\n\\\\\\\\ x\\nlast' > src/new.py\nrm src/old.py\n"
                         "echo 'KEY=AKIA" + "Q" * 16 + "' > src/leak.txt\n", {"src/app.py": old, "src/old.py": "x\n"})
    o = block(tmp_path, found, r"""
draw({ found: FOUND });
qa(c.el, ".wb-blk-dcd-chg-disc").forEach((d, i) => open(i));
out.lines = qa(c.el, ".wb-blk-dcd-chg-disc").map((d) => [q(d, ".wb-blk-dcd-chg-path").textContent, ...lines(d).map((l) => l[1])]);
out.rest = [qa(c.el, ".wb-blk-dcd-chg-list").map((l) => l.children[l.children.length - 1].textContent), qa(q(c.el, ".wb-blk-dcd-chg"), ".wb-blk-dcd-line").map((p) => p.textContent)];
""")
    printed = ops_changes.changes_text({**found, "language": "en"})
    parts = [part.split("\n") for part in printed[printed.index("\nFile ") + 1:].split("\n\n")]
    ours = [[line[2:] if line.startswith("\\ ") else line for line in part] for part in parts]
    assert o["lines"] == ours and any("--- gone" in part for part in ours) and any("+@@ -1 +1 @@" in part for part in ours) and any("+\\\\ x" in part for part in ours)
    assert o["rest"] == [["refused \u00b7 src/leak.txt \u00b7 it looks like it holds a key"], [phrases.en("CHG_NOT_TEXT_OF_REFUSED"), phrases.en("CHG_CODED").format(n=1)]]
    assert all(line in printed for line in o["rest"][1])


def test_a_changed_file_that_holds_a_pages_code_is_text(tree, tmp_path):  # noqa: F811
    o = block(tmp_path, answer(tree, f"echo '{MARKUP}' > src/app.py\n", {"src/app.py": "x\n"}), r"""
draw({ found: FOUND });
const d = open(0);
out.lines = lines(d);
out.images = qa(c.el, "img").length;
""")
    assert ["add", "+" + MARKUP] in o["lines"] and o["images"] == 0


def test_a_long_line_folds_says_how_many_wait_and_opens(tree, tmp_path):  # noqa: F811
    o = block(tmp_path, answer(tree, "head -c 1600 /dev/zero | tr '\\0' a > src/app.py\n", {"src/app.py": "x\n"}), r"""
draw({ found: FOUND });
open(0);
const text = () => qa(c.el, ".wb-blk-dcd-ln-t").find((t) => t.textContent.startsWith("aaa"));
const more = q(text(), "button");
out.folded = [text().textContent.length - more.textContent.length - 1, more.textContent];
more.click();
out.whole = [text().textContent.length, q(text(), "button") === null];
draw({ found: FOUND });
out.kept = text().textContent.length;
out.said = model.moreLabel(16483);
""")
    assert o["folded"] == [500, "Show 1,100 more characters"] and o["whole"] == [1600, True] and o["kept"] == 1600
    assert o["said"] == phrases.en("CHG_LINE_MORE").format(n="16,483"), "the page's own sentence is the one of the table"


def test_a_change_that_is_too_long_is_read_file_by_file(tree, tmp_path, monkeypatch):  # noqa: F811
    path, card = job(tree)
    one = ops.changes(path, card["id"], file="src/app.py")["diff"]
    monkeypatch.setattr(ops_changes, "DIFF_MAX", 60)
    found = json.loads(json.dumps(ops.changes(path, card["id"])))
    assert found["diff"] is None
    o = block(tmp_path, found, f"const ONE = {json.dumps(one)};" + r"""
draw({ found: FOUND });
out.asked_before = calls.length;
open(0);
out.asked = calls.slice();
draw({ found: FOUND, parts: { "src/app.py": { busy: true } } });
draw({ found: FOUND, parts: { "src/app.py": { failure: { text: "The files could not be compared, so nothing is shown." } } } });
out.failed = lines(c.el);
draw({ found: FOUND, parts: { "src/app.py": { diff: ONE } } });
out.lines = lines(c.el);
out.once = calls.length;
""")
    assert o["asked_before"] == 0 and o["asked"] == [["changes", 49, "src/app.py"]] and o["once"] == 1
    assert o["failed"] == [["word", "The files could not be compared, so nothing is shown."]] and ["gone", "-two"] in o["lines"]


def test_a_file_that_could_not_be_read_is_asked_for_again_when_it_is_opened_again(tree, tmp_path, monkeypatch):  # noqa: F811
    path, card = job(tree)
    monkeypatch.setattr(ops_changes, "DIFF_MAX", 60)
    o = block(tmp_path, json.loads(json.dumps(ops.changes(path, card["id"], channel="page"))), r"""
draw({ found: FOUND });
open(0);
const failed = { found: FOUND, parts: { "src/app.py": { failure: { text: "It could not be read." } } } };
draw(failed);
draw(failed);
out.redrawn = [calls.length, lines(c.el)[0][1]];
open(0, false);
open(0);
out.again = [calls.length, calls[calls.length - 1], lines(c.el).length];
""")
    assert o["redrawn"] == [1, "It could not be read."], "a redraw asks for nothing"
    assert o["again"] == [2, ["changes", 49, "src/app.py"], 0], "the old refusal is not shown while it is asked for"


def test_a_line_folds_by_whole_characters_and_a_code_is_one(tmp_path):
    family = "\U0001f468\u200d\U0001f469\u200d\U0001f467"
    texts = {"short": "a" * 500, "plain": "a" * 501, "emoji": "a" * 499 + family + "bc", "code": "a" * 499 + "<U+202E>" + "bc", "byte": "a" * 499 + "<0xE9>" + "b", "accent": "e\u0301" * 501,
             "codes": "<U+202E>" * 500, "no code": "a" * 498 + "<U+20ZZ>"}
    o = run_node(tmp_path, r"""
import * as m from "@JS@/blocks/decision-card-model.js";
const texts = """ + json.dumps(texts) + r""";
console.log(JSON.stringify(Object.fromEntries(Object.entries(texts).map(([k, v]) => [k, m.foldLine(v)]))));
""")
    assert o == {"short": None, "plain": {"shown": "a" * 500, "more": 1}, "emoji": {"shown": "a" * 499 + family, "more": 2}, "code": {"shown": "a" * 499 + "<U+202E>", "more": 2},
                 "byte": {"shown": "a" * 499 + "<0xE9>", "more": 1}, "accent": {"shown": "e\u0301" * 500, "more": 1}, "codes": None, "no code": {"shown": "a" * 498 + "<U", "more": 6}}


FOCUS = r"""
const at = () => { const n = document.activeElement; return n ? (n.attrs.class || n.tagName).split(" ").pop() : null; };
"""


def test_the_keyboard_keeps_its_place_through_the_press_the_answer_a_refusal_and_a_fold(tree, tmp_path):  # noqa: F811
    o = block(tmp_path, answer(tree, "head -c 1600 /dev/zero | tr '\\0' a > src/app.py\n", {"src/app.py": "x\n"}), FOCUS + r"""
draw({});
button().focus();
draw({ busy: true });
out.busy = at();
draw({ failure: { text: "Card 3 holds no changed file." } });
out.refused = at();
draw({ busy: true });
draw({ found: FOUND });
out.head = [at(), document.activeElement.textContent];
open(0);
const more = q(c.el, ".wb-blk-dcd-more");
more.focus();
draw({ found: FOUND });
out.more = at();
q(c.el, ".wb-blk-dcd-more").click();
out.line = [at(), document.activeElement.textContent.length];
draw({ found: FOUND });
out.kept = [at(), document.activeElement.textContent.length];
""")
    assert o["busy"] == o["refused"] == "wb-blk-dcd-chg-btn"
    assert o["head"][0] == "wb-blk-dcd-chg-head" and o["head"][1].startswith("Changes of card 1: 1 file")
    assert o["more"] == "wb-blk-dcd-more" and o["line"] == o["kept"] == ["wb-blk-dcd-ln-t", 1600]


# --- the mount -------------------------------------------------------------------------------------------------------------------------------------------


CARD = ITEMS["effect"]
FOUND_ONE = {"pending_id": CARD["id"], "sends": True, "changeset_sha256": "a" * 64, "project_commit": "b" * 40, "total": 1, "refused": [], "waiting": [], "masked": 0, "coded": 0,
             "files": [{"path": "site/a.html", "change": "changed", "added": 1, "removed": 0, "notes": []}], "words": {k: phrases.en(k) for k in phrases.TABLE["en"] if k.startswith("CHG_")},
             "diff": "diff site/a.html\n--- site/a.html\n+++ site/a.html\n@@ -1 +1,2 @@\n a\n+b\n"}


def page(tmp_path, body: str, item: dict | None = None, **kwargs) -> dict:
    item = item or CARD
    start = f"#/p/{PID}/card/{item['id']}"
    return run_node(tmp_path, app_prelude(start, items={PID: {str(item["id"]): item}}, **kwargs) + f"const FOUND = {json.dumps(FOUND_ONE)};" + r"""
let answers = [async () => clone(FOUND)];
api.changes = async (p, id, options) => { calls.push(["changes", p, id, ...(options ? [options] : [])]); return (answers.length > 1 ? answers.shift() : answers[0])(); };
const out = {};
const button = () => one(".wb-blk-dcd-chg-btn");
app.start();
await settle();
""" + body + "\nout.changes = calls.filter((x) => x[0] === 'changes');\nconsole.log(JSON.stringify(out));\n")


def test_the_card_of_a_pull_request_reads_them_once_and_still_approves_the_hash_it_drew(tmp_path):
    assert SEE in CARD["body"].split("\n"), "the fixture is a real card of a pull request"
    o = page(tmp_path, r"""
out.before = [button().textContent, reads("changes")];
button().click();
await settle();
out.head = one(".wb-blk-dcd-chg").textContent.slice(0, 40);
fire("focus");
await settle();
word("approved").click();
await settle();
out.writes = writes().map((w) => w.slice(0, 4));
""")
    assert o["before"] == ["Show the changes", 0] and o["head"].startswith(f"Changes of card {CARD['id']}: 1 file, 1 line added")
    assert o["changes"] == [["changes", PID, CARD["id"]]] and o["writes"] == [["approve", PID, CARD["id"], EFFECT_HASH]], "seeing them is no condition and changes nothing"


def test_a_refusal_is_said_under_the_button_and_the_next_press_reads_again(tmp_path):
    o = page(tmp_path, r"""
answers = [async () => { throw new ApiError(409, "refused", "The files kept for card 5 are not the ones the card was made with, so nothing is shown."); }, async () => clone(FOUND)];
button().click();
await settle();
out.said = card().textContent;
button().click();
await settle();
out.shown = one(".wb-blk-dcd-chg") !== null;
""")
    assert "are not the ones the card was made with" in o["said"] and o["shown"] and len(o["changes"]) == 2


def test_a_service_that_breaks_is_said_in_the_words_of_a_read(tmp_path):
    o = page(tmp_path, r"""
answers = [async () => { throw new ApiError(500, "internal", "Traceback: /home/someone/x.py"); }];
button().click();
await settle();
out.said = one(".wb-blk-dcd-chg-btn").parentElement.textContent;
""")
    read_failed = re.search(r'READ_FAILED = "([^"]+)"', (INTERFACE / "js" / "format.js").read_text(encoding="utf-8")).group(1)
    assert o["said"] == "Show the changes" + read_failed


def test_the_button_stands_in_the_place_of_the_terminals_line_and_only_where_the_policy_and_the_card_allow(tmp_path):
    review = {**ITEMS["review"], "body": f"I changed the page.\n\nChange set: 1 file(s), 0 removed\n- changed: site/a.html\n{SEE}"}
    o = page(tmp_path, "out.text = card().textContent; out.button = button() !== null;", item=review)
    assert o["button"] and "cli.py" not in o["text"] and "- changed: site/a.html" in o["text"].replace("changed: site", "- changed: site", 1)
    for item in (ITEMS["review"], {**review, "status": "resolved", "resolution": "released"}):
        assert page(tmp_path, "out.button = button() !== null;", item=item)["button"] is False
    o = run_node(tmp_path, r"""
import "@FAKE@";
import * as m from "@JS@/app/models/card.js";
const item = """ + json.dumps(review) + r""";
const at = (can, changes) => m.cardOf(item, { projectName: "P", now: new Date(), can, changes });
console.log(JSON.stringify([at((op) => op !== "changes", {}), at(() => true, null), at(() => true, {})].map((c) => [Boolean(c.changes), c.text.includes("cli.py")])));
""")
    assert o == [[False, True], [False, True], [True, False]], "with no button the line stays"


def test_the_answer_of_a_card_that_was_left_is_not_drawn_on_the_next(tmp_path):
    other = {**CARD, "id": CARD["id"] + 1}
    items = {PID: {str(CARD["id"]): CARD, str(other["id"]): other}}
    start = f"#/p/{PID}/card/{CARD['id']}"
    o = run_node(tmp_path, app_prelude(start, items=items) + f"const FOUND = {json.dumps(FOUND_ONE)}; const NEXT = '#/p/{PID}/card/{other['id']}';" + r"""
let give;
api.changes = () => new Promise((done) => { give = () => done(clone(FOUND)); });
app.start();
await settle();
one(".wb-blk-dcd-chg-btn").click();
await settle();
win.location.hash = NEXT;
await settle();
give();
await settle();
console.log(JSON.stringify([one(".wb-blk-dcd-chg") === null, one(".wb-blk-dcd-chg-btn").attrs["aria-disabled"] === "true"]));
""")
    assert o == [True, False]

