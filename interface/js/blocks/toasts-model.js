// @ts-check
// The decision toasts' pure model (UB-06): which toasts the stack shows, the "+N more waiting" toast and the decision it opens, and the words.
// No document. The screen hands the decisions that opened after the page loaded, in every accepted project, and the ids the person closed
// in this page's life (kept in the page's memory only, decisions NFR-4).

import * as format from "../format.js";
import { kindLower } from "./inbox-model.js";

/**
 * @typedef {{ id: number, project: string, projectName: string, kind: string, agent: string, createdAt: string }} ToastItem
 * @typedef {{ shown: ToastItem[], more: { count: number, oldest: ToastItem } | null }} ToastStack
 */

/** At most three decision toasts at a time (decisions EDGE-7). */
export const MAX_TOASTS = 3;

/** @param {string} a @param {string} b */
const compare = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

/**
 * The stack: the open decisions not closed, in the order they opened (oldest first, then by id); the first three are the toasts shown, and the
 * rest are counted by "+N more waiting", whose Answer opens the oldest of them. A toast already shown keeps its place when another decision opens.
 * @param {ToastItem[]} items
 * @param {Iterable<number>} [closed]
 * @returns {ToastStack}
 */
export function toastStack(items, closed = []) {
  const gone = new Set(closed);
  const open = items.filter((item) => !gone.has(item.id)).sort((a, b) => compare(a.createdAt, b.createdAt) || a.id - b.id);
  const shown = open.slice(0, MAX_TOASTS);
  const rest = open.slice(MAX_TOASTS);
  return { shown, more: rest.length ? { count: rest.length, oldest: rest[0] } : null };
}

/** "Bruno needs you in Northwind site: effect": the toast's sentence and its accessible name. @param {ToastItem} item @returns {string} */
export function toastSentence(item) {
  return `${format.agentWord(item.agent)} needs you in ${item.projectName}: ${kindLower(item.kind)}`;
}

/** The words after the agent's name in the sentence (the name is a link of its own). @param {ToastItem} item @returns {string} */
export function toastRest(item) {
  return ` needs you in ${item.projectName}: ${kindLower(item.kind)}`;
}

/** "+2 more waiting". @param {number} count @returns {string} */
export function moreWords(count) {
  return `+${count} more waiting`;
}

/** The avatar's accessible name: "Bruno, waiting for you". @param {string} agent @returns {string} */
export function waitingName(agent) {
  return `${format.agentWord(agent)}, waiting for you`;
}
