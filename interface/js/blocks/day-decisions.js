// @ts-check
// The day's decisions (UB-16b, SCREEN-28): the decisions agents took on one runtime day, under a delegation or by a peer review, opened from the feed's
// day summary line at #/p/<id>/agent-decisions/<day>; and the head of the card an item opens, with "Back to the day's decisions", its resolved line,
// Reopen and the reversal record (the card itself is UB-15's). Each item is one button row; the arrow keys move through the rows, Enter opens the card.
// It sends nothing: Reopen, Back, Close and an item call their handlers.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { arrowNav } from "../frame/arrows.js";
import { syncChildren, keepFocus, holdFocus } from "./children.js";
import { loadingLine } from "./spinner.js";
import { stateParts } from "./place-panel.js";
import { kindLower } from "./inbox-model.js";
import { panel, createHead, title, section, errorNote, withheldLine, avatar, backButton, closeButton } from "./task-detail-parts.js";
import { WORDS, dayItemName, dayRegionName, pastTenNote, underDelegation, decidedName, resultChip, reversalLine } from "./task-detail-model.js";

let counter = 0;

/** A title is cut when its text is wider than its box (measured by the page; a test sets the two widths). @param {HTMLElement} node */
function isCut(node) {
  const n = /** @type {{ scrollWidth?: number, clientWidth?: number }} */ (/** @type {unknown} */ (node));
  return typeof n.scrollWidth === "number" && typeof n.clientWidth === "number" && n.scrollWidth > n.clientWidth;
}

/**
 * One item as its row: the kind word as the muted soft badge, the title (cut with an ellipsis) with the muted line under it (the task, or the resolving
 * agent and the delegation), the time and a chevron. A cut title is shown whole in the library's tooltip on hover and on keyboard focus; Escape hides it.
 * @param {import("./task-detail-model.js").DayItem} item
 * @param {(id: number) => void} onOpen
 * @param {import("./task-detail-parts.js").LookOf} [lookOf]
 */
export function dayRow(item, onOpen, lookOf) {
  counter += 1;
  const tipId = `wb-blk-tk-tip-${counter}`;
  const titleEl = h("span", { class: "wb-blk-tk-row-title", text: item.title });
  const meta = item.delegation
    ? h("span", { class: "wb-blk-tk-row-meta" }, avatar({ agent: item.agent || "", state: item.agentState || "", lookOf }),
      h("span", { class: "wb-blk-name-link", text: item.agent || "" }), h("span", { text: underDelegation(item.delegation) }))
    : h("span", { class: "wb-blk-tk-row-meta" }, h("span", { text: item.task || "" }));
  const row = h("button", { class: "wb-blk-tk-row wb-blk-inset-focus", type: "button", "aria-label": dayItemName(item), "data-key": `decision ${item.id}` },
    h("span", { class: "pui-badge pui-soft pui-muted", text: kindLower(item.kind) }),
    h("span", { class: "wb-blk-tk-row-main" }, titleEl, meta),
    h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tk-time", text: item.time }),
    icon("chevron-right", 16));
  row.addEventListener("click", () => onOpen(item.id));
  const tip = h("span", { class: "pui-tooltip wb-blk-tk-tip", role: "tooltip", id: tipId, hidden: true, text: item.title });
  /** The tooltip, and the row's description by it, only while the title is cut: the row's name already holds the whole title. @param {boolean} shown */
  const show = (shown) => {
    const cut = isCut(titleEl);
    if (cut) row.setAttribute("aria-describedby", tipId); else row.removeAttribute("aria-describedby");
    tip.hidden = !(shown && cut);
  };
  const keyboard = () => {
    try { return typeof row.matches !== "function" || row.matches(":focus-visible"); } catch { return true; }
  };
  row.addEventListener("mouseenter", () => show(true));
  row.addEventListener("mouseleave", () => { if (document.activeElement !== row || !keyboard()) show(false); });
  row.addEventListener("focus", () => { if (keyboard()) show(true); });
  row.addEventListener("blur", () => show(false));
  row.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key === "Escape" && !tip.hidden) { tip.hidden = true; event.stopPropagation(); }
  });
  return h("li", { class: "pui-list-item" }, h("div", { class: "wb-blk-tk-tipwrap" }, row, tip));
}

/**
 * One section of the list: its heading with its count, the muted line of the count past the 10 when it applies, then the rows.
 * @param {string} name @param {import("./task-detail-model.js").DayItem[]} items @param {(id: number) => void} onOpen
 * @param {import("./task-detail-parts.js").LookOf} [lookOf] @param {string} [note]
 */
export function daySection(name, items, onOpen, lookOf, note = "") {
  const list = h("ul", { class: "pui-list pui-hoverable wb-blk-tk-list" }, ...items.map((item) => dayRow(item, onOpen, lookOf)));
  return section(name, items.length, note ? h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tk-note", text: note }) : null, list);
}

/**
 * `onRetry` returns when its read answered: until then Try again is off.
 * @param {{ onClose: () => void, onOpenItem: (id: number) => void, onRetry?: () => unknown, lookOf?: import("./task-detail-parts.js").LookOf,
 *   onGrip?: () => void, size?: string | null }} handlers
 */
export function createDayDecisions({ onClose, onOpenItem, onRetry, lookOf, onGrip, size = null }) {
  const { el, grip } = panel({ size, onGrip, onEscape: () => onClose() });
  const head = createHead(onClose, () => {});
  const body = h("div", { class: "pui-card-content wb-blk-tk-body" });
  el.append(head.el, body);
  arrowNav(body, ".wb-blk-tk-row");
  /** @typedef {{ state: "loading" | "ready" | "error", day: string, reviews?: import("./task-detail-model.js").DayItem[],
   *   delegated?: import("./task-detail-model.js").DayItem[], delegatedTotal?: number, said?: Parameters<typeof stateParts>[0] }} Model */
  /** The loading line or the failure drawn, kept while it says the same: a new node would be told again, and a loading sign would start over. */
  let told = { key: "", parts: /** @type {HTMLElement[]} */ ([]) };
  /** @type {Model | null} */
  let last = null;
  /** The Try again of the day drawn: another day's is not off for this one's read. */
  let retried = { day: "", run: /** @type {(() => unknown) | undefined} */ (undefined) };

  /** Read again; once the read answered, the same failure is drawn anew, so that it is told once more. */
  function retry() {
    const answer = /** @type {any} */ (onRetry ? onRetry() : undefined);
    if (!answer || typeof answer.then !== "function") return answer;
    return Promise.resolve(answer).finally(() => { told = { key: "", parts: [] }; if (last) set(last); });
  }

  /**
   * `delegated`: the decisions taken under a delegation that the feed does not show (past its first 10); `delegatedTotal`: the read's total of the day.
   * `said`: why the day cannot be drawn, in the state "error" (`app/models/panel-state.js`).
   * @param {Model} model
   */
  function set(model) {
    const { state, day, reviews = [], delegated = [], delegatedTotal = 0, said = { kind: "failed", text: WORDS.readFailed, retry: true } } = model;
    last = model;
    if (day !== retried.day) retried = { day, run: () => retry() };
    // nothing listed is none taken only when the read counted none: those under a delegation that the feed shows are not listed here
    const empty = state === "ready" && !reviews.length && !delegated.length && !delegatedTotal;
    const failed = state === "error" && (said.kind === "failed" || said.kind === "refused");
    el.setAttribute("aria-label", dayRegionName(day, state === "error" && !failed ? "ready" : state, empty, size));
    if (state === "loading") el.setAttribute("aria-busy", "true"); else el.removeAttribute("aria-busy");
    head.set({ heading: title("Decisions agents took on ", day) });
    const key = state === "ready" ? "" : JSON.stringify([day, state, state === "error" ? said : null]);
    if (key !== told.key) told = { key, parts: !key ? [] : state === "loading" ? [loadingLine(WORDS.dayLoading)] : stateParts(said, retried.run) };
    /** @type {HTMLElement[]} */
    let wanted;
    if (key) wanted = told.parts;
    else if (empty) wanted = [h("div", { class: "wb-blk-tk-empty" }, h("p", { class: "wb-blk-t-small", text: WORDS.dayEmpty }))];
    else {
      wanted = [h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tk-lead", text: WORDS.dayLead })];
      if (reviews.length) wanted.push(daySection(WORDS.reviews, reviews, onOpenItem, lookOf));
      if (delegated.length) wanted.push(daySection(WORDS.delegated, delegated, onOpenItem, lookOf, pastTenNote(delegatedTotal)));
    }
    keepFocus(body, () => syncChildren(body, wanted));
  }
  return { el, set, grip };
}

/**
 * The card an item opens, as far as this block draws it: "Back to the day's decisions" on its own line, then UB-15's head (the kind, the agent who asked
 * with the project, the age, Close), then the resolved line, "decided by <agent> under delegation "<delegation>"", with Reopen, the refusal under it, the
 * withheld line in its place, or, once reopened, the reversal record's line. Escape returns to the list, as Back does.
 * @param {{ onBack: () => void, onClose: () => void, onReopen: () => void, agentHref: (agent: string) => string, lookOf?: import("./task-detail-parts.js").LookOf }} handlers
 */
export function createDecidedCard({ onBack, onClose, onReopen, agentHref, lookOf }) {
  const { el } = panel({ onEscape: () => onBack() });
  const back = backButton("", onBack);
  /** @type {HTMLElement} */ (back.children[1]).textContent = WORDS.backToDay;
  const close = closeButton(onClose);
  const id = h("div", { class: "wb-blk-tk-cd-id" });
  const head = h("div", { class: "pui-card-header wb-blk-tk-head" }, back, id);
  const body = h("div", { class: "pui-card-content wb-blk-tk-body" });
  const reopen = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-tk-reopen", type: "button", "data-key": "reopen" }, icon("undo", 16), WORDS.reopen);
  reopen.addEventListener("click", () => onReopen());
  const actions = h("div", { class: "wb-blk-tk-actions" });
  const inner = h("div", { class: "wb-blk-tk-cd-body" });
  /** The refusal under Reopen, kept while its words stay the same: a new alert node would be announced again on every set. */
  let refused = { text: "", note: /** @type {HTMLElement | null} */ (null) };
  body.append(inner);
  el.append(head, body);

  /**
   * @param {{ card: import("./task-detail-model.js").Decided, reopen: "offer" | "refused" | "withheld" | "reopened", refusal?: string }} model
   */
  function set({ card, reopen: status, refusal = "" }) {
    el.setAttribute("aria-label", decidedName(card));
    const giveBack = holdFocus(body);   // read before Reopen is given the key of the decision drawn
    const which = card.id ?? `${card.kind} ${card.title}`;   // a decided record's own words never change
    syncChildren(id, [
      h("span", { class: "pui-badge pui-soft pui-warn", text: kindLower(card.kind) }),
      h("span", { class: "wb-blk-tk-cd-who" }, avatar({ agent: card.asker, state: card.askerState, lookOf, small: false }),
        h("a", { class: "wb-blk-name-link", href: agentHref(card.asker), text: card.asker, "data-key": "asker" }),
        h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tk-cd-proj", title: card.project, text: `· ${card.project}` })),
      h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tk-cd-age", text: card.age }),
      close]);
    reopen.setAttribute("data-key", `reopen ${which}`);
    const resolved = h("div", { class: "wb-blk-tk-res", role: "status" },
      h("div", { class: "wb-blk-tk-res-top" }, h("span", { class: "pui-chip pui-success pui-soft wb-blk-tk-res-chip", text: resultChip(card) }),
        h("span", { class: "wb-blk-tk-res-title", title: card.title, text: card.title })),
      h("p", { class: "wb-blk-tk-res-by" }, "decided by ", avatar({ agent: card.agent, state: card.agentState, lookOf }),
        h("a", { class: "wb-blk-name-link", href: agentHref(card.agent), text: card.agent, "data-key": "decider" }), ` ${underDelegation(card.delegation)}`),
      status === "reopened" ? h("p", { class: "wb-blk-tk-reversal", text: reversalLine(card.kind) }) : null);
    if (status === "refused" && refusal) {
      if (refusal !== refused.text || !refused.note) refused = { text: refusal, note: errorNote(refusal) };
    } else refused = { text: "", note: null };
    if (status === "offer") syncChildren(actions, [reopen]);
    else if (status === "refused") syncChildren(actions, refused.note ? [reopen, refused.note] : [reopen]);
    else if (status === "withheld") syncChildren(actions, [withheldLine(WORDS.reopenWithheld)]);
    syncChildren(inner, status === "reopened" ? [resolved] : [resolved, actions]);
    giveBack();
  }
  return { el, set };
}
