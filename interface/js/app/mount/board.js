// @ts-check
// The mount of SCREEN-15, the board of a room
// (`#/p/<id>/object/board/<area>`). C-5 owns this file from wave 4 on; until then it is the stub the shell (B-1) left: it draws nothing over the
// base, so the route opens its base alone, and it registers no read.

/** @type {import("./index.js").Mount} */
export function mount() {
  return { update() {}, dispose() {} };
}
