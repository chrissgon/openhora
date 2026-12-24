// The toasts' section of the blocks' gallery (UB-06): every state the board draws, built once as a function and drawn for the dark column and again for
// the light one. The world is a ground stand-in of the board's 868 px world area (the building's exported picture is not in the repository), with the
// floating world group (UB-03) in its column and, where the board opens one, the 380 px drawer stand-in left of the column. Fictional data only.

import { h } from "../js/dom.js";
import { createToasts, decisionToast, moreToast, terminalToast } from "../js/blocks/toasts.js";
import { createWorldControls } from "../js/blocks/world-controls.js";
import { LOOKS } from "./gallery-data.js";

// The decisions of the board, in the order they opened: Bruno, Ada and Clara are the three toasts shown; the last two are the "+2 more waiting".
export const TOAST_ITEMS = [
  { id: 41, project: "northwind-site", projectName: "Northwind site", kind: "effect", agent: "bruno", createdAt: "2026-12-17T11:50:00Z" },
  { id: 42, project: "harbor-app", projectName: "Harbor app", kind: "review", agent: "ada", createdAt: "2026-12-17T11:52:00Z" },
  { id: 43, project: "atlas-docs", projectName: "Atlas docs", kind: "plan", agent: "clara", createdAt: "2026-12-17T11:54:00Z" },
  { id: 44, project: "harbor-app", projectName: "Harbor app", kind: "question", agent: "clara", createdAt: "2026-12-17T11:56:00Z" },
  { id: 45, project: "atlas-docs", projectName: "Atlas docs", kind: "review", agent: "ada", createdAt: "2026-12-17T11:58:00Z" },
];

const none = () => {};
const HANDLERS = { onAnswer: none, onClose: none, agentHref: (agent, project) => `#/p/${project}/agent/${agent}`, agentLook: (agent) => LOOKS[agent], onCloseNotice: none, onRetry: none };

/** The command the service gives with its 412 (its `next`): long on purpose, so that the toast shows it wrapped onto lines and never scrolled sideways. */
const ACCEPT = "python3 /home/demo/openhora/runtime/cli.py accept-config --project /home/demo/northwind-site --sha256 bf7be128c7d4dc05da04c62f93c864bf00620d58d53613b228ba8085440cf858";
/** The terminal toast's two notices (a notice about the whole service or project, with its action outside the page). */
export const NOT_ACCEPTED = { key: `not-accepted\nnorthwind-site\n${ACCEPT}`, kind: "not-accepted", command: ACCEPT };
export const UNREACHABLE = { key: "unreachable", kind: "unreachable", address: null, retry: true };

/** One state: a figure with its caption and the block inside an element of class wb-blk (the markup of gallery.js's cells). */
function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: caption }));
}

/** The board's world area: `count` toasts in the stack, the world group in its column, and with `drawer` the 380 px drawer stand-in and the stack beside it. */
function world(count, { drawer = false, tall = "", notice = null, handlers = HANDLERS } = {}) {
  const stack = createToasts(handlers);
  stack.set({ items: TOAST_ITEMS.slice(0, count), closed: [], shifted: drawer, notice });
  const controls = createWorldControls({ onZoomOut: none, onZoomIn: none, onFit: none, onEdit: none });
  controls.set({ canEdit: true });
  return h("div", { class: tall ? `wb-gal-tworld ${tall}` : "wb-gal-tworld" }, drawer ? h("div", { class: "wb-gal-wdrawer", text: "drawer, 380 px" }) : null, stack.el, controls.el);
}

/** The not-accepted toast with Copy pressed: the clipboard takes the text and the timer never ends, so the Copied state stays drawn. */
function copied() {
  const wrap = world(0, { notice: NOT_ACCEPTED, tall: "is-h500", handlers: { ...HANDLERS, copy: async () => true, later: none } });
  const button = wrap.querySelector(".wb-blk-toast-term .pui-theme");
  if (button) button.click();
  return wrap;
}

export function ub06(col) {
  col.append(
    cell("ub-06/one", "One toast, 16 px left of the floating world group's column, its bottom edge level with the group's", world(1)),
    cell("ub-06/three", "Three toasts", world(3)),
    cell("ub-06/more", "Three toasts and \"+2 more waiting\"", world(5, { tall: "is-h500" })),
    cell("ub-06/drawer", "A 380 px drawer open: the stack 16 px left of it, the group staying in its column", world(3, { drawer: true, tall: "is-h540" })),
    cell("ub-06/motion", "With motion: rises 8 px and fades in. Reduced motion: appears in place, no movement.", world(1)),
    cell("ub-06/part-toast", "Decision toast", h("div", { class: "wb-gal-w380" }, decisionToast(TOAST_ITEMS[0], HANDLERS))),
    cell("ub-06/part-more", "\"+N more waiting\"", h("div", { class: "wb-gal-w380" }, moreToast(2, () => TOAST_ITEMS[3], HANDLERS).el)),
    cell("ub-06/terminal-accept", "Not accepted: the terminal toast alone, the title, the sentence, Dismiss and Copy", world(0, { notice: NOT_ACCEPTED, tall: "is-h500" })),
    cell("ub-06/terminal-unreachable", "The service unreachable: the title, the sentence, Dismiss and Try again", world(0, { notice: UNREACHABLE })),
    cell("ub-06/terminal-stack", "The terminal toast in the corner with two decision toasts and “+1 more waiting” above it: it takes one of the three places", world(3, { notice: NOT_ACCEPTED, tall: "is-h500" })),
    cell("ub-06/terminal-drawer", "A 380 px drawer open: the terminal toast 16 px left of it, never over it", world(0, { drawer: true, notice: NOT_ACCEPTED, tall: "is-h540" })),
    cell("ub-06/terminal-copied", "Copy pressed: “Copied” with the check for 2 seconds", copied()),
    cell("ub-06/part-terminal", "Terminal toast", h("div", { class: "wb-gal-w380" }, terminalToast(NOT_ACCEPTED, HANDLERS))),
  );
}
