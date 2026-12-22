// The gallery's section of the phone shell (UB-19 and UB-19b): every state the two boards draw, built once as a function and drawn for the dark column and
// again for the light one. The parts that other blocks build (the world, the follow bar, the toasts, the agents' row, the list, the feed's line and what opens
// in the sheet but the inbox and the meters) stand in as labelled slots, never redrawn here. Fictional data only.

import { h } from "../js/dom.js";
import { createInbox } from "../js/blocks/inbox.js";
import { createPhoneBar } from "../js/blocks/phone-bar.js";
import { createPhoneSpend, createPhoneMeters } from "../js/blocks/phone-spend.js";
import { createPhoneSheet } from "../js/blocks/phone-sheet.js";
import { createPhoneShell, createPhoneGate } from "../js/blocks/phone-shell.js";
import { createToasts } from "../js/blocks/toasts.js";
import { TOPBAR, INBOX, LOOKS } from "./gallery-data.js";

const none = () => {};

// The figures of the boards: 85 % ($3.62), three credentials under 80 % ($2.41, main-key the most critical at 47 %), the limit ($4.12)
export const PHONE = {
  projects: TOPBAR.projects,
  selected: "northwind-site",
  sets: {
    warn: TOPBAR.sets.warn,
    ok: [...TOPBAR.sets.default, { name: "night-key", unit: "usd", usdRecorded: 0, usdReserved: 0, runs: 0, limit: 5 }],
    limit: TOPBAR.sets.error,
    default: TOPBAR.sets.default,
  },
  address: "192.0.2.10:8443",
  command: "openhora accept-config --project northwind-site",
};

const CAPTIONS = {
  "ub-19/bar": "Icon bar, the default, left to right: help, settings, the swap button, the project’s name with its chevron (it opens the list of projects), the list, the feed, and at the right end, nearest the finger, the inbox icon with its count (4 decisions in every accepted project, the badge in the theme colour). The most used controls sit on the right. Each control keeps the library’s 36 px height; the name is cut with an ellipsis and whole in its tooltip",
  "ub-19/bar-nothing-waits": "Icon bar, nothing waits: the plain inbox icon, no badge",
  "ub-19/bar-inbox-loading": "Icon bar, the inbox loading: a thin ring arc in the theme colour at the icon’s corner, no count; under reduced motion the arc holds still",
  "ub-19/bar-focus-list": "Icon bar, focus-visible on the list button (keyboard): Tab goes through the bar in its order, the ordinary ring (2 px, offset 2 px)",
  "ub-19/bar-one-project": "Icon bar with one project: no swap button, and the name, a plain label, still opens the list of projects (world-layout REQ-75); the name has the room it leaves",
  "ub-19/spend-warn": "The spend-today button at 85 %: the computer’s button widened to the row under the icon bar, in the soft colour of the most critical credential (amber from 80 %, green below), with the day’s total, that credential’s name and share at the right, the chevron, and its meter bar across the button; a tap shows every meter in the sheet at half, whose rows open the control room’s Costs tab (phone REQ-5, REQ-55)",
  "ub-19/spend-ok": "Three credentials, all below 80 %: the button is green and names main-key, the most critical at 47 %; the others wait in the sheet’s meters list, so the most critical credential is never the hidden one and no “+n” chip is needed",
  "ub-19/spend-limit": "At the limit: main-key at 100 %, the button and its bar in the error colour and the state icon an alert; the share is always written, so the colour never carries it alone",
  "ub-19/follow": "Follow bar on the phone, one line under the spend-today button while a request is tracked: the request chip, the title cut, “2 of 5 steps done” and the room chip (UB-07’s markup at 374 px)",
  "ub-19/toast": "A decision toast at the phone’s width: the screen less the 16 px gutters (358 px), its Close and Answer at the library’s height (UB-06’s markup)",
  "ub-19/line": "The collapsed sheet, its one line: the handle on top (a bar 40 by 4 px on a 24 px strip; its 44 px touch area is an invisible hit area above it), then the feed panel’s closed line as on a computer: the Feed, Team and Replay tabs, “3 new” and the newest line as a marquee",
  "ub-19/line-still": "The same line under reduced motion, with a line longer than the room: the marquee does not move and cuts the line with an ellipsis; a tap shows the whole line in the feed (phone EDGE-24, EDGE-43)",
  "ub-19/line-focus": "Focus-visible on the handle (keyboard): a button named “Panel size, collapsed”; Enter or Space cycles the positions, the arrow keys move one position",
  "ub-19/zoom": "The world controls float at the world’s bottom-right corner, above the marquee or the sheet: zoom out, zoom in and fit, in the computer’s order, at the library’s 36 px, each with a 44 px invisible hit area; fit always stands with the zoom buttons, never in the icon bar (maintainer, 2026-12-20), and the phone has no edit control",
  "ub-19/narrow": "Below 304 px the icon bar’s seven controls no longer fit (7 × 36 px, 6 gaps, the bar’s padding and its 8 px margins), so 320 px fits; the docs do not say which control gives way below 304 px, so that is not drawn",
  "ub-19/collapsed": "SCREEN-26, the default: the sheet collapsed. From the top: the icon bar, the spend-today button, the world filling the rest edge to edge (no band under it), the zoom buttons at its bottom right with the agents’ row on their line, left of them, and the sheet’s one line with its handle on top. A tap on the handle, or a drag of 24 px or more up from it or from the line, opens the sheet at half; a tap on the marquee opens the feed at half",
  "ub-19/inbox-full": "Full: the inbox, opened by a tap on the inbox icon (phone REQ-4, REQ-11), the oldest decision of the first group expanded with its exact content and its action words in one scroll. The icon bar stays visible, the counter included; the world under the sheet is inert and paused, and the spend-today button, the zoom buttons and the toasts are hidden. A tap on the handle goes back to half; Escape closes what the sheet holds before going up a level",
  "ub-19/list": "View of SCREEN-26 (s26-p-list): the list as a drawer from the left, opened by the icon bar’s list button, on its Rooms tab as every time it opens; the rooms, agents and working counts at its head, then the tabs, the search and the filters, the grouped rows with each step’s target. Below its head the body scrolls inside. The icon bar, the agents’ row, the zoom buttons and the sheet’s line stay",
  "ub-19/dragging": "Dragging up, a still frame: the sheet follows the finger, the feed showing as it rises; the zoom buttons are put away while the sheet rises, and the agents’ row with them. On release it ends at the nearest position, and a drag of 24 px or more always moves at least one. The motion is described, not drawn; under reduced motion the sheet moves with no easing",
  "ub-19/card-full": "A card at full, opened by the raised hand in the world, the amber list row or a toast’s Answer (phone REQ-11): UB-15’s phone card copied unchanged: the head names the kind, the agent and the project (cut first, whole in its tooltip) over a line; then the title, the exact content, “Nothing is sent before you approve this content.”, the optional note and one button per word of its actions in one row at the control height, the content from the top; the hash bound to the card and never shown",
  "ub-19/meters-half": "Every meter at half, opened by a tap on the spend-today button (phone REQ-5): one row per credential, as in the computer’s spend popover, each row opening the Costs tab",
  "ub-19/feed-half": "Half: the feed with its history by day, opened by a tap on the marquee (phone REQ-9). The world is framed again in the area left above the sheet; the zoom buttons and the agents’ row stay above the sheet. A tap on the handle goes to full; a drag down or the arrow down goes back to collapsed; each line opens its detail",
  "ub-19/agent-half": "The agent drawer at half, opened by choosing Ada in the world, the list or the feed (phone REQ-10): UB-08’s drawer with its head, its four tabs and Now; the rest of Now is below the sheet’s edge, as UB-08 draws it, and the body scrolls inside. No right drawer on the phone",
  "ub-19/city": "The city on the phone (#/): the same city as on a computer, one building per project, in the area the bars and the sheet leave; the inbox counts every accepted project; the agent row stands left of the zoom buttons, showing the agents of the project last opened (Northwind site), as the frames of the project switch draw it (world-layout REQ-94).",
  "ub-19/projects": "View of SCREEN-26 (s26-p-projects): the list of projects open from the name, a floating list over the content, never pushing it: the chosen project ticked, then Add and Leave at its foot (world-layout REQ-75). Picking a project opens the same place in it",
  "ub-19/next": "View of SCREEN-26 (s26-p-next): after the swap button, Harbor app’s building in one tap, the same place with the other project’s data; the art is the one sample building the export holds",
  "ub-19/tracked": "A request tracked and a decision arriving: the follow bar on one line under the spend-today button; the counter counts the new decision (5) and a toast stands above the zoom buttons at the screen’s width less the gutters; nothing opens by itself (phone REQ-4, REQ-42, EDGE-40)",
  "ub-19/lan-card": "LAN page: a delivery card at full on a phone paired over the local network. Approving a delivery crosses the loopback only, so the sentence stands in place of Approve and Reject stays (phone REQ-18); every other loopback-only control is replaced the same way",
  "ub-19/inbox-empty": "The inbox empty at full: “Nothing waits for you.”; the inbox icon is plain",
  "ub-19/gate-ended": "The entry gate after a revoke or the 12 hours: “This phone’s session ended. Ask a new code on the computer.” above the same sheet (the owl beside “Pair this phone”), the refusal under its field and the typed label kept (phone REQ-34)",
  "ub-19/unreachable": "Error, the service cannot be reached (the phone left the wifi or the service stopped): the terminal toast in the toasts place, above the zoom row, with the title and “Cannot reach the service at <address>.” and Dismiss (no Try again); the last data stays drawn and dimmed, and the poll tries again each second (phone EDGE-22)",
  "ub-19/keyboard": "The soft keyboard open: the composer of Ada’s Chat holds the focus, so the sheet goes to full and the world pauses until the keyboard closes (phone EDGE-31). The phone’s own keyboard, under the sheet, is the system’s and is not drawn",
  "ub-19/inbox-loading": "The inbox loading at full: the scale’s spinner and one line before the first read answers; under reduced motion the spinner holds still",
  "ub-19/not-accepted": "Not accepted: the terminal toast in the toasts place, above the zoom row, with the title, the sentence, Copy command and Dismiss, the world it last read dimmed; the page never offers to accept, and controls the project withholds are not drawn (phone REQ-19)",
  "ub-19/replay": "A replay on: the sheet’s collapsed line is the mini player, with the handle on top (UB-12b’s markup): play or pause, “previous change” and “next change” joined in a group, the replay’s time (“Replay HH:MM”), “Back to live” at the right end, and the progress line; the “Replay 09:30” badge stands over the world. A tap outside its buttons opens the sheet on its Replay tab",
  "ub-19/gate": "The entry gate on the phone (SCREEN-1, LAN page): before any route opens, the pairing sheet of UB-09b in place, with the owl beside “Pair this phone” (phone REQ-56), one column on the ground: the check code, its two statements as a bulleted list, then the code and label fields; no icon bar, no world. Enter sends",
  "ub-19/landscape": "Landscape (800 by 360 px, still 899 px or less): the same phone layout, the sheet opening collapsed (phone EDGE-32); the icon bar spans the width and the spend-today button spans it",
  "ub-19/inbox-hosted": "The inbox at full on the live page: the expanded decision is the decision card itself (UB-15), put by the page in place of the drawer’s own card, so an answer sends the hash bound to the content the card drew; the drawer draws no answer button of its own there, and the other decisions stay rows",
};

/** The states, in the boards' order. */
export const PHONE_STATES = Object.keys(CAPTIONS);

function cell(state, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: CAPTIONS[state] }));
}

/** A labelled stand-in for a part another block builds: it names the block and what goes there. */
function slot(text, extra = "") {
  return h("div", { class: `wb-gal-slot ${extra}`.trim() }, h("span", { text }));
}

const LINE_TEXT = "UB-05 · the feed’s closed line: the Feed, Team and Replay tabs, “3 new” and the newest line as a marquee";
const LINE = (text = LINE_TEXT, name = "Feed") => ({ el: slot(text, "is-line"), name });
const FEED = () => ({ el: slot("UB-05 · the feed with its history by day", "is-fill"), name: "Feed" });

/** The inbox drawer with `model`; `hosted`, when given, puts the caller's element in place of the expanded decision's card (the live page's decision card). */
function inboxDrawer(model, hosted = undefined) {
  const inbox = createInbox({ onClose: none, onOpenItem: none, onAnswer: none, onRetry: none, agentHref: () => "#", agentLook: (agent) => LOOKS[agent], ...(hosted ? { hosted } : {}) });
  inbox.set({ chosen: INBOX.chosen, now: new Date(INBOX.now), items: [], ...model });
  return inbox.el;
}

function barModel(over = {}) {
  return { projects: PHONE.projects, selected: PHONE.selected, inbox: { state: "ready", count: 4 }, ...over };
}

/** One part alone at the phone's width, in a 390 px box of its height. */
function alone(cls, ...content) {
  return h("div", { class: `wb-gal-palone ${cls}`.trim() }, ...content);
}

function bar(over = {}, focus = null) {
  const b = createPhoneBar({ onHelp: none, onSettings: none, onNext: none, onChoose: none, onAdd: none, onLeave: none, onList: none, onFeed: none, onInbox: none });
  b.set(barModel(over));
  if (focus) b.buttons[focus].classList.add("is-focus");
  return alone("", b.el);
}

function spend(set) {
  const s = createPhoneSpend({ onOpen: none });
  s.set(set);
  s.el.classList.add("wb-gal-top8");
  return alone("", s.el);
}

function line({ focus = false, text = null } = {}) {
  const sheet = createPhoneSheet();
  sheet.setLine(LINE(text || LINE_TEXT));
  if (focus) sheet.grip.classList.add("is-focus", "is-inset");
  return alone("is-auto", sheet.el);
}

/**
 * A whole phone frame (390 by 760, or 800 by 360 in landscape): the shell with the gallery's data, a world stand-in, the agents' row slot and the feed's line.
 * `open` puts a content in the sheet; `top`, `toast`, `drawer` and `notice` fill their places; `world` replaces the ground's label.
 */
function frame({ model = {}, open = null, position = null, follow = false, toast = false, drawer = false, notice = null, world = "World · the Northwind site building at 2x, Bruno waiting (stand-in)", lineText = null, land = false, projectsOpen = false, drag = null, rail = true } = {}) {
  const shell = createPhoneShell({
    onHelp: none, onSettings: none, onFit: none, onNext: none, onChoose: none, onAdd: none, onLeave: none, onList: none, onFeed: none, onInbox: none,
    onSpend: none, onZoomOut: none, onZoomIn: none, outsideClose: false,
  });
  shell.set({ ...barModel(), credentials: PHONE.sets.default, listOpen: drawer, ...model });
  shell.put("world", h("div", { class: "wb-gal-pground" }, h("span", { class: "wb-gal-pground-label", text: world })));
  if (rail) shell.put("rail", slot("UB-21 · the agents’ row", "is-rail"));
  if (follow) shell.put("follow", slot("UB-07 · the follow bar: #12, Add the pricing page, 2 of 5 steps done, now in Engineering", "is-follow"));
  if (toast) shell.put("toasts", slot("UB-06 · Bruno needs you in Northwind site: effect, Close, Answer", "is-toast"));
  if (drawer) shell.put("drawer", slot("UB-04 · the list, on its Rooms tab", "is-fill"));
  if (notice) {
    // the terminal toast stands in the toasts place, and the column is dimmed (the page does both for the service's state)
    const stack = createToasts({ onAnswer: none, onClose: none, agentHref: () => "#", onCloseNotice: none });
    stack.set({ items: [], notice });
    shell.put("toasts", h("div", { class: "wb-gal-ptoasts" }, stack.el));
    shell.setDim(true);
  }
  shell.sheet.setLine(lineText ? LINE(lineText, "Replay") : LINE(), FEED());
  if (open) shell.sheet.open(open);
  if (position) shell.sheet.setPosition(position);
  if (projectsOpen) shell.bar.openList();
  if (drag) shell.sheet.dragTo(drag);
  return h("div", { class: land ? "wb-gal-pframe is-land" : "wb-gal-pframe" }, shell.el);
}

function gate(lines) {
  const g = createPhoneGate();
  g.set(slot(lines, "is-fill"));
  return h("div", { class: "wb-gal-pframe" }, g.el);
}

function meters() {
  const m = createPhoneMeters({ onClose: none, meterHref: () => "#/control/costs" });
  m.set(PHONE.sets.default);
  return { el: m.el, name: m.name, kind: "panel" };
}

function draw(col) {
  const grid = h("div", { class: "wb-gal-pgrid" });
  grid.append(
    cell("ub-19/bar", bar()),
    cell("ub-19/bar-nothing-waits", bar({ inbox: { state: "ready", count: 0 } })),
    cell("ub-19/bar-inbox-loading", bar({ inbox: { state: "loading", count: 0 } })),
    cell("ub-19/bar-focus-list", bar({}, "list")),
    cell("ub-19/bar-one-project", bar({ projects: PHONE.projects.slice(0, 1) })),
    cell("ub-19/spend-warn", spend(PHONE.sets.warn)),
    cell("ub-19/spend-ok", spend(PHONE.sets.ok)),
    cell("ub-19/spend-limit", spend(PHONE.sets.limit)),
    cell("ub-19/follow", alone("is-auto is-pad", slot("UB-07 · the follow bar at 374 px: #12, Add the pricing page, 2 of 5 steps done, now in Engineering", "is-follow"))),
    cell("ub-19/toast", alone("is-auto is-w358", slot("UB-06 · the decision toast at 358 px: Bruno needs you in Northwind site: effect, Close, Answer", "is-toast"))),
    cell("ub-19/line", line()),
    cell("ub-19/line-still", line({ text: "UB-05 · the marquee still, cut with an ellipsis: 10:44 Clara, Design · running npm run build -- --filter pricing-cards --report site/reports/pricing-cards.json" })),
    cell("ub-19/line-focus", line({ focus: true })),
    cell("ub-19/zoom", alone("", zoomAlone())),
    cell("ub-19/narrow", h("div", { class: "wb-gal-needs", role: "note", text: "NEEDS-USER: what the icon bar keeps below 304 px (phone OPEN-26)" })),
    cell("ub-19/collapsed", frame()),
    cell("ub-19/inbox-full", frame({ open: { el: inboxDrawer({ state: "ready", items: INBOX.items }), name: "Waiting for you", kind: "list" } })),
    cell("ub-19/list", frame({ drawer: true })),
    cell("ub-19/dragging", frame({ drag: 230 })),
    cell("ub-19/card-full", frame({ open: { el: slot("UB-15 · the phone card of Bruno’s effect at full, “Approve this content” and Reject", "is-fill"), name: "Decision of Bruno", kind: "card" } })),
    cell("ub-19/meters-half", frame({ open: meters() })),
    cell("ub-19/feed-half", frame({ position: "half" })),
    cell("ub-19/agent-half", frame({ open: { el: slot("UB-08 · Ada’s drawer: its head, its four tabs and Now", "is-fill"), name: "Ada, agent drawer", kind: "panel" } })),
    cell("ub-19/city", frame({ world: "World · the city, one building per project (stand-in)" })),
    cell("ub-19/projects", frame({ projectsOpen: true })),
    cell("ub-19/next", frame({ model: { selected: "harbor-app" }, world: "World · the Harbor app building (stand-in)" })),
    cell("ub-19/tracked", frame({ model: { inbox: { state: "ready", count: 5 } }, follow: true, toast: true })),
    cell("ub-19/lan-card", frame({ open: { el: slot("UB-15 · a delivery card at full over the LAN: the sentence in place of Approve, and Reject", "is-fill"), name: "Decision of Bruno", kind: "card" } })),
    cell("ub-19/inbox-empty", frame({ model: { inbox: { state: "ready", count: 0 } }, open: { el: inboxDrawer({ state: "ready", items: [] }), name: "Waiting for you", kind: "list" } })),
    cell("ub-19/gate-ended", gate("UB-09b · the pairing sheet: “This phone’s session ended. Ask a new code on the computer.”, the owl beside “Pair this phone”, the check code, the code with its refusal and the label kept")),
    cell("ub-19/unreachable", frame({ notice: { key: "unreachable", kind: "unreachable", address: PHONE.address, retry: false } })),
    cell("ub-19/keyboard", frame({ open: { el: slot("UB-08 · Ada’s Chat, its composer holding the focus", "is-fill"), name: "Ada, agent drawer, Chat", kind: "conversation" } })),
    cell("ub-19/inbox-loading", frame({ model: { inbox: { state: "loading", count: 0 } }, open: { el: inboxDrawer({ state: "loading" }), name: "Waiting for you", kind: "list" } })),
    cell("ub-19/not-accepted", frame({ notice: { key: `not-accepted\nnorthwind-site\n${PHONE.command}`, kind: "not-accepted", command: PHONE.command } })),
    cell("ub-19/replay", frame({ lineText: "UB-12b · the mini player: play or pause, previous change and next change, Replay 09:30, Back to live, the progress line", world: "World · the replay at 09:30, its badge over the world (stand-in)" })),
    cell("ub-19/gate", gate("UB-09b · the pairing sheet: the owl beside “Pair this phone”, the check code, its two statements, the code and label fields")),
    cell("ub-19/landscape", frame({ land: true })),
    cell("ub-19/inbox-hosted", frame({ open: { el: inboxDrawer({ state: "ready", items: INBOX.items },
      () => slot("UB-15 · the decision card of the expanded decision, its exact content, the note and its answer words, put in place by the page", "is-fill")),
    name: "Waiting for you", kind: "list" } })),
  );
  col.append(grid);
}

function zoomAlone() {
  const shell = createPhoneShell({
    onHelp: none, onSettings: none, onFit: none, onNext: none, onChoose: none, onAdd: none, onLeave: none, onList: none, onFeed: none, onInbox: none,
    onSpend: none, onZoomOut: none, onZoomIn: none, onCopy: none,
  });
  return shell.zoom;
}

/** The block's entry of the gallery. */
export const PHONE_SHELL_BLOCK = { id: "ub-19", title: "UB-19 · Phone shell", draw };
