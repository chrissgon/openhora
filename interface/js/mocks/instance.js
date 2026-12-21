// The one world of the page. The transport (the copy of this folder's transport.js that sits in js/ in the built page) and boot.js both import it
// from here, so they share one: a module's instance is per address, and those two files are at two addresses.

import { createWorld } from "./world.js";

/** The activity driver is on unless OPENHORA_MOCK_ACTIVITY is "off" (the test session sets it; a page never can). */
export function activityWanted() {
  const held = /** @type {{ OPENHORA_MOCK_ACTIVITY?: unknown, process?: { env?: Record<string, string | undefined> } }} */ (globalThis);
  if (held.OPENHORA_MOCK_ACTIVITY === "off") return false;
  return !(held.process && held.process.env && held.process.env.OPENHORA_MOCK_ACTIVITY === "off");
}

export const world = createWorld({ activity: activityWanted() });
