// @ts-check
// What the office shows, from the snapshot the page already reads: pure, no document, no client. The number is the open decisions of the
// project (the "Waiting for you" rows), never a count of agents; each agent carries its state, its decisions and where a click on it goes.

import * as fm from "../floor-model.js";
import * as format from "../format.js";
import * as model from "../model.js";
import * as router from "../router.js";
import { fnv1a32 } from "./hash.js";
import { lookFor } from "./look.js";

export { fnv1a32 };

/**
 * @typedef {import("./art/api.js").Appearance} Appearance
 * @typedef {{name: string, display: string, state: string, decisions: number, link: string, look: Appearance}} OfficeAgent
 * @typedef {{ready: false} | {ready: true, accepted: boolean, count: number, agents: OfficeAgent[]}} Office
 */

/**
 * The office of one project: {ready, accepted, count, agents}, or {ready: false} when the project or its detail is not in the snapshot.
 * agents: [{name, display, state, decisions, link, look}] in floor order. `link` is the card of the agent's oldest open decision, else its floor.
 * @param {any} snapshot  the page's snapshot (projects, details)
 * @param {string} projectId
 * @param {Date} now
 * @returns {Office}
 */
export function officeOf(snapshot, projectId, now) {
  const project = ((snapshot && snapshot.projects) || []).find((/** @type {{id: string}} */ p) => p.id === projectId);
  const detail = project && snapshot.details ? snapshot.details[projectId] : null;
  if (!project || !detail) return { ready: false };
  const status = detail.status || null;
  const { accepted } = model.acceptance(project, detail);
  const rows = model.waitingRows(snapshot, now, /** @type {any} */ (projectId));   // the model's own parameter is inferred as null from its default
  const agents = fm.floorAgents(detail).list.map((agent) => {
    const name = agent.name || fm.PLANNING;
    const ids = new Set(fm.agentDecisions(status, name).map((/** @type {{id: number}} */ item) => item.id));
    const mine = rows.filter((row) => ids.has(row.id));
    return {
      name,
      display: format.agentWord(name),
      state: fm.stateOf(agent, status, accepted),
      decisions: mine.length,
      link: mine.length ? mine[0].link : router.agentHash(projectId, name),
      look: lookFor(name),
    };
  });
  return { ready: true, accepted, count: rows.length, agents };
}
