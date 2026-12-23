// @ts-check
// The screens page's demo of SCREEN-2, the City view: its frames s2-c (1440 px) and s2-p (390 px) drawn with the screen's fictional data
// (screen-city_view-data.js) in the boards' default state, the city at Christmas and at Carnival (s2-c-christmas, s2-c-carnival), and the world's views: the
// first projects of the city, at one half, in the fade between the facades and the interiors, a building's interior by day and at night, and the city at
// night, and the phone's three (s2-p-overview, s3-p-world, s2-p-fade). The city is the screen's own world, so the backdrop the page passes (the building) is not drawn. The pictures are made by the same painter and
// paint service as the live page (here inline, no Worker), over a camera fixed at each board's frame.

import { createScreen } from "../js/screens/city_view.js";
import { worldPainter } from "../js/app/city-art.js";
import { createPaintService } from "../js/app/paint-service.js";
import { paintPlan } from "../js/app/dress.js";
import { CITY_DRESSES } from "../js/office/art/city/dresses.js";
import { agentLook } from "./screens-data.js";
import { DESK_MEASURE, PHONE_375, PHONE_MEASURE, PHONE_VIEWS, WORLD_VIEWS, worldView } from "./screen-city_view-data.js";

const service = createPaintService({ worker: false });
const painter = worldPainter(service);

/**
 * One city screen drawn at a board's frame.
 * @param {import("./screens.js").Backdrop} backdrop @param {"desk" | "phone"} layout @param {import("../js/screens/city_view.js").CityModel} model
 * @param {{ zoom: number, ox: number, oy: number } | null} [given]
 */
function city(backdrop, layout, model, given = null, small = false) {
  const measure = layout === "phone" ? (small ? PHONE_375 : PHONE_MEASURE) : DESK_MEASURE;
  const screen = createScreen({ layout, backdrop, ...(small ? { dpr: () => 2 } : {}), agentLook, painter, service, glass: paintPlan.glass, view: { given, measure: () => ({ ...measure, insets: { ...measure.insets } }) } });
  screen.set(model);
  return screen;
}

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = city(backdrop, "desk", worldView("fit").model);
  const phone = city(backdrop, "phone", worldView("fit", "phone").model);
  const christmas = city(backdrop, "desk", worldView("fit", "desk", "christmas").model);
  const carnival = city(backdrop, "desk", worldView("fit", "desk", "carnival").model);
  /** @type {Record<string, { el: HTMLElement, caption: string }>} */
  const out = {
    "s2-c": { el: desk.el, caption: "1440 px, default" },
    "s2-p": { el: phone.el, caption: "390 px, default (phone layout of SCREEN-26)" },
    "s2-c-christmas": { el: christmas.el, caption: "1440 px · Christmas" },
    "s2-c-carnival": { el: carnival.el, caption: "1440 px · Carnival" },
  };
  for (const view of WORLD_VIEWS) {
    const made = worldView(view.id);
    const screen = city(backdrop, "desk", made.model, made.given);
    if (made.marked) screen.city.world.point(made.marked);
    out[view.id] = { el: screen.el, caption: view.caption };
  }
  for (const view of PHONE_VIEWS) {
    const made = worldView(view.view, "phone", null, undefined, view.zoom);
    const screen = city(backdrop, "phone", made.model, made.given);
    out[view.id] = { el: screen.el, caption: view.caption };
  }
  const small = city(backdrop, "phone", worldView("fit", "phone").model, null, true);
  out["s2-p-375"] = { el: small.el, caption: "375 px · dpr 2 · the first projects of the city" };
  for (const name of Object.keys(CITY_DRESSES)) {
    const screen = city(backdrop, "desk", worldView("fit", "desk", name).model);
    out[`s2-c-dress-${name}`] = { el: screen.el, caption: `1440 px · the city dressed for ${name}` };
  }
  return out;
}
