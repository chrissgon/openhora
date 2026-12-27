// @ts-check
// The mount of SCREEN-26, the phone layout (every route at 899 px wide or less, D-13): the world base's mount (`mount/world.js`, CITY-WORLD 7.6) with the phone layout's screen
// in place of the computer's. The one world of the city and its buildings is drawn inside the phone frame, with the chrome the shell gives (`ctx.chrome`) and the column
// dimmed for the service's state (`models/phone.js`, the plan's section 3.5); the notice itself, the terminal toast, is the toasts block's (`ctx.chrome.toasts.notice`).
// Away from a project the screen is the city's form: the name "City", the projects in the list drawer, no follow bar and no agents' row.
// The view open over the column (the list drawer, the projects under the name, every meter in the sheet) is kept here across draws, so that a reload never closes it; a move to
// another route (a row of the list, a project chosen, a meter's link) closes it. A meter's row links to the control room's Costs tab. The world's states that the computer's frame
// draws in its state place (no project at all, the canvas not available) are drawn here in the same place of the city's element. The mount sends no write.

import { h } from "../../dom.js";
import { createScreen } from "../../screens/phone_layout.js";
import { twinEntries } from "../../screens/building_view.js";
import { createWorldTwin } from "../../blocks/world-twin.js";
import { canvasFallback, noProjectCard } from "../../blocks/world-states.js";
import { inviteCard, WORLD_WORDS } from "../../blocks/world-marks.js";
import { WAITS_ACCEPTANCE } from "../../blocks/left-list-model.js";
import { controlHash } from "../routes.js";
import { phoneOf } from "../models/phone.js";
import { mountWith, worldHandlers } from "./world.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../../screens/phone_layout.js").View} View
 * @typedef {import("./world.js").Host} Host
 * @typedef {import("./world.js").HostLink} HostLink
 */

/** The route as the page names it, for telling a move to another route from a draw of the same one. @param {MountContext} ctx */
const routeKey = (ctx) => JSON.stringify(ctx.route);

/**
 * The phone's host of the world mount: the phone layout's screen, its zoom buttons and sheet, the view it keeps, and the states drawn in the city's element.
 * @param {MountContext} first @param {HostLink} link
 * @returns {Host}
 */
function phoneHost(first, link) {
  /** @type {View} */
  let view = "default";
  let at = routeKey(first);
  let drawnDim = false;
  const nowHandlers = worldHandlers(() => link.ctx());
  /** where the empty state's card and the canvas fallback stand, over the world (the same place as the city's element draws them) */
  const place = h("div", { class: "wb-scr-02-state", hidden: true });
  const cityTwin = createWorldTwin({ clipped: false, onOpen: (entry) => { if (handlersOf.onOpen) handlersOf.onOpen(entry.id); } });
  const roomTwin = createWorldTwin({ clipped: false, onOpen: (entry) => { if (entry.kind === "figure") nowHandlers.onAgent(entry.id); else if (entry.kind === "room") nowHandlers.onRoom(entry.id); } });
  /** @type {Record<string, any>} */
  let handlersOf = {};
  /** @type {{ command: string, el: HTMLElement } | null} */
  let card = null;
  /** @type {string | null} */
  let placed = null;

  return {
    handlers: {
      onView: (/** @type {View} */ next) => { view = next; },
      meterHref: () => { const route = link.ctx().route; return route.project ? controlHash(route.project, "costs") : "#"; },
      phone: {
        ...(first.handlers && first.handlers.phone),
        onZoomIn: () => link.world().zoomBy(1), onZoomOut: () => link.world().zoomBy(-1), onFit: () => link.world().fit(),
        onSheetPosition: (/** @type {"collapsed" | "half" | "full"} */ p) => { link.world().reframe(); first.handlers?.phone?.onSheetPosition?.(p); },
      },
    },
    screen(el, handlers, look) {
      handlersOf = handlers;
      el.append(place);
      return createScreen({ layout: "phone", backdrop: () => el, agentLook: look, handlers });
    },
    key: () => view,
    update(next) {
      const key = routeKey(next);
      if (key !== at) { at = key; view = "default"; }
    },
    draw({ screen, next, model, state, place: where, refusedAt, own, invite }) {
      const made = phoneOf({ place: where, service: next.service, view, chrome: next.chrome, panel: next.panel });
      screen.set(made.model);
      if (screen.frame && made.dim !== drawnDim) { drawnDim = made.dim; screen.frame.shell.setDim(made.dim); }
      // the states of the world that the computer's frame draws in its state place (7.5): no project at all, and the canvas not available
      const city = where === "city";
      const projects = (refusedAt ? model.projects.filter((p) => p.id !== refusedAt) : model.projects).map(({ id, name, agents, waiting }) => ({ kind: /** @type {const} */ ("project"), id, name, agents, waiting }));
      if (state === "no-canvas") {
        cityTwin.set({ title: refusedAt && own ? WORLD_WORDS.otherProjects : WORLD_WORDS.projects, entries: projects });
        if (own) roomTwin.set({ title: own.world.project, entries: twinEntries(own.world) });
      }
      const command = city && state === "empty" ? model.startCommand || "" : "";
      const step = !city && view === "default" && (state === "ready" || state === "empty") && invite ? invite : null;
      // the list, which says it on a computer, is closed on a phone: the building says it
      const list = next.chrome.list;
      const here = !city && view === "default" && state !== "no-canvas";
      const said = here && (list.state === "not-accepted" || list.state === "failed") ? list.note || WAITS_ACCEPTANCE : "";
      const waits = here && list.state === "loading";
      const sign = `${said}|${waits}|${state}|${command}|${refusedAt && own ? "both" : "city"}|${step ? `${step.text}|${step.link ? step.link.href : ""}` : ""}`;
      if (sign !== placed) {
        placed = sign;
        if (state === "empty" && city) {
          if (!card || card.command !== command) card = { command, el: noProjectCard({ command, ...(handlersOf.copy ? { copy: handlersOf.copy } : {}), ...(handlersOf.later ? { later: handlersOf.later } : {}) }) };
          place.replaceChildren(card.el);
        } else if (said) {
          place.replaceChildren(inviteCard({ text: said }));
        } else if (waits) {
          place.replaceChildren(inviteCard({ text: "Loading the agents...", late: true }));   // on a card: the world behind it has any colour
        } else if (step) {
          place.replaceChildren(inviteCard(step));
        } else if (state === "no-canvas") {
          if (refusedAt && own) {
            const both = canvasFallback("office", roomTwin.el);
            both.append(cityTwin.el);
            place.replaceChildren(both);
          } else {
            place.replaceChildren(canvasFallback("city", cityTwin.el));
          }
        } else {
          place.replaceChildren();
        }
        place.hidden = !(state === "no-canvas" || (state === "empty" && city) || step || said || waits);
      }
    },
    extra: {
      /** The tour shows the list drawer for a step (and puts it away again): true when the view changed; the shell draws it. @param {boolean} open */
      showList: (open) => {
        if (open ? view === "list" : view !== "list") return false;
        view = open ? "list" : "default";   // the next draw (the shell's, after this call) puts the view on the screen
        return true;
      },
    },
  };
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  return mountWith(first, phoneHost);
}
