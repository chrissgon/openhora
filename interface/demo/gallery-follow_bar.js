// The follow bar's section of the blocks' gallery (UB-07): its fictional data and its states, each built once and drawn for the dark column and again
// for the light one. Every name here is made up; the page loads this module and nothing that reaches the network.

import { h } from "../js/dom.js";
import { createFollowBar, roomChip, moreChip, stepsMenu } from "../js/blocks/follow-bar.js";
import { LOOKS } from "./gallery-data.js";

export const REQUEST = { id: 12, title: "Add the pricing page" };
export const LONG_TITLE = "Add the pricing page with three plans, a comparison table and the yearly discount for teams";
export const LONG_ROOM = "the Customer Success and Documentation room";
export const LONG_STEP = "Build the pricing page with the comparison table, the yearly discount and the team plan";

/** The five steps of request 12, oldest first: each with its state and its agent's state now. */
export const STEPS = [
  { title: "Write the pricing copy", agent: "Bruno", room: "Marketing", state: "done", agentState: "waiting" },
  { title: "Design the pricing cards", agent: "Clara", room: "Design", state: "done", agentState: "idle" },
  { title: "Build the pricing page", agent: "Ada", room: "Engineering", state: "running", agentState: "working" },
  { title: "Post the pricing launch on Telegram", agent: "Bruno", room: "Marketing", state: "waiting", agentState: "waiting" },
  { title: "Check the live page", agent: "Ada", room: "Engineering", state: "ready", agentState: "working" },
];
export const FAILED_STEP = { title: "Send the launch mail", agent: "Bruno", room: "Marketing", state: "failed", agentState: "waiting" };

/** Request 12 among two open requests: seven steps, three done, and five rooms at work (three chips, then "+2 more"). */
export const SEVERAL_STEPS = [
  ...STEPS.slice(0, 2),
  { title: "Draft the plan comparison", agent: "Clara", room: "Design", state: "done", agentState: "idle" },
  { title: "Build the pricing page", agent: "Ada", room: "Engineering", state: "running", agentState: "working" },
  { title: "Write the launch post", agent: "Bruno", room: "Marketing", state: "running", agentState: "working" },
  { title: "Draw the plan icons", agent: "Clara", room: "Design", state: "running", agentState: "working" },
  { title: "Check the live page", agent: "Ada", room: "Engineering", state: "ready", agentState: "working" },
];
export const SEVERAL_ROOMS = ["Engineering", "Marketing", "Design", "Support", "Finance"];

const none = () => {};

/** One state: a figure with its caption and the block inside an element of class wb-blk. */
function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: caption }));
}

/** A follow bar with the gallery's data and the changes a state asks for; `opened` draws its steps menu open (a still picture: no step takes the focus). */
function followBar(changes = {}, opened = false) {
  const bar = createFollowBar({ onPrevious: none, onNext: none, onRoom: none, onStep: none, requestHref: () => "#", agentLook: (agent) => LOOKS[agent.toLowerCase()], outsideClose: false });
  bar.set({ request: REQUEST, open: 1, steps: STEPS, now: ["Engineering"], ...changes });
  if (opened) bar.open(false);
  return bar;
}

/** The world stand-in of the boards (868 px wide, the narrowest computer layout between the gutters), its top bar stand-in, and the bar under it. */
function world(bar, tall = false) {
  return h("div", { class: tall ? "wb-gal-fb-world wb-gal-fb-tall" : "wb-gal-fb-world" },
    h("div", { class: "wb-blk-panel wb-gal-fb-top", text: "top bar (stand-in)" }),
    h("div", { class: "wb-gal-fb-follow" }, bar.el));
}

/** Mark a part with the still focus ring of a picture. */
function focusOn(node) {
  node.classList.add("is-focus");
}

function barStates(col) {
  const roomFocus = followBar({ now: ["Engineering", "Design"] });
  focusOn(roomFocus.el.querySelector(".wb-blk-chip-btn"));
  const titleFocus = followBar();
  focusOn(titleFocus.el.querySelector(".wb-blk-follow-title"));
  col.append(
    cell("ub-07/default", "Default: one open request, one running step", world(followBar())),
    cell("ub-07/several", "Two requests open (previous and next), three running steps and \"+2 more\"",
      world(followBar({ open: 2, steps: SEVERAL_STEPS, now: SEVERAL_ROOMS }))),
    cell("ub-07/long", "A long title and a long room name, each cut with an ellipsis and whole in its tooltip",
      world(followBar({ request: { id: REQUEST.id, title: LONG_TITLE }, now: [LONG_ROOM] }))),
    cell("ub-07/focus-room", "Focus-visible on a room chip", world(roomFocus)),
    cell("ub-07/focus-title", "Focus-visible on the title", world(titleFocus)),
  );
}

function menuStates(col) {
  const stepFocus = followBar({}, true);
  focusOn(stepFocus.el.querySelectorAll(".wb-blk-step-text")[2]);
  const longSteps = STEPS.map((step, i) => (i === 2 ? { ...step, title: LONG_STEP } : step));
  col.append(
    cell("ub-07/menu-open", "Open: the chevron on \"#12\" opens the steps menu under the chip, every step of the request in order with its state, its agent and its room",
      world(followBar({}, true))),
    cell("ub-07/menu-failed", "With a failed step: it keeps its place, in the error soft style with the circle-x icon, and \"failed\" is in its accessible name (rule 43)",
      world(followBar({ steps: [...STEPS, FAILED_STEP] }, true), true)),
    cell("ub-07/menu-focus-step", "Focus-visible on a step: Up and Down move through the steps, Enter opens it, Escape closes the menu and the focus returns to \"#12\"", world(stepFocus)),
    cell("ub-07/menu-long-step", "A long step title: wraps onto the next line", world(followBar({ steps: longSteps }, true), true)),
    cell("ub-07/menu-empty", "No steps yet: the request is planned but has no step", world(followBar({ steps: [], now: [] }, true))),
  );
}

function partStates(col) {
  const one = followBar();
  const several = followBar({ open: 2, steps: SEVERAL_STEPS, now: SEVERAL_ROOMS });
  col.append(
    cell("ub-07/part-chip", "Request chip, one request open (the chevron opens the steps)", h("div", { class: "wb-gal-w300" }, one.chip)),
    cell("ub-07/part-chip-steps", "Request chip with previous and next", h("div", { class: "wb-gal-w300" }, several.select)),
    cell("ub-07/part-room", "Room chip", h("div", { class: "wb-gal-w300" }, roomChip("Engineering", none))),
    cell("ub-07/part-more", "\"+N more\"", h("div", { class: "wb-gal-w300" }, moreChip(2))),
    cell("ub-07/part-menu", "Steps menu", h("div", { class: "wb-gal-w380" }, stepsMenu(REQUEST, STEPS, { onStep: none, agentLook: (agent) => LOOKS[agent.toLowerCase()] }))),
  );
}

/** The follow bar's states, in the boards' order: the bar, the steps menu, the parts alone. */
export function ub07(col) {
  barStates(col);
  menuStates(col);
  partStates(col);
}
