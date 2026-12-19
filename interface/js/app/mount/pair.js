// @ts-check
// The mount of SCREEN-22, the "Pair a phone" dialog, a part with no route (opened from the settings popover or the Phones section). C-9 owns this file
// from wave 4 on; until then it is the stub the shell (B-1) left: it draws nothing and opens nothing (the pairing code's route, G-38, is not there yet).

/** @type {import("./index.js").Mount} */
export function mount() {
  return { update() {}, dispose() {}, open() {} };
}
