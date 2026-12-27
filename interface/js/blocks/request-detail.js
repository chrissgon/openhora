// @ts-check
// The request detail (UB-16, SCREEN-8, the request's half): one request with its steps, in the same drawer and head as the task detail. The head holds
// the title whole ("#12 · Add the pricing page") and the state badge with "2 of 5 steps done · now in Engineering"; the body holds "Steps" with its
// count and one row for each task (a link that opens the task's detail), then the link "Decisions of this request" with the count waiting for you and
// "Messages between agents". The links are hash links the screen gives; the arrow keys move through the steps.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { arrowNav } from "../frame/arrows.js";
import { syncChildren, keepFocus } from "./children.js";
import { panel, createHead, title, stateBadge, section, errorNote, absentNote, waitsNote, avatar } from "./task-detail-parts.js";
import { WORDS, requestRegionName, requestTitle, progressLine, stepsName, stepName, stepWordClass, waitingName } from "./task-detail-model.js";

/**
 * The steps as one list of links: the step's number (a check mark once done), the task's title whole, and under it the agent (the avatar with its state
 * mark, the name) and the task's state word.
 * @param {import("./task-detail-model.js").Request} request
 * @param {(taskId: string) => string} stepHref
 * @param {import("./task-detail-parts.js").LookOf} [lookOf]
 */
export function stepList(request, stepHref, lookOf) {
  const list = h("ol", { class: "pui-list pui-hoverable wb-blk-tk-steps", "aria-label": stepsName(request) }, ...(request.steps || []).map((step) => {
    const done = step.state === "done";
    const row = h("a", { class: "wb-blk-tk-step wb-blk-inset-focus", href: stepHref(step.taskId), "aria-label": stepName(step), title: step.title },
      h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tk-step-n" }, done ? icon("check", 12) : String(step.n)),
      h("span", { class: "wb-blk-tk-step-t", text: step.title }),
      h("span", { class: "wb-blk-tk-step-m" },
        avatar({ agent: step.agent, state: step.agentState, lookOf }),
        h("span", { class: "wb-blk-t-name wb-blk-name-link", text: step.agent }),
        h("span", { class: `wb-blk-t-small ${stepWordClass(step.state)}`, text: step.state })));
    return h("li", { class: "pui-list-item" }, row);
  }));
  arrowNav(list, ".wb-blk-tk-step");
  return list;
}

/**
 * The two links of a request: its decisions, with the count waiting for you, and the chain of its messages between agents.
 * @param {number} waiting @param {string} decisionsHref @param {string} messagesHref
 */
export function requestLinks(waiting, decisionsHref, messagesHref) {
  const count = waiting > 0 ? h("span", { class: "pui-badge pui-soft pui-warn pui-rounded-full", "aria-label": waitingName(waiting), text: String(waiting) }) : null;
  return h("div", { class: "wb-blk-tk-links" },
    h("a", { class: "pui-btn pui-link pui-theme wb-blk-tk-link", href: decisionsHref }, icon("inbox", 16), h("span", { text: WORDS.decisionsLink }), count),
    h("a", { class: "pui-btn pui-link pui-theme wb-blk-tk-link", href: messagesHref }, icon("message-square", 16), h("span", { text: WORDS.messagesLink })));
}

/** The head's state line: the badge and the progress; under it, what the person chose for the request, when something was. @param {import("./task-detail-model.js").Request} request */
export function requestState(request) {
  const line = h("div", { class: "wb-blk-tk-state" }, stateBadge(request.state || ""), h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tk-prog", text: progressLine(request) }));
  if (!request.chosen) return line;
  return h("div", { class: "wb-blk-tk-stack" }, line, h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tk-chosen", text: request.chosen }));
}

/**
 * @param {{ onClose: () => void, onBack?: () => void, stepHref: (taskId: string) => string, decisionsHref: string, messagesHref: string,
 *   lookOf?: import("./task-detail-parts.js").LookOf, onGrip?: () => void, size?: string | null }} handlers
 */
export function createRequestDetail({ onClose, onBack = () => {}, stepHref, decisionsHref, messagesHref, lookOf, onGrip, size = null }) {
  let hasBack = false;
  const { el, grip } = panel({ size, onGrip, onEscape: () => (hasBack ? onBack() : onClose()) });
  const head = createHead(onClose, onBack);
  const body = h("div", { class: "pui-card-content wb-blk-tk-body" });
  el.append(head.el, body);

  /**
   * @param {{ state: "ready" | "error" | "absent" | "not-accepted", request: import("./task-detail-model.js").Request, back?: string | null, note?: string | null }} model
   */
  function set({ state, request, back = null, note = null }) {
    hasBack = Boolean(back);
    el.setAttribute("aria-label", requestRegionName(state, request));
    const named = state === "ready";
    head.set({ heading: title(named ? requestTitle(request) : `Request #${request.number}`), opener: back, state: named ? requestState(request) : null });
    const wanted = named
      ? [section(WORDS.steps, (request.steps || []).length, stepList(request, stepHref, lookOf)),
        h("section", { class: "wb-blk-tk-sect", "aria-label": "Links" }, requestLinks(request.waiting || 0, decisionsHref, messagesHref))]
      : [state === "not-accepted" ? waitsNote(note) : state === "absent" ? absentNote(`There is no request #${request.number} in this project.`) : errorNote(WORDS.readFailed)];
    keepFocus(body, () => syncChildren(body, wanted));
  }
  return { el, set, grip };
}
