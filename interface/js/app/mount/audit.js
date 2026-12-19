// @ts-check
// The mount of SCREEN-10, the audit screen (`#/p/<id>/audit[?<filters>]`), a base of its own. C-5 owns this file from wave 4 on; until then it is the
// stub the shell (B-1) left: the reads it needs are not in the service yet (G-33, G-36), and until C-5 draws its states the route draws the project's
// building (the phone layout on a phone), as any other route of the project does.

import { mount as building } from "./building.js";
import { mount as phone } from "./phone.js";

/** @type {import("./index.js").Mount} */
export function mount(ctx) {
  return ctx.layout === "phone" ? phone(ctx) : building(ctx);
}
