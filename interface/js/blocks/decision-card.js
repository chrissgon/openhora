// @ts-check
// The decision card (UB-15, SCREEN-5): one waiting decision shown by its exact content and answered there and only there, in the right drawer (380 px) or
// in the phone's bottom sheet at full. One anatomy for the six kinds and their variants (decisions REQ-19 to REQ-29, REQ-46, REQ-55 to REQ-57): a head with
// no fill ("Back to <opener>" above the row when it was opened over a panel; the kind, the agent's avatar and name link, the project, the age, Close), the
// body (the title on one line with its tooltip and "Plain text", the kind's content, the failure line, the buttons with the first word solid at the right
// end, the policy line), and the resolved line with "Next decision (n left)" and "Reopen".
// The hash the card approves is bound to it in its markup (`data-hash`) when it is drawn and read back at the click; it is never shown. The same decision
// read again with another hash or another exact content is not drawn over what the person is reading: the click checks the hash in the markup and the
// exact content on the page against that later read, and a card that no longer matches sends nothing, draws the decision as it was read again and says
// it is out of date (and asks the screen to read it again). A card drawn before its decision is read (`loading`: the head and the title the list gave)
// shows a loading line in place of its content and no word to press; the read that follows draws the content in its place. It draws and calls its
// handlers: it sends nothing, reads nothing and holds only what the person typed. Every word that came from data is set as text.
// The body of a question, an acceptance, a review and the planning agent's reply of an unrecognised route is drawn by the page's Markdown renderer when
// the host gives it (`handlers.markdown`, `js/markdown.js`: nodes only, raw HTML stays text), or as the text exactly as it came under "Plain text"; an
// effect's exact content and a plan's text are never rendered. A deliver effect drawn on this computer's own page carries, under the delivery document,
// the lines the host read for it there (the pictures' credits, the sounds' licence lines with the sha256 of their rows, the rows the scan of the finished
// video read), each set as text. Characters nobody can see in the content are marked where they stand (`hidden-text.js`) with a sentence that counts them;
// a title and a rendered body take the sentence with no marks (a rendered body's says that "Plain text" shows them). The text is unchanged, the card warns
// and never blocks, and a draw that fails leaves an empty card, so nothing can be answered from it. A field of the card that holds typed text keeps Escape (decisions REQ-19): the card neither goes back nor closes then.

import { fill, h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { loadingLine, spinner } from "./spinner.js";
import { bust } from "./bust.js";
import { keepFocus, safePlace, stampKeys, syncChildren } from "./children.js";
import { scrollIn } from "./scroll-in.js";
import { kindLower } from "./inbox-model.js";
import { findHidden, withMarks } from "./hidden-text.js";
import {
  COPY, PLAIN_KINDS, PLAN_COLUMNS, ROUTE_BUTTONS, VERDICTS, avatarName, buttonsFor, cardName, changeLines, changesOf, dropHint, dropRefusal, foldLine,
  goAheadLabel, hiddenLine, isJob, moreLabel, nextLabel, reopenedLine, resultText, waitsFor, withheldLine,
} from "./decision-card-model.js";

/**
 * @typedef {import("./decision-card-model.js").CardAgent} CardAgent
 * @typedef {{ variant: "publish" | "deliver", text: string, credits?: string[], sounds?: string[], soundsSha256?: string, scan?: string[] }} EffectContent
 *   `credits`, `sounds` (with `soundsSha256`) and `scan`: the lines read on this computer's own page for a delivery (never over the local network)
 * @typedef {{ n: string, title: string, skill: string, agent: CardAgent | null, after: string, milestone: string, web: string }} PlanRow
 * @typedef {{ key: string, task: string, waitsFor: string }} PlanWait
 * @typedef {{ rows: PlanRow[], waits: PlanWait[], limits: string, text: string, missing?: { task: string, file: string }[], cycles?: boolean }} PlanContent
 *   `missing`: the files a task needs that do not exist; `cycles`: some tasks wait for each other
 * @typedef {{ reply: string, choosing: boolean, flows: string[], flow?: string }} RouteContent
 * @typedef {{ returned: string[], kept: string[], ending: string, taskId: number, limit: string, maxBytes: number, drop?: "idle" | "over" | "refused", handed?: string | null }} ReviewContent
 * @typedef {{ how: "agent" | "delegation" | "peers", agent?: CardAgent, delegation?: string }} ResolvedBy
 * @typedef {{ outcome: string, by?: ResolvedBy, reopened?: boolean, left: number }} Resolved
 * @typedef {{ busy?: boolean, failure?: Failure | null, found?: Record<string, any> | null, parts?: Record<string, { busy?: boolean, failure?: Failure | null, diff?: string }> }} ChangesState
 *   the changed lines of a card that holds changed files (SHOW-CHANGES-2): nothing until the person presses "Show the changes"; `parts`: the lines of one file, asked for alone
 * @typedef {{ text: string, command?: string, word?: string }} Failure `word`: the word whose request failed (the card knows the last one it sent)
 * @typedef {{
 *   id: number, kind: string, title: string, hash: string, agent: CardAgent, projectName: string, age: string, actions: string[],
 *   project?: string, back?: string | null, text?: string, effect?: EffectContent, plan?: PlanContent, route?: RouteContent,
 *   review?: ReviewContent, busy?: string | null, failure?: Failure | null, withheld?: string[], lan?: boolean, plain?: boolean,
 *   resolved?: Resolved | null, phone?: boolean, typed?: { answer?: string, note?: string, comment?: string }, loading?: boolean, request?: string,
 *   changes?: ChangesState | null,
 * }} CardModel
 * @typedef {{ hash: string, note?: string, answer?: string, comment?: string, goAhead?: string[], flow?: string }} AnswerPayload
 * @typedef {{
 *   onClose: () => void, onBack: () => void, onAnswer: (id: number, word: string, payload: AnswerPayload) => void, onStale: (id: number) => void,
 *   agentHref: (agent: string) => string, onTyped?: (field: "answer" | "note" | "comment", text: string, hash: string) => void, onPlain?: (on: boolean) => void, onCopy?: (text: string) => void, onOpenPath?: (path: string) => void,
 *   onChooseFlow?: (id: number) => void, onHandFile?: (id: number, file: File) => void, onVerdict?: (id: number, word: string) => void,
 *   onNext?: () => void, onReopen?: (id: number) => void, onChanges?: (id: number, path?: string) => void,
 *   agentLook?: (agent: string) => import("../office/art/character/appearance.js").Appearance | undefined, bare?: boolean,
 *   markdown?: (text: string) => HTMLElement,
 * }} CardHandlers
 * `onTyped`: each change of a typed field, with the hash in the card's markup, so that the page can give the text back after the token is asked again
 * (`typed` of a model, given once). `request`: the line that names the request the decision is for.
 * `bare`: the card stands inside another panel that names its project and closes it (the inbox's expanded decision, board s29): its head draws no
 * project and no Close. `markdown`: the page's renderer of a body (`js/markdown.js` renderMarkdown); without it a body is drawn as text with its
 * line breaks kept.
 */

let counter = 0;

/** @param {HTMLElement} node @returns {boolean} whether its one line is cut (a node of a test document has no layout: never cut) */
function cutByLayout(node) {
  return typeof node.scrollWidth === "number" && typeof node.clientWidth === "number" && node.scrollWidth > node.clientWidth;
}

/** A decision is known by its project and its id: two projects can each hold one of the same id. @param {CardModel} m */
const keyOf = (m) => JSON.stringify([m.project || "", m.id]);

/**
 * @param {CardHandlers} handlers
 */
export function createDecisionCard(handlers) {
  counter += 1;
  const uid = `wb-blk-dcd-${counter}`;
  const el = h("section", { class: "wb-blk pui-card wb-blk-drawer wb-blk-dcd", role: "region" });
  /** @type {CardModel | null} */
  let model = null;
  const body = h("div", { class: "pui-card-content wb-blk-dcd-body" });
  /** @type {string | null} the decision the body holds */
  let drawnId = null;
  /** @type {HTMLElement | null} the alert this drawing drew for the first time */
  let alertNode = null;
  /** What the person typed: it stays through a redraw and a failure (REQ-25). */
  const typed = { answer: "", note: "", comment: "", flow: "" };
  /** @type {Set<string>} the plan's waiting tasks ticked "Go ahead" */
  const goAhead = new Set();
  /** @type {"idle" | "over" | "refused"} */
  let drop = "idle";
  /** @type {Failure | null} the card's own failure (out of date), drawn until the next word is sent or another decision is drawn */
  let ownFailure = null;
  /** @type {CardModel | null} the decision as the screen last read it: what the click checks the drawn card against */
  let latest = null;
  /** @type {string} the last word the card sent: a failure stands above the buttons of the control that sent it */
  let sent = "";
  /** @type {Set<string>} the disclosures the person opened: a redraw keeps them open */
  const opened = new Set();
  /** @type {string} what the last alert said: a failure already announced is drawn again without being announced again */
  let alerted = "";
  /** Whether the drop zone's refusal is new in this drawing (announced), and whether the last drawing showed it. */
  let refusedAlert = false;
  let refusedShown = false;
  /** @type {(node: HTMLElement) => boolean} */
  let cutOf = cutByLayout;
  /** @type {Record<string, { node: HTMLElement, tip: HTMLElement, text: string, cut: boolean }>} */
  let tips = {};

  el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key !== "Escape" || event.defaultPrevented) return;
    const shown = Object.values(tips).filter((t) => !t.tip.hidden);
    if (shown.length) { shown.forEach((t) => { t.tip.hidden = true; }); event.preventDefault(); event.stopPropagation(); return; }
    // REQ-19: a field of the card that holds typed text keeps the press, and the page's own rule leaves it there: the draft is never thrown away
    if (holdsTyped(event.target)) return;
    // the card's own Escape: the page does not close a second layer for the same press
    event.preventDefault();
    // REQ-29: a card opened over another panel goes back to it first; then the drawer closes
    if (model && model.back) handlers.onBack(); else handlers.onClose();
  });

  /**
   * Whether the target of a key is one of the card's typed fields (the note, the answer, the comment) and holds typed text.
   * @param {EventTarget | null} target
   */
  function holdsTyped(target) {
    const node = /** @type {HTMLInputElement | null} */ (target);
    if (!node || !el.contains(node)) return false;
    const tag = String(node.tagName || "").toUpperCase();
    const field = tag === "TEXTAREA" || (tag === "INPUT" && String(node.type || "text").toLowerCase() === "text");
    return field && typeof node.value === "string" && node.value !== "";
  }

  // --- the parts -------------------------------------------------------------------------------------------------------------

  /** @param {CardAgent} agent @param {boolean} [small] */
  function avatar(agent, small = false) {
    const name = avatarName(agent);
    const look = handlers.agentLook ? handlers.agentLook(agent.key) : undefined;
    const art = look ? bust(look) : h("span", { class: "wb-blk-avatar-art" });
    const mark = agent.state === "waiting" ? " is-waiting" : agent.state === "working" ? " is-working" : "";
    return h("span", { class: small ? "wb-blk-avatar wb-blk-dcd-av-s" : "wb-blk-avatar", role: "img", "aria-label": name, title: name },
      art, h("span", { class: `wb-blk-avatar-mark${mark}`, "aria-hidden": "true" }));
  }

  /** @param {CardAgent} agent @param {string} key what the link is in the card @param {string} [extra] */
  function nameLink(agent, key, extra = "") {
    return h("a", { class: `wb-blk-name-link${extra}`, href: handlers.agentHref(agent.key), "data-key": key, title: extra ? agent.name : null, text: agent.name });
  }

  /**
   * A text cut to one line, whole in the library's tooltip on hover and keyboard focus when it is cut (the tooltip is a tab stop's description then).
   * @param {string} which @param {HTMLElement} node @param {string} text @param {string} hostClass @param {string} tipClass
   */
  function withTip(which, node, text, hostClass, tipClass) {
    const tip = h("span", { class: `pui-tooltip wb-blk-dcd-tip${tipClass}`, role: "tooltip", id: `${uid}-tip-${which}`, hidden: true, text });
    node.setAttribute("data-key", `cut ${which}`);
    const entry = { node, tip, text, cut: false };
    tips[which] = entry;
    const show = (/** @type {boolean} */ on) => { tip.hidden = !(on && entry.cut); };
    node.addEventListener("mouseenter", () => show(true));
    node.addEventListener("mouseleave", () => { if (document.activeElement !== node) show(false); });
    node.addEventListener("focus", () => show(true));
    node.addEventListener("blur", () => show(false));
    return h("span", { class: hostClass }, node, tip);
  }

  /** Mark each cut text: a cut one is a tab stop described by its tooltip, a whole one keeps its title. */
  function applyCut() {
    for (const entry of Object.values(tips)) {
      entry.cut = cutOf(entry.node);
      if (entry.cut) {
        entry.node.setAttribute("tabindex", "0");
        entry.node.setAttribute("aria-describedby", entry.tip.id);
        entry.node.removeAttribute("title");
      } else {
        entry.node.removeAttribute("tabindex");
        entry.node.removeAttribute("aria-describedby");
        entry.node.setAttribute("title", entry.text);
        entry.tip.hidden = true;
      }
    }
  }

  /** @param {CardModel} m */
  function head(m) {
    const close = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": COPY.close, title: COPY.close, "data-key": "close" }, icon("x", 16));
    close.addEventListener("click", () => handlers.onClose());
    const project = h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-dcd-proj", text: `· ${m.projectName}` });
    const bare = Boolean(handlers.bare);
    const row = h("div", { class: "wb-blk-dcd-id" },
      h("span", { class: "pui-badge pui-soft pui-warn wb-blk-dcd-kind", text: kindLower(m.kind) }),
      h("span", { class: "wb-blk-dcd-who" }, avatar(m.agent), nameLink(m.agent, "asker"),
        bare ? null : withTip("project", project, m.projectName, "wb-blk-dcd-proj-host", " is-end")),
      h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-dcd-age", text: m.age }),
      bare ? null : close);
    let back = null;
    if (m.back) {
      back = h("button", { class: "pui-btn pui-link pui-surface wb-blk-dcd-back", type: "button", "data-key": "back" }, icon("arrow-left", 16), h("span", { text: `Back to ${m.back}` }));
      back.addEventListener("click", () => handlers.onBack());
    }
    return h("div", { class: "pui-card-header wb-blk-dcd-head" }, back, row);
  }

  /**
   * The sentence over content that holds characters nobody can see, or null when it holds none.
   * @param {string} subject @param {boolean} many whether the subject is plural @param {unknown[]} texts
   * @param {"marked" | "plain" | ""} [where] where they are seen
   */
  function hidden(subject, many, texts, where = "") {
    let count = 0;
    /** @type {Set<string>} */
    const codes = new Set();
    for (const value of texts) {
      const found = findHidden(value);
      count += found.count;
      found.codes.forEach((code) => codes.add(code));
    }
    if (!count) return null;
    return h("div", { class: "wb-blk-note pui-soft pui-warn wb-blk-dcd-hidden", role: "note" }, icon("circle-alert", 16),
      h("span", { class: "wb-blk-note-text", text: hiddenLine(subject, many, count, [...codes], where) }));
  }

  /** @param {CardModel} m */
  function titleRow(m) {
    const title = h("h3", { class: "wb-blk-dcd-title", text: m.title });
    const plain = PLAIN_KINDS.includes(m.kind) ? plainToggle(Boolean(m.plain)) : null;
    const row = h("div", { class: "wb-blk-dcd-title-row" }, withTip("title", title, m.title, "wb-blk-dcd-tiphost", ""), plain);
    const request = m.request ? withTip("request", h("p", { class: "wb-blk-dcd-request", text: m.request }), m.request, "wb-blk-dcd-reqhost", "") : null;
    return [row, hidden("The title", false, [m.title]), request, m.request ? hidden("The request's name", false, [m.request]) : null];
  }

  /** @param {boolean} on */
  function plainToggle(on) {
    const button = h("button", { class: on ? "pui-btn pui-soft pui-theme wb-blk-dcd-plain" : "pui-btn pui-outline pui-surface wb-blk-dcd-plain", type: "button", "aria-pressed": String(on), text: COPY.plain, "data-key": "plain" });
    button.addEventListener("click", () => { if (handlers.onPlain) handlers.onPlain(!on); });
    return button;
  }

  /**
   * A body: rendered by the page's Markdown renderer, or under "Plain text" (or with no renderer) the text exactly as it came, its line breaks kept.
   * @param {CardModel} m
   */
  function text(m) {
    const value = m.text || "";
    if (m.plain || !handlers.markdown) {
      const cls = m.plain ? "wb-blk-dcd-text is-plain" : "wb-blk-dcd-text";
      return [hidden("This text", false, [value], "marked"), withMarks(h("p", { class: cls }), value)];
    }
    const where = PLAIN_KINDS.includes(m.kind) ? "plain" : "";   // only a kind with the toggle is sent to it
    return [hidden("This text", false, [value], where), h("div", { class: "wb-blk-dcd-text wb-blk-dcd-md" }, handlers.markdown(value))];
  }

  /**
   * Lines read for a delivery on this computer's own page, each set as text under its label, with an optional line under them.
   * @param {string} label @param {string} name @param {string[] | undefined} lines @param {string} [foot]
   */
  function readLines(label, name, lines, foot) {
    if (!lines || !lines.length) return null;
    return h("div", { class: "wb-blk-dcd-sec" }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: label }),
      h("ul", { class: "wb-blk-dcd-rows", "aria-label": name }, ...lines.map((line) => withMarks(h("li"), line))),
      foot ? h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-dcd-rows-foot", text: foot }) : null);
  }

  /** @param {string} line */
  const lineOf = (line) => h("p", { class: "wb-blk-dcd-line", text: line });

  /** @param {string} label @param {HTMLElement} control @param {string} [hint] */
  function field(label, control, hint) {
    return h("div", { class: "pui-field-group wb-blk-dcd-fld" }, h("label", { for: control.getAttribute("id"), text: label }), control,
      hint ? h("small", { class: "wb-blk-t-muted", text: hint }) : null);
  }

  /** @param {"note" | "answer" | "comment"} key @param {boolean} busy */
  function typedField(key, busy) {
    const id = `${uid}-${key}`;
    const control = key === "note"
      ? h("input", { id, type: "text", class: "pui-input wb-blk-dcd-input wb-blk-dcd-edge" })
      : h("textarea", { id, rows: "3", class: "pui-input wb-blk-dcd-textarea wb-blk-dcd-edge", "aria-keyshortcuts": key === "answer" ? "Control+Enter Meta+Enter" : null });
    const input = /** @type {HTMLInputElement} */ (control);
    input.value = typed[key];
    control.setAttribute("data-key", `field ${key}`);
    input.disabled = busy;
    control.addEventListener("input", () => {
      typed[key] = input.value;
      if (handlers.onTyped) handlers.onTyped(key, input.value, el.getAttribute("data-hash") || "");
    });
    if (key === "answer") {
      control.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
        if ((event.ctrlKey || event.metaKey) && event.key === "Enter") { event.preventDefault(); press("answered"); }
      });
    }
    const label = key === "note" ? COPY.note : key === "answer" ? COPY.answer : COPY.comment;
    return field(label, control, key === "answer" ? COPY.answerHint : undefined);
  }

  /**
   * Whether an alert is new: the same words drawn again by a redraw are not announced again (a new alert node is read out each time it is inserted).
   * @param {string} key
   */
  function fresh(key) {
    const isNew = key !== alerted;
    alerted = key;
    return isNew;
  }

  /** @param {Failure | null | undefined} failure */
  function failureOf(failure) {
    if (!failure) return [];
    const role = fresh(`failure\n${failure.text}\n${failure.command || ""}`) ? "alert" : null;
    const note = h("div", { class: "wb-blk-note pui-soft pui-error", role }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text: failure.text }));
    if (role) alertNode = note;
    if (!failure.command) return [note];
    const command = failure.command;
    const copy = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-dcd-copy", type: "button", "aria-label": COPY.copyAccept, text: COPY.copy, "data-key": "copy" });
    copy.addEventListener("click", () => { if (handlers.onCopy) handlers.onCopy(command); });
    const code = withMarks(h("code", { class: "wb-blk-t-code wb-blk-dcd-command-code" }), command);
    return [note, hidden("The command to copy", false, [command], "marked"), h("div", { class: "wb-blk-dcd-command" }, code, copy)];
  }

  /**
   * One button of the row. `busy` is the word in flight, if any: its button reads its "-ing" word with the spinner, and every button is disabled.
   * @param {string} word @param {string} label @param {string} busyLabel @param {string} style @param {string | null | undefined} busy @param {HTMLElement | null} [glyph]
   */
  function button(word, label, busyLabel, style, busy, glyph = null) {
    const mine = busy === word;
    const node = h("button", { class: `pui-btn ${style}`, type: "button", "data-word": word, "aria-busy": mine ? "true" : null },
      mine ? spinner(12) : glyph, mine ? busyLabel : label);
    /** @type {HTMLButtonElement} */ (node).disabled = Boolean(busy);
    node.addEventListener("click", () => press(word));
    return node;
  }

  /** @param {HTMLElement[]} buttons @param {boolean} working */
  function actionsRow(buttons, working) {
    if (!buttons.length) return null;
    return h("div", { class: "wb-blk-actions wb-blk-dcd-actions" }, working ? h("span", { class: "wb-blk-dcd-working", role: "status", text: COPY.working }) : null, ...buttons);
  }

  /** @param {CardModel} m */
  function wordButtons(m) {
    const busy = m.busy || null;
    const lanDelivery = Boolean(m.lan && m.effect && m.effect.variant === "deliver");
    const drawn = buttonsFor(m.kind, m.actions, { withheld: m.withheld || [], lanDelivery });
    const row = actionsRow(drawn.map((b) => button(b.word, b.label, b.busy, b.solid ? "pui-solid pui-theme" : "pui-outline pui-surface", busy)), Boolean(busy && isJob(m.kind, busy)));
    const line = withheldLine((m.withheld || []).filter((w) => m.actions.includes(w)));
    return [row, line ? h("p", { class: "wb-blk-dcd-withheld", role: "note", text: line }) : null];
  }

  /** @param {string} label @param {string} name @param {string} value */
  function exactBlock(label, name, value) {
    return h("div", { class: "wb-blk-dcd-sec" }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: label }),
      hidden("This text", false, [value], "marked"), withMarks(h("pre", { class: "wb-blk-block wb-blk-dcd-exact", tabindex: "0", "data-key": `block ${name}`, "aria-label": name }), value));
  }

  /** @param {string} summary @param {HTMLElement} inside */
  function disclosure(summary, inside) {
    const node = /** @type {HTMLDetailsElement} */ (h("details", { class: "wb-blk-dcd-disc" }, h("summary", { "data-key": `open ${summary}` }, icon("chevron-right", 16), h("span", { text: summary })), inside));
    if (opened.has(summary)) node.open = true;
    node.addEventListener("toggle", () => { if (node.open) opened.add(summary); else opened.delete(summary); });
    return node;
  }

  /** @param {import("./decision-card-model.js").ChangeLine} line @param {string} key */
  function changeLine(line, key) {
    if (line.kind === "place" || line.kind === "word") return h("p", { class: `wb-blk-dcd-ln is-${line.kind}`, text: line.text });
    const text = h("span", { class: "wb-blk-dcd-ln-t" });
    const fold = foldLine(line.text);
    // after "Show N more characters" the keyboard goes to the line it opened, and finds it again after a redraw
    const whole = () => { text.setAttribute("tabindex", "-1"); text.setAttribute("data-key", key); text.replaceChildren(line.text); };
    if (fold && !opened.has(key)) {
      const more = h("button", { class: "wb-blk-dcd-textlink wb-blk-dcd-more", type: "button", "data-key": key, text: moreLabel(fold.more) });
      more.addEventListener("click", () => { opened.add(key); whole(); if (model) stampKeys(el, keyOf(model)); text.focus({ preventScroll: true }); });
      text.append(fold.shown, " ", more);
    } else if (fold) whole();
    else text.append(line.text);      // text, never markup: a changed file may hold a page's code
    return h("div", { class: `wb-blk-dcd-ln is-${line.kind}` }, h("span", { class: "wb-blk-dcd-ln-s", text: line.kind === "add" ? "+" : line.kind === "gone" ? "-" : " " }), text);
  }

  /** The lines of one file, drawn when it is opened: a long change is not drawn before it is asked for. @param {CardModel} m @param {import("./decision-card-model.js").ChangedFile} file @param {number} at */
  function changedFile(m, file, at) {
    const about = h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-dcd-chg-about", text: file.about });
    const title = h("span", { class: "wb-blk-t-code wb-blk-dcd-chg-path", text: file.title });
    if (!file.lines.length && !file.asks) return h("li", { class: "wb-blk-dcd-chg-file" }, title, about);
    const key = `changes ${at} ${file.path}`;
    const inside = h("div", { class: "wb-blk-block wb-blk-dcd-chg-lines", tabindex: "0", role: "region", "aria-label": file.title, translate: "no", "data-key": `${key} lines` });
    const node = /** @type {HTMLDetailsElement} */ (h("details", { class: "wb-blk-dcd-disc wb-blk-dcd-chg-disc" }, h("summary", { "data-key": key }, icon("chevron-right", 16), h("span", { class: "wb-blk-dcd-chg-sum" }, title, about)), inside));
    const drawLines = (/** @type {boolean} */ again) => {      // again: the person opened it, so a read that failed is asked for once more
      const part = ((m.changes && m.changes.parts) || {})[file.path] || {};
      const found = m.changes && m.changes.found;
      const lines = file.lines.length ? file.lines : typeof part.diff === "string" ? changeLines(part.diff, (found && found.words) || {}).flatMap((f) => f.lines) : null;
      if (lines) inside.replaceChildren(...lines.map((line, n) => changeLine(line, `${key} line ${n}`)));
      else if (part.failure && !again) inside.replaceChildren(h("p", { class: "wb-blk-dcd-ln is-word", text: part.failure.text }));
      else inside.replaceChildren(spinner(16));
      if (!lines && !part.busy && (!part.failure || again) && handlers.onChanges) handlers.onChanges(m.id, file.path);
    };
    if (opened.has(key)) { node.open = true; drawLines(false); }
    node.addEventListener("toggle", () => {
      if (node.open === opened.has(key)) return;      // a redraw opened it again
      if (node.open) { opened.add(key); drawLines(true); if (model) stampKeys(el, keyOf(model)); } else { opened.delete(key); inside.replaceChildren(); }
    });
    return h("li", { class: "wb-blk-dcd-chg-file" }, node);
  }

  /**
   * "Show the changes" of a card that holds changed files, and what it opened: the files, each with its lines. Nothing is read before the press.
   * @param {CardModel} m
   */
  function changesPart(m) {
    const now = m.changes;
    if (!now || !handlers.onChanges) return null;
    if (!now.found) {
      const press = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-dcd-chg-btn", type: "button", "data-key": "changes", "aria-busy": now.busy ? "true" : null, "aria-disabled": now.busy ? "true" : null }, now.busy ? spinner(12) : icon("list", 16), COPY.changes);
      // never `disabled`: it would lose the keyboard's place while the changes are read
      press.addEventListener("click", () => { if (!now.busy && handlers.onChanges) handlers.onChanges(m.id); });
      return h("div", { class: "wb-blk-dcd-sec" }, press,
        now.failure ? h("div", { class: "wb-blk-note pui-soft pui-error", role: "status" }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text: now.failure.text })) : null);
    }
    const all = changesOf(now.found);
    return h("div", { class: "wb-blk-dcd-sec wb-blk-dcd-chg", role: "group", "aria-label": all.head[0] },
      h("strong", { class: "wb-blk-t-name wb-blk-dcd-chg-head", tabindex: "-1", "data-key": "changes", text: all.head[0] }),      // the button's key: the keyboard comes here from it
      ...all.head.slice(1).map((line) => h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-dcd-chg-code", text: line })),
      h("ul", { class: "wb-blk-dcd-paths wb-blk-dcd-chg-list" }, ...all.files.map((file, at) => changedFile(m, file, at)), ...all.others.map((line) => h("li", { class: "wb-blk-t-small wb-blk-dcd-chg-file", text: line }))),
      ...all.told.map((line) => h("p", { class: "wb-blk-dcd-line", text: line })));
  }

  // --- the kinds -------------------------------------------------------------------------------------------------------------

  /** @param {CardModel} m @param {Failure | null} failure */
  function effectBody(m, failure) {
    const effect = /** @type {EffectContent} */ (m.effect);
    const deliver = effect.variant === "deliver";
    const line = deliver ? (m.lan ? COPY.lanLine : COPY.deliverLine) : COPY.publishLine;
    if (!deliver) {
      return [titleRow(m), exactBlock(COPY.publishLabel, COPY.publishName, effect.text), changesPart(m), lineOf(line), typedField("note", Boolean(m.busy)), ...failureOf(failure),
        ...wordButtons(m)];
    }
    // what this computer's own page read for the delivery: never drawn over the local network, where the host reads none of it
    const local = m.lan ? [] : [readLines(COPY.creditsLabel, COPY.creditsName, effect.credits),
      readLines(COPY.soundsLabel, COPY.soundsName, effect.sounds, effect.soundsSha256 ? `sha256 of these rows: ${effect.soundsSha256}` : ""),
      readLines(COPY.scanLabel, COPY.scanName, effect.scan)];
    const read = m.lan ? [] : [...(effect.credits || []), ...(effect.sounds || []), ...(effect.scan || [])];
    return [titleRow(m), exactBlock(COPY.deliverLabel, COPY.deliverName, effect.text), hidden("The lines under the delivery", true, read, "marked"), ...local, lineOf(line), typedField("note", Boolean(m.busy)),
      ...failureOf(failure), ...wordButtons(m)];
  }

  /** What stops the plan before its end, said beside its buttons. @param {PlanContent} plan */
  function stopsNote(plan) {
    const missing = plan.missing || [];
    if (!missing.length && !plan.cycles) return null;
    return h("div", { class: "wb-blk-note pui-soft pui-warn wb-blk-dcd-stops", role: "note" }, icon("circle-alert", 16),
      h("span", { class: "wb-blk-note-text" },
        missing.length ? h("span", { text: COPY.stops }) : null,
        ...missing.map((row) => h("span", { text: `${row.task}: ${row.file}` })),
        plan.cycles ? h("span", { text: COPY.cycles }) : null));
  }

  /** @param {CardModel} m @param {Failure | null} failure */
  function planBody(m, failure) {
    const plan = /** @type {PlanContent} */ (m.plan);
    const busy = Boolean(m.busy);
    const cell = (/** @type {PlanRow} */ row, /** @type {string} */ key, /** @type {string} */ label) => {
      const attrs = { role: "cell", "data-label": label };
      if (key === "agent") return h("td", attrs, row.agent ? h("span", { class: "wb-blk-dcd-twho" }, avatar(row.agent), nameLink(row.agent, `task ${row.n}`, " wb-blk-t-name")) : "-");
      if (key === "n") return h("td", { ...attrs, class: "wb-blk-dcd-num", text: row.n });
      if (key === "skill") return withMarks(h("td", { ...attrs, class: "wb-blk-t-code" }), row.skill);
      return withMarks(h("td", attrs), /** @type {Record<string, string>} */ (/** @type {unknown} */ (row))[key]);
    };
    // the roles are written out: a narrow card draws the rows as blocks (`blocks.css`), and a table drawn as blocks loses the roles it had
    const table = h("div", { class: "wb-blk-dcd-tbox", tabindex: "0", role: "region", "aria-label": COPY.planTasks, "data-key": "tasks" },
      h("table", { class: "pui-table wb-blk-dcd-table", role: "table" },
        h("thead", { role: "rowgroup" }, h("tr", { role: "row" }, ...PLAN_COLUMNS.map(([key, label]) => h("th", { scope: "col", role: "columnheader", class: key === "n" ? "wb-blk-dcd-num" : null, text: label })))),
        h("tbody", { role: "rowgroup" }, ...plan.rows.map((row) => h("tr", { role: "row" }, ...PLAN_COLUMNS.map(([key, label]) => cell(row, key, label)))))));
    let waits = null;
    if (plan.waits.length) {
      const headId = `${uid}-waits`;
      waits = h("div", { class: "wb-blk-dcd-waits", role: "group", "aria-labelledby": headId },
        h("strong", { class: "wb-blk-t-name", id: headId, text: COPY.waitsTitle }),
        h("ul", { class: "wb-blk-dcd-wlist" }, ...plan.waits.map((wait) => {
          const id = `${uid}-go-${wait.key}`;
          const box = /** @type {HTMLInputElement} */ (h("input", { id, type: "checkbox", class: "pui-checkbox", "data-key": `go ${wait.key}` }));
          box.checked = goAhead.has(wait.key);
          box.disabled = busy;
          box.addEventListener("change", () => { if (box.checked) goAhead.add(wait.key); else goAhead.delete(wait.key); });
          return h("li", { class: "wb-blk-dcd-witem" }, h("label", { class: "wb-blk-dcd-check", for: id }, box, h("span", { text: goAheadLabel(wait.task) })),
            h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: waitsFor(wait.waitsFor) }));
        })),
        h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-dcd-wnote", text: COPY.waitsNote }));
    }
    const cells = [...plan.rows.flatMap((row) => [row.title, row.skill, row.after, row.milestone, row.web]), ...plan.waits.flatMap((w) => [w.task, w.waitsFor]),
      ...(plan.missing || []).flatMap((row) => [row.task, row.file]), plan.limits];
    return [titleRow(m), hidden("The plan's tasks", true, cells), table, waits, lineOf(plan.limits), hidden("The plan as text", false, [plan.text]),
      disclosure(COPY.planText, withMarks(h("pre", { class: "wb-blk-block wb-blk-dcd-exact" }), plan.text)),
      stopsNote(plan), typedField("note", busy), ...failureOf(failure), ...wordButtons(m)];
  }

  /** @param {CardModel} m @param {Failure | null} failure */
  function routeBody(m, failure) {
    const route = /** @type {RouteContent} */ (m.route);
    const busy = m.busy || null;
    // the planning agent's reply, rendered as the old card drew it; with no renderer (or under Plain text) the text exactly as it came
    const rendered = handlers.markdown && !m.plain ? handlers.markdown(route.reply) : null;
    if (rendered) { rendered.setAttribute("data-key", "reply"); rendered.setAttribute("tabindex", "0"); rendered.setAttribute("aria-label", COPY.replyName); }
    const reply = disclosure(COPY.reply, rendered ? h("div", { class: "wb-blk-block wb-blk-dcd-md" }, rendered)
      : withMarks(h("pre", { class: "wb-blk-block wb-blk-dcd-exact", tabindex: "0", "data-key": "reply", "aria-label": COPY.replyName }), route.reply));
    const said = hidden("The agent's reply", false, [route.reply], rendered ? "plain" : "");
    const [cancel, choose] = [ROUTE_BUTTONS.cancel, ROUTE_BUTTONS.choose];
    const first = actionsRow([button(cancel[0], cancel[1], cancel[2], "pui-outline pui-surface", busy), button(choose[0], choose[1], choose[2], "pui-outline pui-theme", busy)], false);
    if (!route.choosing) return [titleRow(m), text(m), said, reply, ...failureOf(failure), first];
    const id = `${uid}-flow`;
    if (!typed.flow) typed.flow = route.flow || route.flows[0] || "";
    const select = /** @type {HTMLSelectElement} */ (h("select", { id, "data-key": "flow", class: "pui-input wb-blk-dcd-input wb-blk-dcd-edge" },
      ...route.flows.map((flow) => h("option", { value: flow, selected: flow === typed.flow, text: flow }))));
    select.value = typed.flow;
    select.disabled = Boolean(busy);
    select.addEventListener("change", () => { typed.flow = select.value; });
    const go = ROUTE_BUTTONS.route;
    const routeRow = actionsRow([button(go[0], go[1], go[2], "pui-solid pui-theme", busy)], Boolean(busy && isJob(m.kind, busy)));
    // a failure stands above the buttons of the control that sent it: Cancel's row, or the Route row
    if (failure && (failure.word || sent) === cancel[0]) return [titleRow(m), text(m), said, reply, ...failureOf(failure), first, field(COPY.flow, select, COPY.flowHint), routeRow];
    return [titleRow(m), text(m), said, reply, first, field(COPY.flow, select, COPY.flowHint), ...failureOf(failure), routeRow];
  }

  /** @param {CardModel} m */
  function dropZone(m) {
    const review = /** @type {ReviewContent} */ (m.review);
    const errId = `${uid}-drop-err`;
    const input = /** @type {HTMLInputElement} */ (h("input", { type: "file", class: "wb-blk-dcd-drop-in", "aria-label": COPY.handOver, "data-key": "file",
      "aria-invalid": drop === "refused" ? "true" : null, "aria-describedby": drop === "refused" ? errId : null }));
    input.disabled = Boolean(m.busy);
    const words = h("span", { class: "wb-blk-dcd-drop-t", text: drop === "over" ? COPY.dropOver : COPY.dropIdle });
    const zone = h("label", { class: drop === "idle" ? "wb-blk-dcd-drop" : `wb-blk-dcd-drop is-${drop}` }, input, icon("upload", 18), words,
      h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-dcd-drop-h", text: dropHint(review.taskId, review.limit) }));
    /** Dragging over and out changes the zone in place (a redraw in the middle of a drag would take the target away). @param {boolean} on */
    const hover = (on) => {
      zone.classList.toggle("is-over", on);
      if (on) zone.classList.remove("is-refused");
      words.textContent = on ? COPY.dropOver : COPY.dropIdle;
    };
    /** @param {File | null | undefined} file */
    const take = (file) => {
      if (!file) { drop = "idle"; return render(); }
      if (file.size > review.maxBytes) { drop = "refused"; return render(); }   // nothing is kept, and the card stays as it was
      drop = "idle";
      render();
      if (handlers.onHandFile) handlers.onHandFile(m.id, file);
    };
    const over = (/** @type {DragEvent} */ event) => { event.preventDefault(); hover(true); };
    zone.addEventListener("dragenter", over);
    zone.addEventListener("dragover", over);
    // moving onto the zone's own icon or words leaves the zone for a child of it: the file is still over the zone
    zone.addEventListener("dragleave", (/** @type {DragEvent} */ event) => { if (!(event.relatedTarget && zone.contains(/** @type {Node} */ (event.relatedTarget)))) hover(false); });
    zone.addEventListener("drop", (/** @type {DragEvent} */ event) => {
      event.preventDefault();
      const files = event.dataTransfer ? event.dataTransfer.files : null;
      take(files && files.length ? files[0] : null);
    });
    input.addEventListener("change", () => take(input.files && input.files.length ? input.files[0] : null));
    return h("div", { class: "wb-blk-dcd-sec" }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: COPY.handOver }),
      h("div", { class: "pui-field-group wb-blk-dcd-fld" }, zone,
        drop === "refused" ? h("small", { id: errId, class: "wb-blk-dcd-err", role: refusedAlert ? "alert" : null, text: dropRefusal(review.limit) }) : null,
        review.handed ? h("small", { class: "wb-blk-t-small wb-blk-t-muted", role: "status", text: review.handed }) : null));
  }

  /** @param {CardModel} m @param {Failure | null} failure */
  function reviewBody(m, failure) {
    const review = /** @type {ReviewContent} */ (m.review);
    const paths = (/** @type {string[]} */ list, /** @type {boolean} */ open) => h("ul", { class: "wb-blk-dcd-paths" }, ...list.map((path) => {
      let link = null;
      if (open) {
        link = h("a", { class: "wb-blk-dcd-textlink", href: "#", "aria-label": `${COPY.open} ${path}`, "data-key": `path ${path}`, text: COPY.open });
        link.addEventListener("click", (/** @type {Event} */ event) => { event.preventDefault(); if (handlers.onOpenPath) handlers.onOpenPath(path); });
      }
      return h("li", { class: "wb-blk-dcd-path" }, withMarks(h("code", { class: "wb-blk-t-code", title: path }), path), link);
    }));
    const files = h("div", { class: "wb-blk-dcd-sec" }, hidden("The file names", true, [...review.returned, ...review.kept], "marked"),
      h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: COPY.returned }), paths(review.returned, true),
      review.kept.length ? h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-dcd-kept", text: COPY.kept }) : null, review.kept.length ? paths(review.kept, false) : null);
    const verdicts = h("div", { class: "wb-blk-actions wb-blk-dcd-verdicts" }, ...VERDICTS.map((word) => {
      const node = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", "data-verdict": word, text: word });
      /** @type {HTMLButtonElement} */ (node).disabled = Boolean(m.busy);
      node.addEventListener("click", () => { if (handlers.onVerdict) handlers.onVerdict(m.id, word); });
      return node;
    }));
    return [titleRow(m), text(m), changesPart(m), files, lineOf(`Ending: ${review.ending}`), typedField("comment", Boolean(m.busy)), dropZone(m),
      disclosure(COPY.verdict, verdicts), ...failureOf(failure), ...wordButtons(m)];
  }

  /** @param {CardModel} m @param {Failure | null} failure */
  function openBody(m, failure) {
    // not read yet: what the list gave (the title) and a loading line; no content, so no word to press
    if (m.loading) {
      const title = h("div", { class: "wb-blk-dcd-title-row" }, h("h3", { class: "wb-blk-dcd-title", title: m.title, text: m.title }));
      return failure ? [title, ...failureOf(failure)] : [title, loadingLine(COPY.loading)];
    }
    if (m.kind === "effect" && m.effect) return effectBody(m, failure);
    if (m.kind === "plan" && m.plan) return planBody(m, failure);
    if (m.kind === "question" && m.route) return routeBody(m, failure);
    if (m.kind === "review" && m.review) return reviewBody(m, failure);
    if (m.kind === "question") return [titleRow(m), text(m), changesPart(m), typedField("answer", Boolean(m.busy)), ...failureOf(failure), ...wordButtons(m)];
    if (m.kind === "your_document") return [titleRow(m), text(m), lineOf(COPY.documentLine)];
    return [titleRow(m), text(m), ...failureOf(failure), ...wordButtons(m)];   // an acceptance, and a kind the page does not know (no button for a word it does not know)
  }

  /** @param {CardModel} m @param {Resolved} done @param {Failure | null} failure */
  function resolvedBody(m, done, failure) {
    /** @type {(HTMLElement | string)[]} */
    let by = [];
    if (done.by && done.by.how === "peers") by = [COPY.peers];
    else if (done.by && done.by.agent && done.by.how === "delegation") by = ["decided by ", avatar(done.by.agent, true), nameLink(done.by.agent, "decider"), ` under delegation "${done.by.delegation || ""}"`];
    else if (done.by && done.by.agent) by = ["answered by agent ", avatar(done.by.agent, true), nameLink(done.by.agent, "decider")];
    const box = h("div", { class: "wb-blk-dcd-resolved", role: "status" },
      h("div", { class: "wb-blk-dcd-resolved-top" },
        h("span", { class: "pui-chip pui-success pui-soft wb-blk-dcd-chip", text: resultText(m.kind, done.outcome) }),
        h("span", { class: "wb-blk-dcd-resolved-title", title: m.title, text: m.title })),
      by.length ? h("p", { class: "wb-blk-dcd-by" }, ...by) : null,
      done.reopened ? h("p", { class: "wb-blk-dcd-line", text: reopenedLine(m.kind) }) : null);
    const buttons = [];
    if (done.left > 0) {
      const next = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", "data-word": "next" }, icon("arrow-right", 16), nextLabel(done.left));
      next.addEventListener("click", () => { if (handlers.onNext) handlers.onNext(); });
      buttons.push(next);
    }
    if (m.actions.includes("reopen") && !done.reopened && !(m.withheld || []).includes("reopen")) {
      const reopen = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", "data-word": "reopen", "aria-busy": m.busy === "reopen" ? "true" : null },
        m.busy === "reopen" ? spinner(12) : icon("rotate-ccw", 16), COPY.reopen);
      /** @type {HTMLButtonElement} */ (reopen).disabled = Boolean(m.busy);
      reopen.addEventListener("click", () => { if (handlers.onReopen) handlers.onReopen(m.id); });
      buttons.push(reopen);
    }
    // the refusal of a reopen stands under the button that sent it (canvas UB-15, "Reopen refused")
    return [box, actionsRow(buttons, false), ...failureOf(failure)];
  }

  // --- drawing and sending ---------------------------------------------------------------------------------------------------

  function render() {
    const m = model;
    if (!m) return;
    tips = {};
    el.setAttribute("aria-label", cardName(m.kind, m.agent.name, m.projectName));
    el.classList.toggle("is-phone", Boolean(m.phone));
    const failure = ownFailure || m.failure || null;
    if (!failure) alerted = "";
    refusedAlert = drop === "refused" ? !refusedShown : false;
    refusedShown = drop === "refused";
    alertNode = null;
    try {
      const parts = m.resolved ? resolvedBody(m, m.resolved, failure) : openBody(m, failure);
      // the body is made once, since it is what scrolls: a redraw of the same decision stays where the person is in it
      const at = drawnId === keyOf(m) ? body.scrollTop || 0 : 0;
      drawnId = keyOf(m);
      keepFocus(el, () => { fill(body, ...parts); syncChildren(el, [head(m), body]); stampKeys(el, keyOf(m)); });
      body.scrollTop = at;
      el.setAttribute("data-hash", m.hash);   // bound to the card in its markup, never shown (REQ-20)
    } catch (error) {
      // the drawn decision is no longer the one the card holds: leave nothing to press
      model = null;
      latest = null;
      drawnId = null;
      el.replaceChildren();
      throw error;
    }
    applyCut();
    if (alertNode) scrollIn(alertNode);   // a new refusal is not left under the fold
  }

  /**
   * Send one word: the hash is read back from the card's markup at the click and checked, with the exact content on the page, against the decision as the
   * screen last read it; a card that no longer matches sends nothing, draws the decision as it was read and says it is out of date.
   * @param {string} word
   */
  function press(word) {
    const m = model;
    if (!m || m.busy || m.resolved || m.loading) return;
    if (word === "answered" && m.kind === "question" && (!m.actions.includes("answered") || (m.withheld || []).includes("answered"))) return;
    if (word === ROUTE_BUTTONS.choose[0]) { if (handlers.onChooseFlow) handlers.onChooseFlow(m.id); return; }
    const now = latest || m;
    const hash = el.getAttribute("data-hash") || "";
    const exact = el.querySelector(".wb-blk-dcd-exact");
    if (hash !== now.hash || (now.effect && (!exact || exact.textContent !== now.effect.text))) {
      model = now;
      ownFailure = { text: COPY.outOfDate };
      render();
      handlers.onStale(m.id);
      return;
    }
    ownFailure = null;
    sent = word;
    /** @type {AnswerPayload} */
    const payload = { hash };
    if (word === "rejected" && typed.note) payload.note = typed.note;
    if (word === "answered" && m.kind === "question") payload.answer = typed.answer;
    if (word === "answered" && m.kind === "review") payload.comment = typed.comment;
    if (word === "approved" && m.kind === "plan") payload.goAhead = [...goAhead];
    if (word === ROUTE_BUTTONS.route[0]) payload.flow = typed.flow;
    handlers.onAnswer(m.id, word, payload);
  }

  /**
   * Draw the card for a decision as the screen read it. A new decision (another id) starts with nothing typed; the same decision read again keeps what
   * the person typed and the card's own out-of-date line. The same open decision read again with another hash or another exact content keeps the
   * content drawn (and its hash in the markup): the next click is refused as out of date and draws it as read. When the card turns resolved with the
   * focus inside it, the focus goes to "Next decision (n left)", else to the panel's Close, never to Reopen.
   * @param {CardModel} next
   */
  function set(next) {
    const wasOpen = Boolean(model && !model.resolved);
    const same = Boolean(model && keyOf(model) === keyOf(next));
    if (!same) {
      typed.answer = ""; typed.note = ""; typed.comment = ""; typed.flow = "";
      goAhead.clear();
      opened.clear();
      drop = "idle";
      sent = "";
    }
    if (!same || next.resolved) ownFailure = null;
    if (next.typed) Object.assign(typed, next.typed);
    if (next.review && next.review.drop) drop = next.review.drop;
    const focused = /** @type {HTMLElement | null} */ (document.activeElement);
    const inside = Boolean(focused && el.contains(focused));
    const drawn = model;
    const changed = Boolean(drawn && same && !drawn.resolved && !next.resolved && !drawn.loading && !next.loading
      && (drawn.hash !== next.hash || (drawn.effect ? drawn.effect.text : null) !== (next.effect ? next.effect.text : null)));
    latest = next;
    model = drawn && changed
      ? { ...next, hash: drawn.hash, title: drawn.title, text: drawn.text, effect: drawn.effect, plan: drawn.plan, route: drawn.route, review: drawn.review, actions: drawn.actions }
      : next;
    render();
    if (wasOpen && next.resolved && inside) {
      // to "Next decision" when it is there, which only shows another one; never to Reopen, which a second Enter would press
      const onward = /** @type {HTMLElement | null} */ (el.querySelector('[data-word="next"]'));
      (onward || safePlace(el)).focus({ preventScroll: true });
    }
  }

  /**
   * Measure which one-line texts (the title, the project) are cut, once the card is in the page and after a change of its width. `cut` replaces the
   * layout's measure (a test, or a still picture).
   * @param {(node: HTMLElement) => boolean} [cut]
   */
  function measure(cut) {
    if (cut) cutOf = cut;
    applyCut();
  }

  /**
   * Show or hide the tooltip of a cut text ("title" or "project"), as hovering or focusing it does; a text that is whole has none to show.
   * @param {"title" | "project"} which
   * @param {boolean} shown
   */
  function showTip(which, shown) {
    const entry = tips[which];
    if (entry) entry.tip.hidden = !(shown && entry.cut);
  }

  return { el, set, measure, showTip };
}
