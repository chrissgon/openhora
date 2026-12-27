// @ts-check
// The inbox drawer's pure model (UB-02): the items grouped by project and put in order, the expanded item, and the words and names. No document.

import * as format from "../format.js";

/**
 * @typedef {{ label: string, name: string, text: string, actions: [string, string][] }} Content
 * @typedef {{ id: number, project: string, projectName: string, kind: string, title: string, agent: string, createdAt: string, content?: Content, request?: string, key?: string }} InboxItem
 * `key`: the decision the row stands for (its project and number); `id` is only its number in the drawing.
 * @typedef {{ project: string, projectName: string, items: InboxItem[] }} InboxGroup
 */

/** The kind words in lower case (decisions REQ-55); `format.kindWord` is capitalised and stays as it is. */
export const KIND_LOWER = Object.freeze({ plan: "plan", question: "question", review: "review", effect: "effect", acceptance: "acceptance", your_document: "your document" });

/** @param {string} kind @returns {string} */
export function kindLower(kind) {
  const known = /** @type {Record<string, string>} */ (KIND_LOWER)[kind];
  return known || (typeof kind === "string" && kind ? kind : "decision");
}

/** @param {string} a @param {string} b */
const compare = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

/**
 * The items grouped by project: inside a group by age, oldest first, then by id; the chosen project's group first, then the others by their oldest item.
 * @param {InboxItem[]} items
 * @param {string | null} chosen
 * @returns {InboxGroup[]}
 */
export function inboxGroups(items, chosen) {
  /** @type {Map<string, InboxGroup>} */
  const byProject = new Map();
  for (const item of items) {
    if (!byProject.has(item.project)) byProject.set(item.project, { project: item.project, projectName: item.projectName, items: [] });
    /** @type {InboxGroup} */ (byProject.get(item.project)).items.push(item);
  }
  const groups = [...byProject.values()];
  for (const g of groups) g.items.sort((a, b) => compare(a.createdAt, b.createdAt) || a.id - b.id);
  groups.sort((a, b) => {
    if (a.project === chosen) return -1;
    if (b.project === chosen) return 1;
    return compare(a.items[0].createdAt, b.items[0].createdAt) || compare(a.project, b.project);
  });
  return groups;
}

/**
 * The item the drawer expands. With no `id` (undefined): the first group's first item when it carries content, else null. With an id: that item when it
 * carries content, else null. With null: none (every decision is a row).
 * @param {InboxGroup[]} groups
 * @param {number | null} [id]
 * @returns {InboxItem | null}
 */
export function expandedOf(groups, id) {
  if (id === null) return null;
  if (id !== undefined) {
    for (const g of groups) for (const item of g.items) if (item.id === id && item.content) return item;
    return null;
  }
  const first = groups.length ? groups[0].items[0] : null;
  return first && first.content ? first : null;
}

/** @param {InboxItem} item @param {Date} now @returns {string} */
export function rowName(item, now) {
  return `${kindLower(item.kind)}, ${item.title}, ${item.request ? `${item.request}, ` : ""}${item.projectName}, ${format.ageWords(item.createdAt, now)}`;
}

/** @param {InboxItem} item @returns {string} */
export function cardName(item) {
  return `${kindLower(item.kind)} from ${format.agentWord(item.agent)} in ${item.projectName}`;
}

/** `partial`: some project could not be asked, so that none is not said. @param {"ready" | "loading" | "error"} state @param {number} count @param {boolean} [partial] @returns {string} */
export function drawerName(state, count, partial = false) {
  if (state === "loading") return "Waiting for you, loading";
  if (state === "error") return "Waiting for you, the decisions could not be read";
  if (!count && partial) return "Waiting for you";
  return count === 1 ? "Waiting for you, 1 decision" : `Waiting for you, ${count} decisions`;
}
