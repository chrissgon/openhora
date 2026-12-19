// @ts-check
// The mount of SCREEN-3, the building on a computer (`#/p/<id>` and the base of every overlay of a project; the editor's route draws it until the layout
// read lands, G-27). C-1 owns this file from wave 4 on, with the building's model (`models/building.js`) and its world (`js/app/world.js`, B-2); until
// then it is the stub the shell (B-1) left. It draws the building screen with the chrome the shell gives (`ctx.chrome`) and the building's state the
// shell worked out from the reads (`ctx.service`, the plan's section 3.5: loading, the service unreachable, not accepted with the accept command, an
// unknown project, ready), over a plain world: the rooms and the figures are C-1's.

import { h } from "../../dom.js";
import { createScreen } from "../../screens/building_view.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../../screens/building_view.js").BuildingState} BuildingState
 * @typedef {import("../../screens/building_view.js").BuildingModel} BuildingModel
 */

/** The building's state for the shell's: the building has no `empty` of the service's kind (its own empty is a world with no area agent, C-1's). @param {MountContext} ctx @returns {BuildingState} */
function stateOf(ctx) {
  const state = ctx.service.state;
  return state === "empty" ? "ready" : state;
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  const handlers = { ...first.handlers, onRetry: () => ctx.reload() };
  const screen = createScreen({ layout: "desk", backdrop: () => h("div"), handlers, agentLook: first.agentLook });

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    const chrome = next.chrome;
    const state = stateOf(next);
    /** @type {BuildingModel} */
    const model = {
      top: chrome.top, list: chrome.list, follow: chrome.follow, rail: chrome.rail, toasts: chrome.toasts, controls: chrome.controls, panel: next.panel,
      phone: chrome.phone, state, command: next.service.command || "",
    };
    screen.set(model);
  }

  return { el: screen.el, frame: screen.frame, update, dispose() {} };
}
