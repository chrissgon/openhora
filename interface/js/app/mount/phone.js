// @ts-check
// The mount of SCREEN-26, the phone layout (every building route at 899 px wide or less, D-13). It draws the phone layout with the chrome the shell gives
// (`ctx.chrome`) over the building in the phone's camera (`js/app/world.js`, D-12), and the shell's notice for the service's state (`models/phone.js`, the
// plan's section 3.5): the service unreachable names the address the page was opened on, a project not accepted gives the accept command to copy.
// The view open over the column (the list drawer, the projects under the name, every meter in the sheet) is kept here across draws, so that a reload
// never closes it; a move to another route (a row of the list, a project chosen, a meter's link) closes it. A meter's row links to the control room's
// Costs tab. The world's handlers are the building's (a room's board or panel, an agent's drawer). The mount sends no write.

import { createBuildingWorld } from "../../screens/building_view.js";
import { createScreen } from "../../screens/phone_layout.js";
import { agentLook } from "../world.js";
import { paintPlan } from "../dress.js";
import { controlHash } from "../routes.js";
import { phoneOf } from "../models/phone.js";
import { browserClock, createProjectReads, entryOf, settingOf, worldHandlers } from "./building.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../../screens/phone_layout.js").View} View
 * @typedef {import("../../screens/frame.js").Layout} Layout
 */

/** The route as the page names it, for telling a move to another route from a draw of the same one. @param {MountContext} ctx */
const routeKey = (ctx) => JSON.stringify(ctx.route);

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  /** @type {View} */
  let view = "default";
  let at = routeKey(first);
  const handlers = worldHandlers(() => ctx);
  /** @type {ReturnType<typeof createBuildingWorld> | null} */
  let world = null;
  const backdrop = (/** @type {Layout} */ layout) => {
    world = createBuildingWorld({ layout, paint: paintPlan, handlers });
    return world.el;
  };
  const screen = createScreen({
    layout: "phone", backdrop, agentLook: first.agentLook || agentLook,
    handlers: {
      ...first.handlers,
      onView: (next) => { view = next; },
      meterHref: () => (ctx.route.project ? controlHash(ctx.route.project, "costs") : "#"),
    },
  });
  const held = createProjectReads();
  /** @type {string | null} */
  let drawnModel = null;
  /** @type {string | null} */
  let drawnWorld = null;
  /** @type {string | null} */
  let drawnNotice = null;

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    const key = routeKey(next);
    if (key !== at) { at = key; view = "default"; }
    held.hold(next);
    const made = phoneOf({
      entry: entryOf(next), reads: held.answers(next), service: next.service, address: next.address, setting: settingOf(next), view,
      chrome: next.chrome, panel: next.panel, seasons: next.prefs.values().seasons !== false, fallbackClock: browserClock(),
    });
    const worldKey = JSON.stringify(made.world);
    if (world && worldKey !== drawnWorld) {
      drawnWorld = worldKey;
      if (made.world) world.set(made.world);
      else world.el.replaceChildren();     // no world read for this route: none drawn, never another project's
    }
    const modelKey = JSON.stringify(made.model);
    if (modelKey !== drawnModel) { drawnModel = modelKey; screen.set(made.model); }
    const noticeKey = JSON.stringify(made.notice);
    if (screen.frame && noticeKey !== drawnNotice) { drawnNotice = noticeKey; screen.frame.shell.setNotice(made.notice); }
    // a view whose host came late, or returned from away, starts its loops again
    if (world) world.wake();
  }

  // disposed, the frame's listeners leave the document with it (the page builds a new frame per base)
  return { el: screen.el, frame: screen.frame, update, dispose() { held.release(); if (screen.frame) screen.frame.destroy(); } };
}
