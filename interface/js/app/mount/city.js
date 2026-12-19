// @ts-check
// The mount of SCREEN-2, the city (`#/`, `#/city`, and the base of `#/inbox`). C-1 owns this file from wave 4 on, with the city's own model
// (`models/city.js`); until then it is the stub the shell (B-1) left. It draws the city screen with the chrome the shell gives (`ctx.chrome`), the state
// the shell worked out from the reads (`ctx.service`: loading, empty, unreachable, ready) and one building per project of the list, named as the list
// names it. It reads nothing of its own: the agents and the waiting signal of each building, and the start line of the empty state, are C-1's.

import { h } from "../../dom.js";
import { createScreen } from "../../screens/city_view.js";
import { buildingHash } from "../routes.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../../screens/city_view.js").CityState} CityState
 * @typedef {import("../../screens/city_view.js").CityModel} CityModel
 */

/** The city's state for the shell's: the city has no not-accepted and no unknown-project state, so both draw it ready. @param {MountContext} ctx @returns {CityState} */
function stateOf(ctx) {
  const state = ctx.service.state;
  return state === "loading" || state === "empty" || state === "unreachable" ? state : "ready";
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  const handlers = { ...first.handlers, onOpen: (/** @type {string} */ id) => ctx.go(buildingHash(id)), onRetry: () => ctx.reload() };
  const screen = createScreen({ layout: first.layout, backdrop: () => h("div"), handlers, agentLook: first.agentLook });

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    const chrome = next.chrome;
    /** @type {CityModel} */
    const model = {
      state: stateOf(next), projects: next.projects.map((p) => ({ id: p.id, name: p.name || p.id })), address: next.address,
      top: chrome.top, list: chrome.list, toasts: chrome.toasts, controls: chrome.controls, panel: next.panel, phone: chrome.phone,
    };
    screen.set(model);
  }

  return { el: screen.el, frame: screen.frame, update, dispose() {} };
}
