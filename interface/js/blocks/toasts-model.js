// @ts-check
// The decision toasts' pure model (UB-06): which toasts the stack shows, the "+N more waiting" toast and the decision it opens, and the words.
// No document. The screen hands the decisions that opened after the page loaded, in every accepted project, and the ids the person closed
// in this page's life (kept in the page's memory only, decisions NFR-4).

import * as format from "../format.js";
import { kindLower } from "./inbox-model.js";

/**
 * @typedef {{ id: number, project: string, projectName: string, kind: string, agent: string, createdAt: string }} ToastItem
 * @typedef {{ shown: ToastItem[], more: { count: number, oldest: ToastItem } | null }} ToastStack
 * @typedef {{ key: string, kind: "late", title: string, sentence: string, hash: string, agent?: string | null, tab?: "Chat" | "Profile" | null, of: string }} LateNotice
 *   a refusal that arrived where nobody was looking: `hash` is the place's route (`agent` and `tab` the drawer's tab to open there), `of` the text's key
 * @typedef {{ key: string, kind: "not-accepted", command: string } | { key: string, kind: "unreachable", address: string | null, retry: boolean } | LateNotice} TerminalNotice
 *   a notice about the state of the whole service or project that tells the person to act outside the page, where `key` names the state, so that a closed
 *   notice stays closed until its state ends; or a late refusal, one per key
 */

/** At most three decision toasts at a time (decisions EDGE-7). */
export const MAX_TOASTS = 3;

/** The terminal toast's words: the building's not-accepted sentence (one string for both layouts), the city's unreachable line and the controls' names. */
export const NOTICE_WORDS = Object.freeze({
  notAcceptedTitle: "Settings not accepted yet",
  notAccepted: "The person who looks after the platform accepts them. Copy gives the command.",
  unreachableTitle: "Service unreachable",
  unreachable: "The service could not be reached. Is it still running?",
  copy: "Copy",
  dismiss: "Dismiss",
  tryAgain: "Try again",
});

/** @param {string} a @param {string} b */
const compare = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

/**
 * The stack: the open decisions not closed, in the order they opened (oldest first, then by id); the first three are the toasts shown, and the
 * rest are counted by "+N more waiting", whose Answer opens the oldest of them. A toast already shown keeps its place when another decision opens.
 * @param {ToastItem[]} items
 * @param {Iterable<number>} [closed]
 * @param {number} [slots] the places the decisions may take: fewer than three while a terminal notice stands in one
 * @returns {ToastStack}
 */
export function toastStack(items, closed = [], slots = MAX_TOASTS) {
  const gone = new Set(closed);
  const open = items.filter((item) => !gone.has(item.id)).sort((a, b) => compare(a.createdAt, b.createdAt) || a.id - b.id);
  const shown = open.slice(0, slots);
  const rest = open.slice(slots);
  return { shown, more: rest.length ? { count: rest.length, oldest: rest[0] } : null };
}

/**
 * The terminal toast's sentence and accessible name: not accepted gives the one sentence; unreachable with an address (the phone) names it, without one the
 * city's line.
 * @param {TerminalNotice} notice
 * @returns {string}
 */
export function noticeSentence(notice) {
  if (notice.kind === "late") return notice.sentence;
  if (notice.kind === "not-accepted") return NOTICE_WORDS.notAccepted;
  return notice.address ? `Cannot reach the service at ${notice.address}.` : NOTICE_WORDS.unreachable;
}

/** The terminal toast's title line. @param {TerminalNotice} notice @returns {string} */
export function noticeTitle(notice) {
  if (notice.kind === "late") return notice.title;
  return notice.kind === "not-accepted" ? NOTICE_WORDS.notAcceptedTitle : NOTICE_WORDS.unreachableTitle;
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
