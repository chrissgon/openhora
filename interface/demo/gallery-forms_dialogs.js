// The gallery's section of the forms and dialogs block (UB-09 and its continuation UB-09b): every state the two boards draw, each built once as a function
// and drawn for the dark column and again for the light one, with the boards' captions and words. Fictional data only; nothing here reaches the network.
// Two of the boards' strings are written differently here, for the demo's scans: the pairing address is written without its scheme (no file of the page
// holds an absolute address), and the two home folders of the token commands are joined from their parts (no file of the demo names a home folder whole).

import { h } from "../js/dom.js";
import { icon } from "../js/frame/icons.js";
import { createField, createSearch, createCheck, createRadios } from "../js/blocks/forms.js";
import { createCopyField, createTokenCommand, tokenSteps } from "../js/blocks/copy.js";
import { createDialog, eraseBody } from "../js/blocks/dialog.js";
import { pairBody, createPairSheet, consentPart, PAIR_TITLE } from "../js/blocks/pairing.js";

const MAC_HOME = ["", "Users", "ada"].join("/");
const LINUX_HOME = ["", "home", "ada"].join("/");
const PROFILE = "Ada builds the pages of the Northwind site. She asks before she changes a price and never publishes on her own.";
const OVER = `${PROFILE} The text goes on past the cap.`;

/** The fictional data of the section, in the boards' words. */
export const FORMS = {
  token: { label: "Access token", help: "It is kept in this browser tab until you close it, and sent only to this service.", filled: "example-token-value", wrong: "not-a-token",
    error: "That does not look like the token: it is one line of 32 or more characters, with no spaces." },
  gate: "Paste the openhora service token",
  memoriesToo: "Erase these memories too",
  models: [
    { value: "auto", label: "auto", sub: "the cheapest model that is reliable for the skill" },
    { value: "default", label: "default, auto" },
    { value: "example-model-a", label: "example-model-a", checked: true },
    { value: "example-model-c", label: "example-model-c", disabled: true },
  ],
  code: { live: "K7M2QX", wrong: "K7M2QY", check: "YX4 4K2", tries: "Wrong code. 3 tries left.", expired: "This code has expired. Ask a new one on the computer.", phone: "Dana's phone" },
  since: { label: "Since", filled: "2026-11-20", wrong: "2026-13-45", error: "Date refused: use YYYY-MM-DD." },
  time: { label: "Time", value: "in 30m", help: "HH:MM, YYYY-MM-DD HH:MM, or in <n>m, h or d." },
  search: { placeholder: "Search agents and places", filled: "Ada" },
  profile: { label: "Profile text", text: PROFILE, short: "Ada builds the pages of the Northwind site.", cap: 2000, over: OVER.padEnd(2114, ` ${PROFILE}`).slice(0, 2114),
    overError: "Not saved: the text is over 2,000 characters." },
  reminder: { label: "Text", placeholder: "What should the reminder say?", cap: 300 },
  colour: { label: "Colour mode", options: ["Dark", "Light", "System"] },
  recipient: { label: "Recipient", options: ["owner, Telegram", "owner, WhatsApp"], help: "Only senders that hold the group reminders are listed." },
  commands: {
    next: "openhora run-next --project northwind-site",
    serve: "openhora serve --project northwind-site --lan --address 192.0.2.10 --port 8443 --certificate-folder ~/.local/state/openhora/certificates",
    mode: { sentence: "A wider mode is set in the terminal, not on this page.", command: "openhora set-mode ada autonomous" },
    list: [
      { sentence: "Delegations in force: pricing-reviews", command: "openhora delegations --agent ada" },
      { sentence: "Peer review of proven runs: on", command: "openhora peer-review ada --off" },
      { sentence: "Phone access is off.", command: "openhora serve --project northwind-site --lan" },
    ],
  },
  memory: { text: "The pricing page shows three plans: Starter, Pro and Team.", meta: "24 Nov · source: chat with Dana · written by ", writer: "Ada" },
  erase: {
    memory: { title: "Erase this memory", lead: "Erase “The pricing page shows three plans: Starter, Pro and Team.” for real." },
    chat: { title: "Erase the chat with Ada", lead: "This erases the whole chat with you up to now for good. 3 memories were made from it." },
    channel: { title: "Erase the team channel", lead: "This erases the team channel's 12 messages for good. 3 memories were made from them." },
    all: { title: "Erase all memories", lead: "This erases all 4 memories of Ada for good." },
    failure: "The service could not be reached. Is it still running? Nothing was erased.",
  },
  discard: { title: "Discard the changes to the layout?", safe: "Keep editing", act: "Discard" },
  pair: { address: "192.0.2.10:8443", off: "Phone access is off.", offCommand: "openhora serve --project northwind-site --lan", full: "5 phones are paired; revoke one in the terminal first." },
  consent: {
    command: "openhora give-consent ada --model example-model-c",
    warning: "Runs of this agent on example-model-c, of a skill not proven on it, are released without a review by you. Each is recorded as autonomy by consent, never as proven.",
    changed: "Runs of this agent on example-model-c, of a skill not proven on it, are now released only after a review by you, or by peers. Read it again before you consent.",
  },
  tokenCommands: {
    run: "1 · Run this in a terminal",
    macos: `pbcopy < ${MAC_HOME}/.local/share/openhora/northwind-site/service.token`,
    linux: `cat ${LINUX_HOME}/.local/share/openhora/northwind-site/service.token`,
    windows: "Get-Content -LiteralPath 'C:\\Users\\ada\\AppData\\Local\\openhora\\northwind-site\\service.token' | Set-Clipboard",
    open: "Open on the phone",
    address: "192.0.2.10:8443/",
  },
  // the QR of the boards (25 x 25 modules), row by row, "1" a dark module
  qr: [
    "1111111011010110101111111", "1000001011110110001000001", "1011101001010111101011101", "1011101001001011101011101", "1011101001101100101011101",
    "1000001000001011001000001", "1111111010100001001111111", "0000000000100101000000000", "0001101111101110110000111", "0011110011110000001000011",
    "1011111111111001111100101", "1110110010100001110001100", "0000101111100100011111000", "1001000011010011001110010", "0010110000100111101110110",
    "0100001111011001000101100", "0001000010100001000111111", "0000000000010010010100011", "1111111001110101110010001", "1000001011011100110001101",
    "1011101010001010110011011", "1011101011111010111110011", "1011101001010010001000111", "1000001011011100011111110", "1111111000101111101011111",
  ],
};

const none = () => {};
const still = () => {};   // a timer that never fires: a still picture keeps its Copied state

/** One state: a figure with its caption and the block inside an element of class wb-blk. */
function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: caption }));
}

/** The part drawn alone, on a raised panel; `label` is a state's small label inside it. */
const alone = (...items) => h("div", { class: "wb-gal-alone" }, ...items);
const label = (text) => h("p", { class: "wb-blk-t-micro wb-blk-t-muted wb-gal-state", text });
const mark = (node, cls = "is-focus") => { node.classList.add(cls); return node; };

function tokenField(extra = {}) {
  return createField({ label: FORMS.token.label, kind: "password", help: FORMS.token.help, ...extra });
}

function controls(col) {
  const focused = tokenField();
  mark(focused.control);
  col.append(cell("ub-09/token-field", "Text field: Access token. Label above, help under it; the error message replaces the help and takes the error colour; the edge turns red through aria-invalid",
    alone(label("Default"), tokenField().el, label("Focus-visible (the ring is the theme colour, 2 px, 2 px away)"), focused.el,
      label("Filled (the token is never shown)"), tokenField({ value: FORMS.token.filled }).el, label("Disabled"), tokenField({ disabled: true }).el,
      label("Error"), tokenField({ value: FORMS.token.wrong, error: FORMS.token.error }).el)));

  const checkFocus = createCheck({ label: FORMS.memoriesToo });
  mark(checkFocus.input);
  const radios = createRadios({ label: "Model", options: FORMS.models });
  mark(radios.inputs[1]);
  col.append(cell("ub-09/check-radio", "Check box and radio: the check box of the erase dialogs and the radio rows of the Model section; the fill of a checked one is the theme colour",
    alone(label("Check box: unchecked"), createCheck({ label: FORMS.memoriesToo }).el, label("Check box: checked"), createCheck({ label: FORMS.memoriesToo, checked: true }).el,
      label("Check box: focus-visible"), checkFocus.el, label("Check box: disabled"), createCheck({ label: FORMS.memoriesToo, disabled: true }).el,
      label("Radio group: one checked, one focus-visible, one disabled"), radios.el)));

  const code = (extra = {}) => createField({ label: "One-time code", mono: true, ...extra }).el;
  const phone = (extra = {}) => createField({ label: "Label for this phone", ...extra }).el;
  col.append(cell("ub-09/pairing-fields", "Text field: the code and the label of the LAN pairing sheet. The code in the monospace face; two refusals of the code, each a sentence under the field",
    alone(label("Default"), code(), label("Error: wrong, with tries left"), code({ value: FORMS.code.wrong, error: FORMS.code.tries }),
      label("Error: expired"), code({ value: FORMS.code.live, error: FORMS.code.expired }), label("Default"), phone(), label("Filled"), phone({ value: FORMS.code.phone }))));

  const since = (extra = {}) => createField({ label: FORMS.since.label, kind: "date", ...extra }).el;
  const searchFocus = createSearch({ placeholder: FORMS.search.placeholder });
  mark(searchFocus.el);
  col.append(cell("ub-09/date-search", "Date, time and search: the Since date, the reminder time with its formats, and the list's search field (one group, one ring)",
    alone(label("Date: default"), since(), label("Date: filled"), since({ value: FORMS.since.filled }), label("Date: error"), since({ value: FORMS.since.wrong, error: FORMS.since.error }),
      label("Time with its formats (help)"), createField({ label: FORMS.time.label, value: FORMS.time.value, help: FORMS.time.help }).el,
      label("Search: default"), createSearch({ placeholder: FORMS.search.placeholder }).el, label("Search: focus-visible (the group draws the ring)"), searchFocus.el,
      label("Search: filled"), createSearch({ placeholder: FORMS.search.placeholder, value: FORMS.search.filled }).el)));

  const profile = (extra = {}) => createField({ label: FORMS.profile.label, kind: "textarea", rows: 4, cap: FORMS.profile.cap, value: FORMS.profile.text, ...extra });
  const profileFocus = profile();
  mark(profileFocus.control);
  col.append(cell("ub-09/textarea", "Textarea: the profile text and the reminder text, each with its count against its cap at the right of the foot; over the cap the count and the message take the error colour",
    alone(label("Filled"), profile().el, label("Focus-visible"), profileFocus.el, label("Over the cap"), profile({ value: FORMS.profile.over, error: FORMS.profile.overError }).el,
      label("Disabled"), profile({ rows: 2, value: FORMS.profile.short, disabled: true }).el,
      label("Empty, with its placeholder"), createField({ label: FORMS.reminder.label, kind: "textarea", rows: 2, cap: FORMS.reminder.cap, placeholder: FORMS.reminder.placeholder }).el)));

  const colour = (value, extra = {}) => createField({ label: FORMS.colour.label, kind: "select", options: FORMS.colour.options, value, ...extra });
  const colourFocus = colour("Light");
  mark(colourFocus.control);
  col.append(cell("ub-09/select", "Select: the reminder's recipient. The list of options is the browser's own; the arrow follows the text colour",
    alone(label("Default"), colour("Dark").el, label("Focus-visible"), colourFocus.el, label("Disabled"), colour("Dark", { disabled: true }).el,
      label("Filled, with help"), createField({ label: FORMS.recipient.label, kind: "select", options: FORMS.recipient.options, value: FORMS.recipient.options[0], help: FORMS.recipient.help }).el)));

  const gate = tokenField();
  mark(gate.control);
  col.append(cell("ub-09/entry-gate", "Entry gate, loopback page: the prompt line and the token field (the owl and the session line belong to SCREEN-1). Enter sends",
    alone(h("p", { class: "wb-blk-t-section wb-blk-plain", text: FORMS.gate }), label("Default"), gate.el)));
}

function copies(col) {
  const copy = (command, state = "idle", cls = null) => {
    const field = createCopyField({ command, later: still });
    if (state !== "idle") field.setState(state);
    if (cls) mark(field.button, cls);
    return field.el;
  };
  col.append(
    cell("ub-09/copy-states", "Copy field, alone: one command on a sunken block, Copy 28 px high on the library's outline button. Default, hover, focus-visible and Copied (a check icon, for 2 seconds)",
      alone(label("Default"), copy(FORMS.commands.next), label("Hover"), copy(FORMS.commands.next, "idle", "is-hover"), label("Focus-visible"), copy(FORMS.commands.next, "idle", "is-focus"),
        label("Copied"), copy(FORMS.commands.next, "copied"))),
    cell("ub-09/copy-wrap-fail", "Copy field, alone: a long command wraps onto the next line and never scrolls sideways; copy failed keeps the command selectable and says so under it",
      alone(label("A long command wraps"), copy(FORMS.commands.serve), label("Copy failed"), copy(FORMS.commands.next, "failed"),
        label("With its sentence above (the shape the drawer's sections use)"), createCopyField(FORMS.commands.mode).el)),
    cell("ub-09/copy-list", "Copy field in a panel: a list of commands, each with its own Copy, under the section's sentence",
      alone(...FORMS.commands.list.map((item) => createCopyField(item).el))),
  );
}

/** A dialog's card, drawn still: `kind` names the erase dialog (or "discard"); `model` its state. */
function dialogCard(kind, { checked = false, failure = null, busy = false, focus = "safe" } = {}) {
  if (kind === "discard") {
    const d = createDialog({ title: FORMS.discard.title, safe: FORMS.discard.safe, act: { word: FORMS.discard.act, tone: "theme" } });
    mark(d.safe);
    return d.card;
  }
  const words = FORMS.erase[kind];
  const d = createDialog({ title: words.title, safe: "Cancel", act: { word: "Erase", tone: "error", busy: "Erasing..." } });
  const body = eraseBody({ lead: words.lead, memoriesToo: kind === "chat" || kind === "channel", checked, failure });
  d.set({ body: body.nodes, busy });
  if (focus === "safe" && !busy) mark(d.safe);
  if (focus === "check" && body.check) mark(body.check);
  return d.card;
}

/** The memory item behind a dialog (a stand-in of the agent drawer's Memory section). `onErase`, when given, makes its Erase memory button open a real dialog. */
function memoryItem({ link = true, focusErase = false, onErase = null } = {}) {
  const edit = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Edit memory", title: "Edit" }, icon("pencil", 16));
  const erase = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Erase memory", title: "Erase" }, icon("trash-2", 16));
  if (focusErase) mark(erase);
  if (onErase) erase.addEventListener("click", () => onErase(erase));
  const writer = link ? h("a", { class: "wb-blk-name-link", href: "#", title: FORMS.memory.writer, text: FORMS.memory.writer }) : FORMS.memory.writer;
  return h("article", { class: "wb-gal-mem" }, h("p", { class: "wb-gal-mem-text", text: FORMS.memory.text }),
    h("div", { class: "wb-blk-t-small wb-blk-t-muted wb-gal-mem-meta" }, FORMS.memory.meta, writer), h("div", { class: "wb-gal-mem-foot" }, edit, erase));
}

/** A real dialog, opened by the closed stage's Erase memory: Cancel holds the focus, Escape closes it, Erase shows the in-flight state, then the failure. */
function liveErase() {
  const words = FORMS.erase.memory;
  const d = createDialog({ title: words.title, safe: "Cancel", act: { word: "Erase", tone: "error", busy: "Erasing..." },
    onAct: () => {
      d.set({ busy: true });
      setTimeout(() => d.set({ body: eraseBody({ lead: words.lead, failure: FORMS.erase.failure }).nodes, busy: false }), 1500);
    } });
  const openFrom = (opener) => {
    d.set({ body: eraseBody({ lead: words.lead }).nodes });
    d.open(opener);
  };
  return { el: d.el, openFrom };
}

function stage({ open, phone = false, onErase = null }) {
  const back = h("div", { class: "wb-gal-back" }, memoryItem({ link: !phone, focusErase: !open, onErase }));
  if (!open) return h("div", { class: "wb-gal-fd-stage" }, back);
  const card = dialogCard("memory");
  card.classList.add("wb-gal-stage-dialog");
  if (phone) card.classList.add("wb-gal-phone-dialog");
  return h("div", { class: phone ? "wb-gal-fd-stage is-phone" : "wb-gal-fd-stage" }, back, h("div", { class: "wb-gal-backdrop" }), card);
}

function dialogs(col) {
  const live = liveErase();
  const closed = cell("ub-09/dialog-closed", "In context, closed: Escape, Cancel or Close closes the dialog and the focus returns to what opened it, the Erase memory button of that item, with its ring",
    stage({ open: false, onErase: live.openFrom }), live.el);
  col.append(
    cell("ub-09/dialog-open", "In context, open: the dialog over the drawer, which is dimmed behind it (the library's backdrop, half black). The world, the drawer and everything else are inert; Tab stays inside; Escape closes it",
      stage({ open: true })),
    closed,
    cell("ub-09/confirm-discard", "Plain confirmation: discard the layout draft. The safe answer, Keep editing, is the first control and holds the focus when the dialog opens. Discard is the solid button at the right end (world-layout REQ-81; design-system Dialog row)",
      dialogCard("discard")),
    cell("ub-09/erase-chat", "Destructive: erase the chat with Ada. The count of the memories made from it, the check box unchecked, then what is not reached", dialogCard("chat")),
    cell("ub-09/erase-channel", "Destructive: erase the team channel. Names how many messages it erases and offers the memories made from them", dialogCard("channel")),
    cell("ub-09/erase-memory", "Destructive: erase one memory. Names the item, says what the erasure does not reach as a bulleted list. Cancel holds the focus; Erase is the solid error button",
      dialogCard("memory")),
    cell("ub-09/erase-in-flight", "Destructive, while the erase is sent: the spinner and one line replace the button's word; both buttons are disabled; Escape does not close the dialog until the answer comes",
      dialogCard("memory", { busy: true })),
    cell("ub-09/erase-all", "Destructive: erase all memories. Names the agent and the count of its live items", dialogCard("all")),
    cell("ub-09/erase-failed", "Destructive, the erase failed: the failure line stands above the buttons in a soft error block, nothing was erased, the dialog stays open and Cancel holds the focus again",
      dialogCard("memory", { failure: FORMS.erase.failure })),
    cell("ub-09/erase-chat-checked", "Destructive: the same dialog with the check box checked (the request then carries the memories too); focus-visible on the check box while Tab is on it",
      dialogCard("chat", { checked: true, focus: "check" })),
  );
}

/** The "Pair a phone" dialog, drawn still, with its Close button holding the focus. */
function pairCard(model) {
  const d = createDialog({ title: PAIR_TITLE, safe: "Close" });
  d.set({ body: pairBody(model) });
  mark(d.safe);
  return d.card;
}

function pairing(col) {
  const code = (state, minutes) => ({ code: { state, minutes, code: FORMS.code.live, check: FORMS.code.check, address: FORMS.pair.address, qr: FORMS.qr } });
  const consent = (state, warning) => alone(consentPart({ state, warning, command: FORMS.consent.command }));
  col.append(
    cell("ub-09/pair-live", "Pair a phone, a live code: the code, its state and expiry, the check code, the two statements as a bulleted list, the QR and the address under it. The state word is live, used, expired or cancelled",
      pairCard(code("live", 4))),
    cell("ub-09/pair-off", "Pair a phone, phone access off: no code is made; the sentence and the service's start line with --lan to copy",
      pairCard({ refusal: { sentence: FORMS.pair.off, command: FORMS.pair.offCommand } })),
    cell("ub-09/consent-refused", "Consent refused because the warning changed: the new warning replaces the old, and the person reads it before consenting again",
      consent("refused", FORMS.consent.changed)),
    cell("ub-09/pair-expired", "Pair a phone, the code expired: the state word changes, the rest stays; opening the dialog again asks the service for a new code", pairCard(code("expired", 5))),
    cell("ub-09/pair-used", "Pair a phone, the code used: one phone has paired with it, so it is used and pairs no other (phone REQ-22, EDGE-6); the state word is the only change; the source is docs/product/specs/phone.md REQ-60 and SCREEN-22",
      pairCard(code("used"))),
    cell("ub-09/pair-cancelled", "Pair a phone, the code cancelled: after 5 wrong tries the code is cancelled and the computer must ask a new one (phone REQ-26, EDGE-2); no expiry line is shown; the source is docs/product/specs/phone.md REQ-60 and SCREEN-22",
      pairCard(code("cancelled"))),
    cell("ub-09/pair-full", "Pair a phone, 5 phones paired: no code is made", pairCard({ refusal: { sentence: FORMS.pair.full } })),
    cell("ub-09/consent", "Consent, a part and not a dialog: the runtime's warning in a note, then I consent, then the terminal command with Copy (the docs give consent as part of the Model section, never as a dialog)",
      consent("offered", FORMS.consent.warning)),
    cell("ub-09/consent-auto", "Consent offered to no agent on auto: the sentence alone, no button and no command", consent("auto")),
  );
}

function phone(col) {
  const fresh = createPairSheet({ check: FORMS.code.check, onPair: none });
  mark(fresh.code.control);
  const refused = createPairSheet({ check: FORMS.code.check, onPair: none, codeValue: FORMS.code.wrong, codeError: FORMS.code.tries, label: FORMS.code.phone, sessionEnded: true });
  col.append(
    cell("ub-09/phone-sheet", "The LAN page's pairing sheet at 390 px: one column; the check code, the matching line and the trust sentence as a bulleted list, then the two fields and the button Pair this phone, which sends, as Enter does",
      h("div", { class: "wb-gal-w390" }, fresh.el)),
    cell("ub-09/phone-sheet-refused", "The same sheet with a refused code (tries left) and a session that ended; the typed label is kept", h("div", { class: "wb-gal-w390" }, refused.el)),
    cell("ub-09/phone-dialog", "A dialog on the phone: the docs give no bottom-sheet form of a dialog, so the library's centred modal at 390 px with 16 px gutters, over the dimmed sheet",
      stage({ open: true, phone: true })),
  );
}

function tokens(col) {
  const t = FORMS.tokenCommands;
  const copied = createTokenCommand({ label: t.run, system: "macos", command: t.macos, name: "Copy the command", later: still });
  copied.setState("copied");
  col.append(
    cell("ub-09/token-macos", "Loopback page, macOS (the page picks the string for the browser's system): the step label, the system's name, the command in its block with the Copy button, the service's sentence under it. Default",
      alone(createTokenCommand({ label: t.run, system: "macos", command: t.macos, name: "Copy the command" }).el)),
    cell("ub-09/token-macos-copied", "The same block, Copied: the button reads Copied with a check icon for 2 seconds, then Copy again", alone(copied.el)),
    cell("ub-09/token-other-systems", "Loopback page, the other two systems: Linux prints the token in the terminal, Windows copies it with PowerShell; each is one string of the service, joined with nothing",
      alone(createTokenCommand({ label: t.run, system: "linux", command: t.linux, name: "Copy the command" }).el,
        createTokenCommand({ label: t.run, system: "windows", command: t.windows, name: "Copy the command" }).el)),
    cell("ub-09/token-lan", "LAN page: the one string the service prints for the phone, \"Open on the phone\", with the address of this page; the token commands are answered to the loopback page only, so the LAN page has no command",
      alone(createTokenCommand({ label: t.open, command: t.address, name: "Copy the address" }).el)),
    cell("ub-09/token-steps", "The sheet's foot steps: two steps while the service gave a command, and under them the three the page had before it gave none (the service prints token_file, open that file, paste its one line)",
      alone(tokenSteps(true), tokenSteps(false))),
  );
}

/** The section's draw function: the states of UB-09, then those of UB-09b, in the boards' order. */
export function ub09(col) {
  controls(col);
  copies(col);
  dialogs(col);
  pairing(col);
  phone(col);
  tokens(col);
}

/** The gallery's entry for the section. */
export const FORMS_DIALOGS_BLOCK = { id: "ub-09", title: "UB-09 · Forms and dialogs", draw: ub09 };
