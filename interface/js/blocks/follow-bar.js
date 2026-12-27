// @ts-check
// The follow bar (UB-07): one line under the top bar showing the tracked request: the request chip "#n" with its chevron (and previous and next beside it
// while two or more requests are open), the request's title (a link to its detail), "n of m steps done", up to three "now in <room>" chips and "+N more".
// The chip opens the steps menu: the library's dropdown holding a vertical timeline of every step, oldest first. The bar has no stop control and is hidden
// when no request is open. It moves no camera and opens no route itself: it calls its handlers. Every word that came from data is set as text.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { arrowNav } from "../frame/arrows.js";
import { syncChildren, keepFocus, holdFocus } from "./children.js";
import { bust } from "./bust.js";
import {
  stepState, agentState, countWords, chipName, roomsShown, roomWords, moreWords, menuWords, stepName, stepWhere, avatarName, firstFocus,
} from "./follow-bar-model.js";

let counter = 0;

/**
 * @typedef {import("../office/art/character/appearance.js").Appearance} Appearance
 * @typedef {{
 *   onPrevious: () => void, onNext: () => void, onRoom: (room: string) => void, onStep: (step: import("./follow-bar-model.js").Step, index: number) => void,
 *   requestHref: (id: number) => string, agentLook?: (agent: string) => Appearance | undefined, outsideClose?: boolean,
 * }} FollowBarHandlers
 */

/** A room chip: pressing it moves the camera to that room (through `onRoom`). @param {string} room @param {(room: string) => void} onRoom */
export function roomChip(room, onRoom) {
  const words = roomWords(room);
  const chip = h("button", { class: "pui-chip pui-soft pui-theme wb-blk-chip-btn", type: "button", title: words.text, "aria-label": words.name, "data-key": `room ${room}` }, h("span", { text: words.text }));
  chip.addEventListener("click", () => onRoom(room));
  return chip;
}

/** "+N more", a chip that is not a control. @param {number} more */
export function moreChip(more) {
  return h("span", { class: "pui-chip pui-soft pui-muted wb-blk-chip-static", text: moreWords(more) });
}

/**
 * The avatar of a step's agent, with its state mark (the agent now): the bust when the screen knows the look, else the empty art slot.
 * @param {import("./follow-bar-model.js").Step} step @param {((agent: string) => Appearance | undefined) | undefined} agentLook
 */
function avatar(step, agentLook) {
  const look = agentLook ? agentLook(step.agent) : undefined;
  const name = avatarName(step);
  return h("span", { class: "wb-blk-avatar", role: "img", "aria-label": name, title: name },
    look ? bust(look) : h("span", { class: "wb-blk-avatar-art" }), h("span", { class: `wb-blk-avatar-mark ${agentState(step.agentState).mark}`, "aria-hidden": "true" }));
}

/**
 * The inside of the steps menu: the count line and the timeline of every step, or the line that says there is none. Each step is the one control of its
 * row (the agent's name inside it is a span with the look of a name link, never a nested link).
 * @param {import("./follow-bar-model.js").TrackedRequest} request
 * @param {import("./follow-bar-model.js").Step[]} steps
 * @param {{ onStep: (step: import("./follow-bar-model.js").Step, index: number) => void, agentLook?: (agent: string) => Appearance | undefined }} handlers
 * @returns {HTMLElement[]}
 */
export function stepsContent(request, steps, { onStep, agentLook }) {
  const head = h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-steps-head", text: countWords(steps) });
  if (!steps.length) return [head, h("p", { class: "wb-blk-steps-empty wb-blk-t-muted", text: menuWords(request).empty })];
  const items = steps.map((step, index) => {
    const state = stepState(step.state);
    const link = h("a", { class: "wb-blk-step-text", href: "#", "aria-label": stepName(step), title: step.title, "data-key": `step ${step.id ?? step.title}` },
      h("strong", { class: "wb-blk-step-title", text: step.title }),
      h("span", { class: "wb-blk-step-sub" }, avatar(step, agentLook),
        h("span", { class: "wb-blk-row-title" }, h("span", { class: "wb-blk-name-link", text: step.agent }), stepWhere(step))));
    link.addEventListener("click", (/** @type {{ preventDefault: () => void }} */ event) => { event.preventDefault(); onStep(step, index); });
    return h("li", { class: "pui-checkpoint wb-blk-step" }, h("span", { class: `pui-checkpoint-icon ${state.cls}`, "aria-hidden": "true" }, icon(state.icon, 12)), link);
  });
  return [head, h("ol", { class: "pui-timeline wb-blk-steps" }, ...items)];
}

/**
 * The steps menu drawn alone (the parts board): the dropdown box with its content, in the flow.
 * @param {import("./follow-bar-model.js").TrackedRequest} request
 * @param {import("./follow-bar-model.js").Step[]} steps
 * @param {{ onStep: (step: import("./follow-bar-model.js").Step, index: number) => void, agentLook?: (agent: string) => Appearance | undefined }} handlers
 */
export function stepsMenu(request, steps, handlers) {
  return h("div", { class: "pui-dropdown wb-blk-steps-menu", role: "region", "aria-label": menuWords(request).name }, ...stepsContent(request, steps, handlers));
}

/**
 * @param {FollowBarHandlers} handlers
 */
export function createFollowBar({ onPrevious, onNext, onRoom, onStep, requestHref, agentLook, outsideClose }) {
  counter += 1;
  const menuId = `wb-blk-steps-${counter}`;
  /** @type {import("./follow-bar-model.js").FollowModel} */
  let model = { request: null, open: 0, steps: [], now: [] };
  let opened = false;

  // made once: a re-render never takes the focused chip, title or arrow out of the page
  const previous = h("button", { class: "pui-btn pui-surface pui-outline wb-blk-req-step", type: "button", "aria-label": "Previous request", title: "Previous request", "data-key": "previous" }, icon("chevron-left", 12));
  const next = h("button", { class: "pui-btn pui-surface pui-outline wb-blk-req-step", type: "button", "aria-label": "Next request", title: "Next request", "data-key": "next" }, icon("chevron-right", 12));
  // a disclosure (aria-expanded and aria-controls), not a menu button: the steps menu is a region of links, so the chip carries no aria-haspopup
  const chip = h("button", { class: "pui-btn pui-surface pui-outline wb-blk-req-chip", type: "button", "aria-expanded": "false", "aria-controls": menuId, title: "Show the steps", "data-key": "steps" });
  // the chip always lives in the select, previous and next hidden while one request is open: a change of the count never moves the chip
  const select = h("span", { class: "wb-blk-req-select" }, previous, chip, next);
  const title = h("a", { class: "wb-blk-follow-title", href: "#" });
  const count = h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-follow-count" });
  const bar = h("section", { class: "pui-card wb-blk-follow", role: "region", "aria-label": "Follow bar" });
  const menu = h("div", { class: "pui-dropdown wb-blk-steps-menu", role: "region", id: menuId, hidden: true });
  const el = h("div", { class: "wb-blk wb-blk-follow-host", hidden: true }, bar, menu);

  const stepLinks = () => /** @type {HTMLElement[]} */ ([...menu.querySelectorAll(".wb-blk-step-text")]);

  /** Fill the menu from the model; the focus inside it stays at the same place. */
  function drawMenu() {
    const request = model.request;
    if (!request) { menu.replaceChildren(); return; }
    menu.setAttribute("aria-label", menuWords(request).name);
    keepFocus(menu, () => menu.replaceChildren(...stepsContent(request, model.steps, { onStep: pressStep, agentLook })));
  }

  /** @param {boolean} [focusStep] put the focus on the first running step (else the first step); false for a still picture */
  function open(focusStep = true) {
    if (!model.request) return;
    opened = true;
    chip.setAttribute("aria-expanded", "true");
    menu.hidden = false;
    const at = firstFocus(model.steps);
    if (focusStep && at >= 0) stepLinks()[at].focus({ preventScroll: true });
  }

  /** @param {boolean} [giveFocus] put the focus back on the chip */
  function close(giveFocus = false) {
    opened = false;
    chip.setAttribute("aria-expanded", "false");
    menu.hidden = true;
    if (giveFocus) chip.focus();
  }

  /** @param {import("./follow-bar-model.js").Step} step @param {number} index */
  function pressStep(step, index) {
    onStep(step, index);
    close(true);
  }

  chip.addEventListener("click", () => { if (opened) close(false); else open(); });
  previous.addEventListener("click", () => onPrevious());
  next.addEventListener("click", () => onNext());
  arrowNav(menu, ".wb-blk-step-text");
  el.addEventListener("keydown", (/** @type {{ key: string, stopPropagation: () => void }} */ event) => {
    if (event.key !== "Escape" || !opened) return;   // with the menu closed, Escape goes on to the page (it ends an agent follow)
    event.stopPropagation();
    close(true);
  });
  // a press outside the bar and its menu closes the menu; a still picture (the gallery's cells drawn open) passes `outsideClose: false`. `destroy` removes
  // the listener, so that a screen that makes the bar again does not keep the old one alive
  const listening = new AbortController();
  if (outsideClose !== false) document.addEventListener("click", (event) => {
    if (opened && !el.contains(/** @type {Node | null} */ (event.target))) close(false);
  }, { signal: listening.signal });

  /**
   * @param {import("./follow-bar-model.js").FollowModel} nextModel
   */
  function set(nextModel) {
    model = nextModel;
    const request = model.request;
    if (!request) {
      if (opened) close(false);
      el.hidden = true;
      return;
    }
    el.hidden = false;
    const giveBack = holdFocus(bar);   // read before the title link is given the key of the request drawn
    chip.setAttribute("aria-label", chipName(request, model.open, model.steps.length));
    chip.replaceChildren(`#${request.id}`, icon("chevron-down", 12));
    const href = requestHref(request.id);
    if (!href.startsWith("#")) throw new Error("a link on this page is a hash link");   // the rule h() keeps for every other link
    title.setAttribute("href", href);
    title.setAttribute("title", request.title);
    title.setAttribute("data-key", `request ${request.id}`);   // the same link serves every request
    title.textContent = request.title;
    count.textContent = countWords(model.steps);
    const several = model.open >= 2;
    previous.hidden = !several;
    next.hidden = !several;
    const shown = roomsShown(model.now);
    // the select, the title and the count stay in place; the room chips are drawn again, and a focused one is found by its room
    syncChildren(bar, [select, title, count]);
    bar.append(...shown.rooms.map((room) => roomChip(room, onRoom)), ...(shown.more ? [moreChip(shown.more)] : []));
    giveBack();
    drawMenu();
  }

  return { el, set, open, close: () => close(false), isOpen: () => opened, chip, select, destroy: () => listening.abort() };
}
