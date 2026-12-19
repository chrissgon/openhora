// The toasts' section of the blocks' gallery (UB-06): every state the board draws, built once as a function and drawn for the dark column and again for
// the light one. The world is a ground stand-in of the board's 868 px world area (the building's exported picture is not in the repository), with the
// floating world group (UB-03) in its column and, where the board opens one, the 380 px drawer stand-in left of the column. Fictional data only.

import { h } from "../js/dom.js";
import { createToasts, decisionToast, moreToast } from "../js/blocks/toasts.js";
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
const HANDLERS = { onAnswer: none, onClose: none, agentHref: (agent, project) => `#/p/${project}/agent/${agent}`, agentLook: (agent) => LOOKS[agent] };

/** One state: a figure with its caption and the block inside an element of class wb-blk (the markup of gallery.js's cells). */
function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: caption }));
}

/** The board's world area: `count` toasts in the stack, the world group in its column, and with `drawer` the 380 px drawer stand-in and the stack beside it. */
function world(count, { drawer = false, tall = "" } = {}) {
  const stack = createToasts(HANDLERS);
  stack.set({ items: TOAST_ITEMS.slice(0, count), closed: [], shifted: drawer });
  const controls = createWorldControls({ onZoomOut: none, onZoomIn: none, onFit: none, onEdit: none });
  controls.set({ canEdit: true });
  return h("div", { class: tall ? `wb-gal-tworld ${tall}` : "wb-gal-tworld" }, drawer ? h("div", { class: "wb-gal-wdrawer", text: "drawer, 380 px" }) : null, stack.el, controls.el);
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
  );
}
