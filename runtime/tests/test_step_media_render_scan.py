"""The side step `scan` of the step kind `media` and its delivery rows (package VQ-P9b-2; runtime/step_media.py `_scan`, runtime/deliver_document.py `scan`, `scan_view`): the
renderer's `scan --render` of the verified render is written as `render-scan.json` (the contract of P9b-3), a failure is `not_checked` with a closed reason and never stops the
delivery, the delivery document, its body and its card carry counts and kinds only, this computer's page quotes each line as read by the computer and not checked, and no
scanned line, host or scheme reaches a messaging card. The engine is the fake of media_kit, the store is the real one; every name is invented and every domain is `.example`.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_step_media_render_scan.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import standin_tree as st
from test_interface_floor import run_node as run_floor_node
from test_interface_lobby import needs_node
from media_kit import (flag, media, ops, ops_core, ops_step_seams, ops_steps, sha, step_media, steps, task_row, to_gate, work_file,
                       world)  # noqa: F401  (world is a fixture)

dd = st.load("deliver_document")
operations = st.load("operations")
cards = st.load("messaging_cards")
phrases = st.load("phrases")
REPO = Path(__file__).resolve().parents[2]

DIGEST = sha(b"the rendered video of Aster Lane " + b"one")
LINE = "Quick Lane Pharmacy open late"
HOST = "kiosk.example"
FOUND = {"codes": ["qr_action", "qr_link", "qr_text", "qr_unreadable", "text_found"],
         "text": {"lines": [{"line": LINE, "first_frame": 95, "last_frame": 130}], "chars": len(LINE), "cut": False},
         "qr": [{"kind": "link", "host": HOST, "scheme": None, "text": None, "first_frame": 95, "last_frame": 110, "frames": 6},
                {"kind": "action", "host": None, "scheme": "tel", "text": None, "first_frame": 200, "last_frame": 210, "frames": 4},
                {"kind": "text", "host": None, "scheme": None, "text": "TABLE 12 SECRET", "first_frame": 215, "last_frame": 220, "frames": 2}]}
SECRETS = (LINE, HOST, "tel", "SECRET", "TABLE 12", "Pharmacy")


def scan_file(world) -> dict:
    return json.loads(work_file(world, "render-scan.json").read_text())


def document(world, task, gate):
    ctx = ops_core.context(world["path"])
    return ops_step_seams.EffectFiles(ctx["cfg"]).read(task, 0, gate["payload_sha256"])


def test_the_scan_is_a_side_step_between_the_preview_and_the_document():
    kind = steps.kind_of("media")
    assert kind.order.index("verify") < kind.order.index("preview") < kind.order.index("scan") < kind.order.index("document")
    assert "scan" in kind.side_steps and step_media.TIMEOUTS["scan"] == 660
    assert step_media.CLEANUP["scan"] == ("render-scan.json", "render-media-scan.json")
    assert step_media.SCAN_REASONS == dd.SCAN_REASONS == ("scan_failed", "scan_timeout", "image_not_built")


def test_a_scan_that_found_nothing_writes_the_contract_and_changes_nothing_of_the_delivery(world):
    task, gate = to_gate(world)
    [call] = world["engine"].of("scan")
    folder = work_file(world, "x").parent
    assert call["cls"] == "renderer:video" and call["timeout"] == 660
    assert call["args"] == ["--render", str(folder / f"render-{DIGEST[:12]}.mp4"), "--sha256", DIGEST, "--edl", str(folder / "edl.json"), "--beats", str(folder / "beats.json"),
                            "--vocabulary", flag(call["args"], "--vocabulary")]
    assert flag(call["args"], "--vocabulary").endswith("video-presets.json")
    assert scan_file(world) == {"schema": 1, "render": f"render-{DIGEST[:12]}.mp4", "sha256": DIGEST, "status": "checked", "reason": None, "partial": False, "codes": [],
                                "lines": [], "qr": [], "fps": 30}
    doc = document(world, task, gate)
    assert "scan" not in doc and "scan" not in gate["payload"] and not any("SCAN" in line[0] for line in gate["payload"]["card"])


def test_what_the_render_held_is_written_as_the_contract_and_reaches_the_delivery_as_counts_and_kinds(world):
    world["engine"].scan_answer = FOUND
    task, gate = to_gate(world)
    assert scan_file(world) == {"schema": 1, "render": f"render-{DIGEST[:12]}.mp4", "sha256": DIGEST, "status": "checked", "reason": None, "partial": False,
                                "codes": sorted(FOUND["codes"]), "lines": FOUND["text"]["lines"], "qr": FOUND["qr"], "fps": 30}
    doc = document(world, task, gate)
    assert doc["scan"] == {"status": "checked", "reason": None, "partial": False, "texts": 1, "qr_link": 1, "qr_action": 1, "qr_text": 1, "qr_unreadable": 1}
    card = gate["payload"]["card"]
    assert ["CARD_VIDEO_RENDER_SCAN_FOUND", {"texts": "1", "qr": "3"}] in card
    assert ["CARD_VIDEO_RENDER_SCAN_KINDS", {"link": "1", "action": "1", "text": "1", "unreadable": "1"}] in card
    assert phrases.card_text(card).strip() == gate["body"].strip(), "the body is the card's English lines"
    assert gate["payload"]["effect"]["scan"] == "checked"


def test_the_operation_returns_the_rows_of_the_checked_file_quoted_with_their_time_and_the_deliver_item_holds_none_of_them(world):
    world["engine"].scan_answer = FOUND
    task, gate = to_gate(world)
    got = ops.video_render_scan(world["path"], task, channel="page")
    assert got["status"] == "checked" and got["task"] == task
    assert got["rows"] == [f'Text read by the computer, not checked: "{LINE}" at 0:03',
                           f"QR code with a link to {HOST}, at 0:03",
                           "QR code that starts an action (tel), at 0:06",
                           "QR code that holds a text code, at 0:07",
                           "A QR code was found that could not be read."]
    assert all("SECRET" not in row for row in got["rows"]), "a text code is shown by its kind, never its text"
    assert ops.video_render_scan(world["path"], task)["rows"] == got["rows"], "the terminal and a call that names no channel pass"
    assert "scan" not in gate["payload"], "the inbox item is served on the local network: it holds no row"
    blob = json.dumps(gate)
    for secret in SECRETS:
        assert secret not in blob, secret


def test_the_operation_says_why_a_scan_was_not_checked_and_answers_none_when_nothing_was_kept(world):
    world["engine"].fail["scan"] = ops_step_seams.StepServiceError("engine_failed", "timeout")
    task, gate = to_gate(world)
    got = ops.video_render_scan(world["path"], task, channel="page")
    assert got["status"] == "not_checked" and got["rows"] == [dd.SCAN_WORDS["not_checked_scan_timeout"]]
    work_file(world, "render-scan.json").unlink()
    assert ops.video_render_scan(world["path"], task, channel="page") == {"task": task, "status": "none", "rows": []}


def test_the_operation_is_refused_over_the_local_network_and_on_a_messaging_app(world):
    row = operations.by_name("video-render-scan")
    assert "video-render-scan" in operations.LAN_REFUSED_OPS and "video-render-scan" in operations.GROUPS["media"]["operations"]
    assert row["channels"] == ("terminal", "page") and row["model"] is False
    with pytest.raises(ops.OpsError):
        ops.video_render_scan(world["path"], 1, channel="messaging")


CARD = r"""
import { settle, all } from "@FAKE@";
import { createCard } from "@JS@/floor/cards.js";
const HASH = "c".repeat(64);
const calls = [];
let host = "127.0.0.1";
const env = () => ({ project: "p", now: () => new Date("2026-10-12T12:00:00Z"), requestIds: new Set([1]), links: { floor: (a) => `#/f/${a}`, lobby: () => "#/l", open: () => "#/x", parent: () => "#/p" },
  api: { videoRenderScan: async (p, id) => { calls.push([p, id]); return { status: "checked", rows: ['Text read by the computer, not checked: "<b>Pharmacy</b>" at 0:03', "QR code with a link to kiosk.example, at 0:03"] }; } },
  reread: async () => null, changed() {}, gone() {}, host: () => host });
const item = (scan) => ({ id: 31, kind: "effect", effect_word: "deliver", title: "Deliver the video", body: ["Platform: instagram", "Delivery document sha256 " + HASH].join("\n"),
  payload: { effect: scan ? { scan: "checked" } : {} }, payload_sha256: HASH, status: "open", actions: ["approved", "rejected"], agent: null, task_id: 9, run_id: null, created_at: "2026-10-12T09:00:00Z" });
const out = {};
const home = createCard(item(true), env()); await settle();
out.home = { lines: all(home.el, "ul.wb-dl-rows")[1].children.map((n) => n.textContent), calls: calls.length, html: all(home.el, "b").length > 0, hint: home.el.textContent.includes("Read by the computer in the finished video, not checked") };
host = "192.168.1.20";
const away = createCard(item(true), env()); await settle();
out.away = { text: away.el.textContent.includes("Pharmacy"), calls: calls.length };
host = "127.0.0.1";
const none = createCard(item(false), env()); await settle();
out.none = { text: none.el.textContent.includes("Pharmacy"), calls: calls.length };
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_deliver_card_lists_the_scan_rows_as_text_on_this_computers_page_only(tmp_path):
    got = run_floor_node(tmp_path, CARD)
    assert got["home"]["lines"] == ['Text read by the computer, not checked: "<b>Pharmacy</b>" at 0:03', "QR code with a link to kiosk.example, at 0:03"] and got["home"]["calls"] == 1
    assert got["home"]["html"] is False and got["home"]["hint"] is True, "text, never markup"
    assert got["away"] == {"text": False, "calls": 1} and got["none"] == {"text": False, "calls": 1}, "no read over the local network, none without a scan"


def test_the_messaging_card_carries_counts_and_kinds_and_never_a_scanned_line_host_or_scheme(world):
    world["engine"].scan_answer = FOUND
    task, gate = to_gate(world)
    doc = document(world, task, gate)
    seen = [gate["body"], gate["title"], json.dumps(gate["payload"]["card"]), json.dumps(gate["payload"]["effect"]), dd.body(doc, gate["payload_sha256"])]
    for lang in (None, {"language": "pt-BR"}):
        seen.append(phrases.card_text(gate["payload"]["card"], lang))
        for approvable in (True, False):
            for private in (True, False):
                shown = cards.effect_card_text(gate, lang, private=private, approvable=approvable)
                assert shown is not None
                seen.append(shown)
    assert len(seen) == 5 + 2 * (1 + 4)
    for text in seen:
        for secret in SECRETS:
            assert secret not in text, (secret, text)
    assert "1 text lines and 3 QR codes" in gate["body"] and "links 1, actions 1, text 1, not readable 1" in gate["body"]


@pytest.mark.parametrize("failure,reason", [(ops_step_seams.StepServiceError("not_configured"), "image_not_built"),
                                            (ops_step_seams.StepServiceError("engine_failed", "timeout"), "scan_timeout"),
                                            (ops_step_seams.StepServiceError("refused"), "scan_failed"),
                                            (RuntimeError("the engine broke"), "scan_failed")])
def test_a_scan_that_fails_is_not_checked_with_its_closed_reason_and_the_delivery_goes_on(world, failure, reason):
    world["engine"].fail["scan"] = failure
    task, gate = to_gate(world)      # the gate is reached: nothing stopped the delivery
    assert scan_file(world) == {"schema": 1, "render": f"render-{DIGEST[:12]}.mp4", "sha256": DIGEST, "status": "not_checked", "reason": reason, "partial": False, "codes": [],
                                "lines": [], "qr": [], "fps": 30}
    state = task_row(world, task)["step_state"]["steps"]["scan"]
    assert state["status"] == "done"
    doc = document(world, task, gate)
    assert doc["scan"] == {"status": "not_checked", "reason": reason, "partial": False, "texts": 0, "qr_link": 0, "qr_action": 0, "qr_text": 0, "qr_unreadable": 0}
    key = "CARD_VIDEO_RENDER_SCAN_NOT_CHECKED_" + reason.upper()
    assert [key, {}] in gate["payload"]["card"]
    assert phrases.text(key, None) == dd.SCAN_WORDS["not_checked_" + reason] and "was not checked" in dd.SCAN_WORDS["not_checked_" + reason]


@pytest.mark.parametrize("answer", [{"sha256": "f" * 64}, {"ok": False}, {"codes": ["made_up"]}, {"partial": True},
                                    {"text": {"lines": [{"line": "x" * 161, "first_frame": 1, "last_frame": 2}], "chars": 161, "cut": False}, "codes": ["text_found"]},
                                    {"qr": [{"kind": "link", "host": "not a host", "scheme": None, "text": None, "first_frame": 1, "last_frame": 2, "frames": 1}], "codes": ["qr_link"]}])
def test_an_answer_that_does_not_hold_is_not_checked_as_scan_failed(world, answer):
    world["engine"].scan_answer = answer
    task, gate = to_gate(world)
    assert scan_file(world)["status"] == "not_checked" and scan_file(world)["reason"] == "scan_failed"
    assert document(world, task, gate)["scan"]["reason"] == "scan_failed"


def test_a_scan_that_stopped_early_says_so_and_a_file_that_is_not_this_renders_shows_nothing(world):
    world["engine"].scan_answer = {"partial": True, "codes": ["scan_partial"]}
    task, gate = to_gate(world)
    assert document(world, task, gate)["scan"]["partial"] is True and ["CARD_VIDEO_RENDER_SCAN_PARTIAL", {}] in gate["payload"]["card"]
    assert ops.video_render_scan(world["path"], task, channel="page")["rows"] == ["The reading of the video stopped before its end."]
    ctx = ops_core.context(world["path"])
    store = ops_step_seams.MediaStore(ctx)
    render = {"name": f"render-{DIGEST[:12]}.mp4", "sha256": DIGEST}
    work_file(world, "render-scan.json").write_text(json.dumps({**scan_file(world), "sha256": "e" * 64}))
    assert step_media._scan_file(ctx, store, world["rid"], render) is None
    work_file(world, "render-scan.json").write_text(json.dumps({**scan_file(world), "sha256": DIGEST, "lines": [{"line": "a", "first_frame": 1, "last_frame": 2, "extra": 1}]}))
    assert step_media._scan_file(ctx, store, world["rid"], render) is None


def test_the_lines_p9a_read_in_a_drawn_picture_are_handed_to_the_scan_as_declared(world):
    class Store(ops_step_seams.MediaStore):
        def stock_scan(self, rid):
            return {"a" * 64: {"text": {"lines": ["SALE TODAY"]}, "qr": [{"kind": "link", "host": HOST, "scheme": None, "text": None}]}, "b" * 64: {"text": {"lines": ["NOT DRAWN"]}, "qr": []}}
    ctx = ops_core.context(world["path"])
    pctx = type("C", (), {"services": {"media_store": Store(ctx)}})()
    render = {"assets": [{"slot": "s1", "sha256": "a" * 64}], "name": "x", "sha256": "c" * 64}
    assert step_media._scan_media(pctx, pctx.services["media_store"], world["rid"], render) == {
        "assets": [{"slot": "s1", "text": {"lines": ["SALE TODAY"]}, "qr": [{"kind": "link", "host": HOST, "scheme": None, "text": None}]}]}
    assert step_media._scan_media(pctx, pctx.services["media_store"], world["rid"], {"name": "x", "sha256": "c" * 64}) == {}


def test_the_scan_files_go_with_the_render_when_the_step_is_prepared_again(world):
    world["engine"].scan_answer = FOUND
    task, gate = to_gate(world)
    work_file(world, "render-media-scan.json").write_text("{}")
    assert work_file(world, "render-scan.json").exists()
    ctx = ops_core.context(world["path"])
    pctx = ops_steps._context(ctx, task_row(world, task))
    kind = steps.kind_of("media")
    state = steps.state_of(kind, task_row(world, task)["step_state"])
    steps.prepare_again(pctx, kind, state, "remap")
    assert not work_file(world, "render-scan.json").exists() and not work_file(world, "render-media-scan.json").exists()
    assert "scan" not in state["steps"]


def test_the_new_words_are_phrases_in_both_languages_and_the_english_is_the_documents():
    for key, english in [("CARD_VIDEO_RENDER_SCAN_" + k.upper(), v) for k, v in dd.SCAN_WORDS.items()] + [("VID_SCAN_RENDER_" + k.upper(), v) for k, v in dd.SCAN_ROW_WORDS.items()]:
        assert phrases.TABLE["en"][key] == english, key
        assert key in phrases.TABLE["pt-BR"] and phrases.TABLE["pt-BR"][key] != english, key
    assert phrases.card_valid(dd.scan_lines({"scan": {"status": "checked", "reason": None, "partial": True, "texts": 2, "qr_link": 1, "qr_action": 0, "qr_text": 0, "qr_unreadable": 0}}))


@pytest.mark.parametrize("field,value", [("status", "maybe"), ("reason", "scan_failed"), ("texts", 100), ("qr_link", -1), ("partial", 1), ("extra", 1)])
def test_a_scan_summary_that_is_not_closed_is_refused_by_the_document(world, field, value):
    task, gate = to_gate(world)
    doc = document(world, task, gate)
    good = {"status": "checked", "reason": None, "partial": False, "texts": 1, "qr_link": 0, "qr_action": 0, "qr_text": 0, "qr_unreadable": 0}
    dd.check({**doc, "scan": good})
    with pytest.raises(ValueError):
        dd.check({**doc, "scan": {**good, field: value}})
