// @ts-check
// The mount of SCREEN-21, the settings popover, a part with no route (opened from the phone's icon bar; on a computer the top bar draws it and the shell
// keeps the choices in `prefs.js`). C-9 owns this file from wave 4 on; until then it is the stub the shell (B-1) left: it draws nothing and opens nothing.

/** @type {import("./index.js").Mount} */
export function mount() {
  return { update() {}, dispose() {}, open() {} };
}
