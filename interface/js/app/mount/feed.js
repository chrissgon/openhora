// @ts-check
// The mount of SCREEN-6, the bottom panel's feed, a part with no route of its own (its open or closed state is memory only, activity REQ-1). C-4 owns
// this file from wave 4 on; until then it is the stub the shell (B-1) left. The feed's read is not in the service yet (G-15), so the panel stands closed
// on its line with the feed's error state and an empty team column that sends nothing (D-4: a part whose read is missing draws its block's error
// state, never invented data); its handlers do nothing.

/** @typedef {import("../../blocks/feed.js").PanelModel} PanelModel */

/** The closed panel the bases draw until the feed's read lands. */
export const CLOSED = Object.freeze(/** @type {PanelModel} */ ({
  view: "closed", tab: "feed", newCount: 0,
  feed: { state: "error", days: [], day: "", lines: [] },
  team: { items: [], canSend: false },
}));

/** @type {import("./index.js").Mount} */
export function mount() {
  return { update() {}, dispose() {}, panel: () => CLOSED, handlers: {} };
}
