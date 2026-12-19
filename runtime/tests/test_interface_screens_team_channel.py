"""Tests of SCREEN-7, the team channel (interface/js/screens/team_channel.js, its demo interface/demo/screen-team_channel.js and its section of
interface/css/screens.css), against its boards s7-c and s7-p: on the computer the building view's chrome with the bottom panel open on its Team tab, the
Team column first and the Feed beside it; on the phone the sheet at full with the tabs and the Team column alone; the team channel's states the screen
passes to the block (UB-05b); and FLOW-35, erasing the team chat: the erase control, the dialog "Erase the team channel" (UB-09), its Cancel, Escape, Erase,
in-flight line and failure, and the erased channel. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_team_channel.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO

CSS = INTERFACE / "css" / "screens.css"
HEADING = "/* --- SCREEN-07 Team channel, the bottom panel's Team tab --- */"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


# A few readers of a drawn frame, shared by the scripts below.
READERS = r"""
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
// a selector of the fake document is split at spaces, so a label with spaces is matched here
const lab = (root, label) => root.querySelectorAll("[aria-label]").find((n) => n.getAttribute("aria-label") === label) || null;
const texts = (root, selector) => root.querySelectorAll(selector).map((n) => n.textContent);
const tabsOf = (root) => root.querySelectorAll("[role=tab]").map((t) => [t.textContent, t.getAttribute("aria-selected")]);
const teamOf = (root) => {
  const team = root.querySelectorAll("[role=region]").find((r) => r.getAttribute("aria-label") === "Team" && r.querySelector("textarea"));
  const chat = lab(team, "Team channel");
  return {
    rows: chat ? chat.children.length : 0, text: team.textContent,
    mentions: team.querySelectorAll("a").filter((a) => a.textContent.startsWith("@")).map((a) => [a.textContent, a.getAttribute("href")]),
    links: team.querySelectorAll("a").filter((a) => !a.textContent.startsWith("@") && a.textContent !== "Reception").map((a) => [a.textContent, a.getAttribute("href")]),
    erase: Boolean(lab(team, "Erase the team channel")), composer: Boolean(team.querySelector("textarea")) && team.querySelector("textarea").getAttribute("placeholder") === "Write to the team",
    send: team.querySelector("[aria-label=Send]") ? team.querySelector("[aria-label=Send]").disabled : null,
  };
};
"""


@needs_node
def test_the_demo_draws_both_frames_of_the_board_with_their_captions(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-team_channel.js";
import { SCREENS } from "@DEMO@/screens.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const entry = SCREENS.find((s) => s.slug === "team_channel");
console.log(JSON.stringify({ keys: Object.keys(drawn), want: [...entry.frames, ...entry.views, ...entry.holidays],
  captions: Object.fromEntries(Object.entries(drawn).map(([k, v]) => [k, v.caption])), classes: Object.values(drawn).map((v) => v.el.attrs.class) }));
""")
    assert out["keys"] == out["want"] == ["s7-c", "s7-p"]
    assert out["captions"] == {"s7-c": "1440 px, the bottom panel open on its Team tab", "s7-p": "390 px, the sheet at full"}
    assert out["classes"][0].startswith("wb-scr-desk") and out["classes"][1] == "wb-scr-phone"


@needs_node
def test_the_computer_frame_opens_the_bottom_panel_on_the_team_tab_with_the_team_first(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import { drawScreen } from "@DEMO@/screen-team_channel.js";
""" + READERS + r"""
const screen = drawScreen("desk", backdrop);
const { frame } = screen;
const panel = frame.panel.el;
const card = panel.querySelector("section");
const cols = card.children[1];
const feedCol = cols.children[2];
console.log(JSON.stringify({
  frame: frame.el.attrs.class, world: frame.world.children[0].attrs.class, card: card.attrs.class, name: card.getAttribute("aria-label"),
  tabs: tabsOf(card.children[0]), pill: card.children[0].querySelector("button.pui-chip").textContent,
  order: cols.children.map((c) => c.getAttribute("aria-label") || c.getAttribute("role")),
  lines: feedCol.querySelectorAll("li").length, heading: texts(feedCol, "[role=heading]"), day: feedCol.querySelector("select").value,
  search: feedCol.querySelector("input").getAttribute("placeholder"), team: teamOf(card),
  handle: panel.children[1].getAttribute("aria-label"),
  top: frame.top.el.textContent.includes("Northwind site"), follow: frame.follow.el.textContent.includes("Add the pricing page"),
  list: frame.list.el.textContent.includes("Back to the city"), rail: frame.rail.el.classList.contains("is-placed"), toasts: frame.toasts.el.textContent,
  controls: frame.controls.el.querySelectorAll("button").map((b) => b.getAttribute("aria-label")),
  overlay: [frame.overlay.attrs.class, frame.overlay.hidden],
}));
""")
    assert out["frame"] == "wb-scr-desk has-follow has-panel is-panel-open", "the bottom panel stands open; the list, rail and toasts above it"
    assert out["world"] == "ground is-desk", "the world is the caller's backdrop"
    assert "is-open" in out["card"] and "is-team-first" in out["card"] and out["name"] == "Feed and Team"
    assert out["tabs"] == [["Feed", "false"], ["Team", "true"], ["Replay", "false"]]
    assert out["pill"] == "3 new"
    assert out["order"] == ["Team", "separator", "Feed"], "Team selected: the Team on the left, the Feed second"
    assert out["lines"] == 9 and out["heading"] == ["Today"] and out["day"] == "today" and out["search"] == "Search the feed"
    team = out["team"]
    assert team["rows"] == 5 and team["erase"] and team["composer"] and team["send"] is True, "five rows, the erase control, the composer, Send disabled while empty"
    for words in ("You: ", "add the Pro plan to the pricing page, and ask ", "for the cards in three sizes.", "10:02", "Reception",
                  "I made one plan for request #12, Add the pricing page: a task for Ada. Clara is not in the plan: it has no design task.",
                  "10:05 · plan approved", "10:12 · task done · Write the pricing copy", "keep the price list to one line per plan.", "queued", "10:42"):
        assert words in team["text"], words
    assert team["mentions"] == [["@Ada", "#/p/northwind-site/agent/ada"], ["@Clara", "#/p/northwind-site/agent/clara"], ["@Ada", "#/p/northwind-site/agent/ada"]]
    assert team["links"] == [["one plan", "#/p/northwind-site/decision/40"], ["10:05 · plan approved", "#/p/northwind-site/chain/12"],
                             ["10:12 · task done · Write the pricing copy", "#/p/northwind-site/chain/12"]]
    assert out["handle"] == "Hide the feed"
    assert out["top"] and out["follow"] and out["list"] and out["rail"], "the building view's chrome around the panel"
    assert "Bruno" in out["toasts"] and "Northwind site" in out["toasts"]
    assert out["controls"] == ["Zoom out", "Zoom in", "Fit", "Edit the office"]
    assert out["overlay"] == ["wb-scr-overlay", True], "nothing over the world"


@needs_node
def test_the_phone_frame_holds_the_sheet_at_full_with_the_tabs_and_the_team_alone(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import { drawScreen } from "@DEMO@/screen-team_channel.js";
""" + READERS + r"""
const screen = drawScreen("phone", backdrop);
const { frame } = screen;
const sheet = frame.shell.sheet.el;
const body = sheet.children[2];
const card = body.children[0];
console.log(JSON.stringify({
  shell: frame.shell.el.attrs.class, sheet: sheet.attrs.class, region: sheet.getAttribute("aria-label"), position: frame.shell.sheet.position(),
  grip: sheet.children[0].getAttribute("aria-label"), lineHidden: sheet.children[1].hidden, bodyHidden: body.hidden,
  card: [card.attrs.class, card.getAttribute("aria-label"), card.getAttribute("role"), card.children.length], head: card.children[0].attrs.class,
  regions: [sheet, ...body.querySelectorAll("[role=region]")].map((r) => r.getAttribute("aria-label")),
  tabs: tabsOf(card.children[0]), feedColumn: Boolean(card.querySelector("select")), team: teamOf(card),
  zoomInert: "inert" in frame.shell.zoom.attrs, world: frame.world.attrs.class,
  bar: frame.shell.bar.el.textContent.includes("Northwind site"),
  headRow: card.children[0].children.map((c) => c.getAttribute("aria-label") || c.attrs.class),
  teamFirst: card.children[1].children[0].children[0].attrs.class,
}));
""")
    assert "is-sheet-full" in out["shell"] and "is-full" in out["sheet"] and out["position"] == "full"
    assert out["region"] == "Team, full" and out["grip"] == "Panel size, full"
    assert out["lineHidden"] and not out["bodyHidden"], "at full the sheet shows what it holds, not its one line"
    assert out["card"] == ["pui-card wb-scr-07-pcard", None, None, 2] and out["head"] == "pui-card-header wb-scr-07-phead"
    assert out["regions"] == ["Team, full", "Team"], "the sheet's region and the team block's: the screen's card adds no third landmark named Team"
    assert out["tabs"] == [["Feed", "false"], ["Team", "true"], ["Replay", "false"]]
    assert not out["feedColumn"], "the phone draws the Team alone, no feed column"
    team = out["team"]
    assert team["rows"] == 5 and not team["erase"] and team["composer"], "the erase control stands in the tab row, not in the team's column"
    assert "I made one plan for request #12" in team["text"] and "queued" in team["text"]
    assert out["zoomInert"], "at full the world and what floats over it take no focus"
    assert out["world"] == "ground is-phone" and out["bar"]
    assert out["headRow"] == ["Bottom panel", "wb-scr-07-gap", "Erase the team channel"], "the erase control at the right end of the tab row (R2-5)"
    assert out["teamFirst"] != "wb-blk-feed-tools wb-blk-team-head", "no second row with \"Team\" under the tabs"


FLOW = r"""
import "@FAKE@";
import { createScreen, eraseLead } from "@JS@/screens/team_channel.js";
import { boardModel, ERASED, ERASE } from "@DEMO@/screen-team_channel.js";
""" + READERS + r"""
const calls = [];
const result = {};
for (const layout of ["desk", "phone"]) {
  const screen = createScreen({ layout, backdrop, handlers: {
    panel: { onErase: () => calls.push([layout, "erase"]), onSend: (t) => calls.push([layout, "send", t]), onTab: (t) => calls.push([layout, "tab", t]), agentHref: (a) => `#/a/${a}` },
    erase: { onCancel: () => calls.push([layout, "cancel"]), onConfirm: (also) => calls.push([layout, "confirm", also]) },
  } });
  const model = boardModel();
  screen.set(model);
  const root = screen.el;
  const team = root.querySelectorAll("[role=region]").find((r) => r.getAttribute("aria-label") === "Team" && r.querySelector("textarea"));
  const scope = layout === "phone" ? root.querySelector(".wb-scr-07-pcard") : root;
  lab(layout === "phone" ? scope : team, "Erase the team channel").click();
  scope.querySelectorAll("[role=tab]").find((t) => t.textContent === "Feed").click();
  const field = team.querySelector("textarea");
  field.value = "Ada, one line per plan";
  for (const fn of field.listeners.input || []) fn({});
  const sendEnabled = !team.querySelector("[aria-label=Send]").disabled;
  team.querySelector("[aria-label=Send]").click();
  // the caller answers the erase control: the dialog stands over the screen
  screen.set({ ...model, erase: { ...ERASE } });
  const overlay = screen.frame.overlay;
  const dialog = screen.dialog();
  const opened = { overlay: [overlay.attrs.class, overlay.hidden], open: dialog.el.open, title: dialog.card.querySelector("h2").textContent,
    lead: dialog.card.querySelector("p").textContent, check: dialog.card.querySelector("label") ? dialog.card.querySelector("label").textContent : null,
    buttons: dialog.card.querySelectorAll("button").map((b) => b.getAttribute("aria-label") || b.textContent), focus: document.activeElement === dialog.safe,
    reached: dialog.card.querySelectorAll("li").length };
  // Cancel: the dialog goes, the overlay empties, the handler is told
  dialog.safe.click();
  const cancelled = { overlay: [overlay.attrs.class, overlay.hidden], open: dialog.el.open, kids: overlay.children.length };
  screen.set({ ...model, erase: null });
  // Escape closes a new dialog the same way
  screen.set({ ...model, erase: { ...ERASE } });
  const again = screen.dialog();
  for (const fn of again.el.listeners.cancel || []) fn({ preventDefault() {} });
  const escaped = { overlay: overlay.hidden, open: again.el.open };
  screen.set({ ...model, erase: null });
  // Erase with the memories too, the in-flight line, a failure, then the erased channel
  screen.set({ ...model, erase: { ...ERASE } });
  const third = screen.dialog();
  third.card.querySelector("input").checked = true;
  third.act.click();
  screen.set({ ...model, erase: { ...ERASE, busy: true } });
  const busy = { act: third.act.textContent, disabled: [third.safe.disabled, third.act.disabled], checked: third.card.querySelector("input").checked };
  screen.set({ ...model, erase: { ...ERASE, failure: "The service could not be reached. Is it still running? Nothing was erased." } });
  const failed = { alert: third.card.querySelector("[role=alert]").textContent, act: third.act.textContent, disabled: third.act.disabled,
    checked: third.card.querySelector("input").checked, open: third.el.open };
  screen.set({ ...model, erase: null, team: { items: ERASED, draft: "" } });
  const erased = { overlay: [overlay.attrs.class, overlay.hidden], open: third.el.open, team: teamOf(root),
    tombs: texts(root, "li").filter((t) => t.startsWith("erased on")).length };
  result[layout] = { opened, cancelled, escaped, busy, failed, erased, sendEnabled };
}
result.calls = calls;
result.leads = [eraseLead(12, 3), eraseLead(1, 1), eraseLead(4, 0)];
console.log(JSON.stringify(result));
"""


@needs_node
def test_flow_35_erases_the_team_chat_through_the_dialog_on_both_frames(tmp_path):
    out = node(tmp_path, FLOW)
    for layout in ("desk", "phone"):
        r = out[layout]
        assert r["opened"]["overlay"] == ["wb-scr-overlay is-dialog", False], layout
        assert r["opened"]["open"] and r["opened"]["focus"], "the dialog opens modal with the focus on Cancel"
        assert r["opened"]["title"] == "Erase the team channel"
        assert r["opened"]["lead"] == "This erases the team channel's 12 messages for good. 3 memories were made from them."
        assert r["opened"]["check"] == "Erase these memories too"
        assert r["opened"]["buttons"] == ["Close", "Cancel", "Erase"] and r["opened"]["reached"] == 5
        assert r["cancelled"] == {"overlay": ["wb-scr-overlay", True], "open": False, "kids": 0}
        assert r["escaped"] == {"overlay": True, "open": False}
        assert r["busy"]["act"].endswith("Erasing...") and r["busy"]["disabled"] == [True, True] and r["busy"]["checked"]
        assert r["failed"]["alert"] == "The service could not be reached. Is it still running? Nothing was erased."
        assert r["failed"]["act"] == "Erase" and not r["failed"]["disabled"] and r["failed"]["checked"] and r["failed"]["open"], "the failure keeps the dialog and the box"
        assert r["erased"]["overlay"] == ["wb-scr-overlay", True] and not r["erased"]["open"]
        assert r["erased"]["tombs"] == 3 and "10:30 · the team channel was erased" in r["erased"]["team"]["text"]
        assert r["erased"]["team"]["erase"] == (layout == "desk") and r["erased"]["team"]["composer"], "on the phone the erase control is in the tab row"
        assert r["sendEnabled"]
    for layout in ("desk", "phone"):
        mine = [c[1:] for c in out["calls"] if c[0] == layout]
        assert mine == [["erase"], ["tab", "feed"], ["send", "Ada, one line per plan"], ["cancel"], ["cancel"], ["confirm", True]], layout
    assert out["leads"] == ["This erases the team channel's 12 messages for good. 3 memories were made from them.",
                            "This erases the team channel's 1 message for good. 1 memory was made from it.",
                            "This erases the team channel's 4 messages for good."]


@needs_node
def test_the_demo_runs_flow_35_from_the_erase_control_to_the_erased_channel(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import { drawScreen } from "@DEMO@/screen-team_channel.js";
""" + READERS + r"""
const out = {};
for (const layout of ["desk", "phone"]) {
  let answer = null;
  const screen = drawScreen(layout, backdrop, (done) => { answer = done; });
  const team = () => screen.el.querySelectorAll("[role=region]").find((r) => r.getAttribute("aria-label") === "Team" && r.querySelector("textarea"));
  lab(layout === "phone" ? screen.el.querySelector(".wb-scr-07-pcard") : team(), "Erase the team channel").click();
  const dialog = screen.dialog();
  const opened = Boolean(dialog && dialog.el.open) && screen.frame.overlay.attrs.class === "wb-scr-overlay is-dialog";
  dialog.act.click();
  const busy = dialog.act.textContent;
  answer();
  out[layout] = { opened, busy, closed: screen.dialog() === null && screen.frame.overlay.hidden, tombs: texts(team(), "li").filter((t) => t.startsWith("erased on")).length };
}
console.log(JSON.stringify(out));
""")
    for layout in ("desk", "phone"):
        assert out[layout]["busy"].endswith("Erasing...")
        assert {**out[layout], "busy": None} == {"opened": True, "busy": None, "closed": True, "tombs": 3}, layout


@needs_node
def test_the_screen_passes_the_channel_states_of_the_board_to_the_block(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/team_channel.js";
import { boardModel } from "@DEMO@/screen-team_channel.js";
""" + READERS + r"""
const out = {};
for (const layout of ["desk", "phone"]) {
  const screen = createScreen({ layout, backdrop });
  const model = boardModel();
  const team = () => screen.el.querySelectorAll("[role=region]").find((r) => r.getAttribute("aria-label") === "Team" && (r.querySelector("textarea") || r.textContent.includes("may not send")));
  screen.set({ ...model, team: { items: [] } });
  const empty = team().textContent;
  screen.set({ ...model, team: { items: [{ kind: "person", parts: ["Ada add the Pro plan to the pricing page."], time: "10:42", status: "not-sent" }], error: "not-sent", draft: "Ada add the Pro plan to the pricing page." } });
  const notSent = { text: team().textContent, draft: team().querySelector("textarea").value };
  screen.set({ ...model, team: { items: [{ kind: "person", parts: ["Ada add the Pro plan to the pricing page."], time: "10:42" }], canSend: false } });
  const hidden = { text: team().textContent, composer: Boolean(team().querySelector("textarea")) };
  out[layout] = { empty, notSent, hidden };
}
console.log(JSON.stringify(out));
""")
    for layout in ("desk", "phone"):
        r = out[layout]
        assert "No message yet. Write to the team and mention agents with @." in r["empty"]
        assert "not sent" in r["notSent"]["text"] and "Not sent: the service is unreachable. Your text is kept below." in r["notSent"]["text"]
        assert r["notSent"]["draft"] == "Ada add the Pro plan to the pricing page."
        assert "This page may not send messages to the team." in r["hidden"]["text"] and not r["hidden"]["composer"]


def test_the_stylesheet_section_of_screen_7_is_one_line_rules_in_its_namespace_with_tokens_only():
    text = CSS.read_text(encoding="utf-8")
    assert text.count(HEADING) == 1
    body = text.split(HEADING + "\n", 1)[1].split("/* --- SCREEN-08", 1)[0]
    assert body.endswith("\n\n\n"), "the section ends with two blank lines"
    rules = [line for line in body.splitlines() if line.strip()]
    assert rules, "the section holds the phone sheet's layout"
    for line in rules:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert selector.strip().startswith(".wb-scr-07-"), f"{selector.strip()!r} is not in the section's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\.wb-blk", line), line
    assert ".wb-scr-07-pcard" in body and ".wb-scr-07-phead" in body and ".wb-scr-07-pteam" in body
    js = (INTERFACE / "js" / "screens" / "team_channel.js").read_text(encoding="utf-8")
    for name in re.findall(r"wb-scr-07-[a-z]+", js):
        assert f".{name} " in body, f"{name} is laid out in the section"
