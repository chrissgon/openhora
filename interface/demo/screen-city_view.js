// @ts-check
// The screens page's demo of SCREEN-2, the City view: its two frames, s2-c (1440 px) and s2-p (390 px), drawn with the screen's fictional data
// (screen-city_view-data.js) in the boards' default state. The city is the screen's own world, so the backdrop the page passes (the building) is not drawn.

import { createScreen } from "../js/screens/city_view.js";
import { agentLook } from "./screens-data.js";
import { cityModel } from "./screen-city_view-data.js";

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  desk.set(cityModel("ready"));
  const phone = createScreen({ layout: "phone", backdrop, agentLook });
  phone.set(cityModel("ready"));
  return {
    "s2-c": { el: desk.el, caption: "1440 px, default" },
    "s2-p": { el: phone.el, caption: "390 px, default (phone layout of SCREEN-26)" },
  };
}
