// @ts-check
// The setup guide's model (SCREEN-24, FLOW-31): what the guide draws from the project's setup read, and where each part's link leads. Pure: no
// document, no client, no storage (onboarding REQ-9: the guide stores nothing; a part's state comes only from the runtime's read).
// The setup read (`GET /projects/{p}/setup`, runtime-reads REQ-9, onboarding REQ-27) is not in the service yet: it is gap G-7, a read of group C that
// waits for its migration (the plan's section 5). Until it lands the guide has no read to register, and it draws its block's error state, the state the
// guide draws when the setup read fails (flows.md SCREEN-24 "error": Try again, no tab and no part shown as to do; the plan's D-4 and section 3.5,
// "a read the service lacks"), never parts of its own (onboarding EDGE-6: the page never draws a part's state on its own). The page switch of G-7
// (PS-G7) adds the client function and turns `guideOf` to the answer's parts.

import * as routes from "../routes.js";

/** @typedef {import("../../screens/setup_guide.js").GuideData} GuideData */
/** @typedef {import("../reads.js").ReadState} ReadState */

/**
 * The part ids whose link opens a panel, and the panel (onboarding REQ-36: the agent drawer's Profile for the profiles, the Archive's panel for the
 * sources, the control room's Phones section, on its Connections tab, for the phone pairing; REQ-55 names the Connections tab as the integrations'
 * place). The channels' link names the Reception's channel panels, which a route reaches only by a platform the setup read does not give: it opens nothing.
 */
export const LINKS = Object.freeze(["profiles", "sources", "phone-pairing", "integrations"]);

/**
 * What the guide draws for the setup read: none registered (the service lacks the read, G-7) and a read that failed draw the error state with Try
 * again; a read not answered yet draws the loading state. `at` is the part a tour started from (the guide opens on its tab).
 * @param {ReadState | null} read
 * @param {string | null} [at]
 * @returns {GuideData}
 */
export function guideOf(read, at = null) {
  if (read && !read.loaded && !read.error) return { state: "loading", at };
  return { state: "error", at };
}

/**
 * The route a part's link opens, or null when it opens none. The profiles' link opens the drawer of the first agent with no profile, else of the first
 * agent the part lists (onboarding design, the tour definition's `{agent}`); with no agent it opens nothing.
 * @param {string} project
 * @param {string} part
 * @param {{ name: string, hasProfile: boolean }[] | null} [agents] the profile part's agents, as the guide block holds them
 * @returns {string | null}
 */
export function linkHash(project, part, agents = null) {
  if (!routes.PROJECT.test(project)) return null;
  if (part === "sources") return routes.objectHash(project, "archive", "sources");
  if (part === "phone-pairing" || part === "integrations") return routes.controlHash(project, "connections");
  if (part === "profiles") {
    const list = agents || [];
    const agent = list.find((a) => !a.hasProfile) || list[0];
    return agent && routes.NAME.test(agent.name) ? routes.agentHash(project, agent.name) : null;
  }
  return null;
}
