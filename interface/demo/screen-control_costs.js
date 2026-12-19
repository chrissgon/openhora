// @ts-check
// The screens page's demo of SCREEN-19 Control room, Costs tab: the boards s19-c (the building's chrome with the control room in the 700 px drawer, the toast
// beside it) and s19-p (the icon bar, the control room in the sheet at full), drawn with the fictional data the boards show. The chrome is the shared
// default of screens-data.js; the costs are below. Every name is made up and nothing is fetched.

import { createScreen } from "../js/screens/control_costs.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "./screens-data.js";

/** @typedef {import("../js/screens/control_costs.js").CostsModel} CostsModel */
/** @typedef {import("../js/screens/control_costs.js").Run} Run */

const PRICE = { text: "3 / 15 / 0.30 / 3.75 per M · price list · read 2026-11-20" };
const NO_TOKENS = "an attempt did not report its tokens";
const SELECTION = "at least one run in the selection did not report its tokens";
const NO_COUNTS = { unknown: "the run reported no token counts" };

const ADA = { name: "Ada", state: /** @type {const} */ ("working") };
const BRUNO = { name: "Bruno", state: /** @type {const} */ ("waiting") };
const CLARA = { name: "Clara", state: /** @type {const} */ ("idle") };
const RECEPTION = { name: "Reception", state: /** @type {const} */ ("idle") };

/** @type {Run[]} */
const RUNS = [
  { start: "10:42", kind: "task", agent: ADA, skill: { name: "build-page", version: "1.2.0" }, model: "example-model-a", adapter: "adapter-a", credential: "main-key",
    provider: "provider-one", billing: "metered", status: "done", attempts: "1", duration: "4 min", input: "12,480", output: "3,206", cacheRead: "80,210", cacheWrite: "5,120",
    price: PRICE, recorded: "$0.31", recomputed: "$0.31" },
  { start: "10:31", kind: "router", agent: RECEPTION, skill: { name: "route-request", version: "0.9.0" }, model: "example-model-b", adapter: "adapter-b", credential: "team-plan",
    provider: "provider-two", billing: "subscription", status: "done", attempts: "1", duration: "9 s", input: "1,840", output: "212", cacheRead: "0", cacheWrite: "0",
    price: PRICE, recorded: "$0.00", recomputed: "$0.02" },
  { start: "10:12", kind: "answer", agent: CLARA, skill: { name: "explain-plan", version: "0.4.0" }, model: "example-model-b", adapter: "adapter-b", credential: "team-plan",
    provider: "provider-two", billing: "subscription", status: "done", attempts: "1", duration: "12 s", input: "2,040", output: "410", cacheRead: "0", cacheWrite: "0",
    price: PRICE, recorded: "$0.00", recomputed: "$0.03" },
  { start: "09:58", kind: "contained", agent: BRUNO, skill: { name: "check-links", version: "1.0.1" }, model: "example-model-a", adapter: "adapter-a", credential: "main-key",
    provider: "provider-one", billing: "metered", status: "failed", attempts: "3", duration: "2 min", input: { atLeast: "8,900", reason: NO_TOKENS },
    output: { atLeast: "2,150", reason: NO_TOKENS }, cacheRead: { atLeast: "41,300", reason: NO_TOKENS }, cacheWrite: "0", price: PRICE, recorded: "$0.12", recomputed: "$0.12" },
  { start: "09:40", kind: "lane_turn · summary", agent: ADA, skill: null, model: "example-model-d", adapter: "adapter-b", credential: "main-key", provider: "provider-two",
    billing: "metered", status: "done", attempts: "1", duration: "3 s", input: NO_COUNTS, output: NO_COUNTS, cacheRead: NO_COUNTS, cacheWrite: NO_COUNTS, price: null,
    recorded: { unknown: "no usage was recorded" }, recomputed: { unknown: "no price is known for this model" } },
  { start: "09:12", kind: "task", agent: ADA, skill: { name: "write-copy", version: "2.0.0" }, model: "example-model-a", adapter: "adapter-a", credential: "main-key",
    provider: "provider-one", billing: "metered", status: "done", attempts: "1", duration: "6 min", input: "21,030", output: "5,877", cacheRead: "120,400", cacheWrite: "8,200",
    price: { text: "3 / 15 / 0.30 / 3.75 per M · price list · read 2026-07-02", stale: "stale: the price was read 2026-07-02, over 90 days ago" },
    recorded: "$0.58", recomputed: "$0.58" },
];

/** The Costs tab as both boards draw it: 183 runs from 1 Nov to 30 Nov 2026, the first page of 50 (6 of its rows drawn), the caps of the top bar. */
/** @type {CostsModel} */
export const COSTS = {
  live: { rows: [{ agent: ADA, usdPerMin: 0.03, tokPerMin: 11000 }], notLive: 2 },
  runs: {
    total: 183,
    filters: { agents: ["All agents", "Ada", "Bruno", "Clara", "Reception"], models: ["All models", "example-model-a", "example-model-b"],
      billing: ["All billing", "metered", "subscription", "free"], statuses: ["All statuses", "done", "failed"] },
    range: { from: "2026-11-01", to: "2026-11-30" }, today: "2026-11-30", rows: RUNS, page: 1, perPage: 50,
    foot: { runs: 183, attempts: "214", duration: "7 h 12 min", input: { atLeast: "1,204,310", reason: SELECTION }, output: { atLeast: "312,840", reason: SELECTION },
      cacheRead: { atLeast: "5,880,120", reason: SELECTION }, cacheWrite: { atLeast: "402,300", reason: SELECTION }, recorded: "$41.27",
      recomputed: { atLeast: "$41.80", reason: "at least one run in the selection has no known price" } },
  },
  summary: [
    { by: "day", name: "30 Nov 2026", runs: "14", tokens: "1,204,310", recorded: "$2.41", recomputed: "$2.44", unknown: "0" },
    { by: "agent", name: ADA, runs: "96", tokens: "612,030", recorded: "$21.80", recomputed: "$21.95", unknown: "0" },
    { by: "model", name: "example-model-a", runs: "120", tokens: "902,500", recorded: "$30.10", recomputed: "$30.40", unknown: "1" },
    { by: "adapter", name: "adapter-a", runs: "150", tokens: "1,010,222", recorded: "$36.00", recomputed: "$36.30", unknown: "1" },
  ],
  days: [{ day: "27 Nov", runs: 31 }, { day: "28 Nov", runs: 22 }, { day: "29 Nov", runs: 9 }, { day: "30 Nov", runs: 14 }],
  totals: { runs: "183", duration: "7 h 12 min", recorded: "$41.27", recomputed: "$41.80" },
  caps: CHROME.top.credentials,
};

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame), { toasts: { ...CHROME.toasts, shifted: true } });   // the toast stands beside the open drawer
  desk.set(COSTS);
  const phone = createScreen({ layout: "phone", backdrop, agentLook });
  dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame));
  phone.set(COSTS);
  return {
    "s19-c": { el: desk.el, caption: "1440 px, default" },
    "s19-p": { el: phone.el, caption: "390 px, default" },
  };
}
