// @ts-check
// The mount of SCREEN-26, the phone layout (every building route at 899 px wide or less, D-13). It draws the phone layout with the chrome the shell gives
// (`ctx.chrome`) over the building in the phone's camera (`js/app/world.js`, D-12), and the column dimmed for the service's state (`models/phone.js`, the
// plan's section 3.5); the notice itself, the terminal toast, is the toasts block's (`ctx.chrome.toasts.notice`).
// The view open over the column (the list drawer, the projects under the name, every meter in the sheet) is kept here across draws, so that a reload
// never closes it; a move to another route (a row of the list, a project chosen, a meter's link) closes it. A meter's row links to the control room's
// Costs tab. The world's handlers are the building's (a room's board or panel, an agent's drawer). The mount sends no write.

import { createBuildingWorld } from "../../screens/building_view.js";
import { modalOpen } from "../../blocks/world-input.js";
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
      phone: { ...(first.handlers && first.handlers.phone), onZoomIn: () => world?.zoomBy(1), onZoomOut: () => world?.zoomBy(-1), onFit: () => world?.fit(),
        onSheetPosition: (/** @type {"collapsed" | "half" | "full"} */ p) => { world?.reframe(); first.handlers?.phone?.onSheetPosition?.(p); } },
      follow: { ...(first.handlers && first.handlers.follow), onRoom: (/** @type {string} */ room) => { world?.showRoom(room); },
        onStep: (/** @type {{ room: string }} */ step) => { world?.showRoom(step.room); } },
    },
  });
  // `world` is set by the backdrop inside createScreen, which the type-checker does not see
  const made0 = /** @type {ReturnType<typeof createBuildingWorld> | null} */ (/** @type {unknown} */ (world));
  if (made0) made0.setMeasure(() => (screen.frame && screen.frame.measure ? screen.frame.measure(made0.el) : null));
  if (first.from === "city" && made0) made0.moveIn();
  const held = createProjectReads();
  /** @type {string | null} */
  let drawnModel = null;
  /** @type {string | null} */
  let drawnWorld = null;
  /** @type {boolean | null} */
  let drawnDim = null;

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    const key = routeKey(next);
    if (key !== at) { at = key; view = "default"; }
    held.hold(next);
    const made = phoneOf({
      entry: entryOf(next), reads: held.answers(next), service: next.service, setting: settingOf(next), view,
      chrome: next.chrome, panel: next.panel, seasons: next.prefs.values().seasons !== false, daylight: next.prefs.values().daylight, fallbackClock: browserClock(),
    });
    const worldKey = JSON.stringify(made.world);
    if (world && worldKey !== drawnWorld) {
      drawnWorld = worldKey;
      if (made.world) world.set(made.world);
      else world.clear();     // no world read for this route: none drawn, never another project's; the camera's layer stays attached (review B1)
    }
    const modelKey = JSON.stringify(made.model);
    if (modelKey !== drawnModel) { drawnModel = modelKey; screen.set(made.model); }
    if (screen.frame && made.dim !== drawnDim) { drawnDim = made.dim; screen.frame.shell.setDim(made.dim); }
    if (world) { world.select(next.route.name === "agent" ? next.route.agent || null : null); world.reframe(); }
    // a view whose host came late, or returned from away, starts its loops again
    if (world) world.wake();
  }

  // disposed, the frame's listeners leave the document with it (the page builds a new frame per base)
  return {
    el: screen.el, frame: screen.frame, update,
    dispose() { if (world) world.dispose(); held.release(); if (screen.frame) screen.frame.destroy(); },
    pulse: () => { if (world) world.pulse(); },
    layers: () => (world && world.following() !== null ? [{ kind: "follow" }] : []),
    escape: (/** @type {{ step: string }} */ step) => (step.step === "follow" && world ? world.unfollow() : false),
    camera: {
      follow: (/** @type {string} */ agent) => world?.follow(agent),
      // F follows the agent whose drawer is open (REQ-8, not Habblaud's); every other key is keyAction's
      key: (/** @type {any} */ e, /** @type {unknown} */ target) => {
        const t = /** @type {any} */ (target);
        const typing = t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName || ""));
        if ((e.key === "f" || e.key === "F") && !typing && !e.ctrlKey && !e.metaKey && !e.altKey && !modalOpen(t || null)) {
          if (ctx.route.name !== "agent" || !ctx.route.agent || !world) return null;
          world.follow(ctx.route.agent);
          return { follow: ctx.route.agent };
        }
        return world ? world.key(e, target) : null;
      },
      holds: (/** @type {unknown} */ node) => Boolean(world && node === world.el),
      remeasure: () => { if (world) world.reframe(); },
      showRoom: (/** @type {string} */ room) => (world ? world.showRoom(room) : false),
      showAgent: (/** @type {string} */ agent) => (world ? world.showAgent(agent) : false),
    },
    /** The tour shows the list drawer for a step (and puts it away again): true when the view changed; the shell draws it. @param {boolean} open */
    showList: (open) => {
      if (open ? view === "list" : view !== "list") return false;
      view = open ? "list" : "default";
      return true;
    },
  };
}
