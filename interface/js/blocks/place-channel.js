// @ts-check
// The channel panel (UB-18, SCREEN-12): one messaging channel's state, who speaks through it and what leaves, with the command that starts or mends it.
// A view for the place panel's shell: it draws and calls its handlers, and every word that came from data is set as text.

import { h } from "../dom.js";
import { section, kv, badge, command, leaves, failure, emptyBlock, note, para, line, linkButton } from "./place-panel.js";

/** The tone of each state word of a channel. @type {Readonly<Record<string, import("./place-panel.js").Tone>>} */
export const CHANNEL_TONES = Object.freeze({ running: "success", stopped: "error", paused: "warn", "not started": "muted", "not started by this service": "muted" });

/**
 * @typedef {{ profile: string, senders: number, groups: Array<[string, string]> }} SenderRow
 * @typedef {{ group: string, profile: string, meaning: string }} WideningItem
 * @typedef {{
 *   state: "ready" | "error" | "older", platform: string, title?: string, error?: string | null, line?: string,
 *   channel?: "running" | "stopped" | "paused" | "not started" | "not started by this service",
 *   lastActivity?: string, pausedSince?: string | null, noticeMode?: string, publicAddress?: string, reason?: string | null,
 *   command?: { label: string, text: string }, copied?: boolean,
 *   leave?: string[], never?: string[], senders?: SenderRow[], widening?: WideningItem[], interpreter?: boolean, undelivered?: string[],
 *   back?: string | null, sheet?: "half" | "full" | null
 * }} ChannelModel
 */

/**
 * @param {ChannelModel} model
 * @param {{ onCopy?: (text: string) => unknown, onRetry?: () => void, onOpenHolders?: () => void, onOpenConnections?: () => void }} handlers
 * @returns {import("./place-panel.js").PanelView}
 */
export function channelView(model, { onCopy, onRetry, onOpenHolders, onOpenConnections }) {
  const title = model.title || model.platform;
  const base = { title, name: `${title} channel`, back: model.back, sheet: model.sheet };
  const notes = (model.undelivered || []).map((text) => note("warn", text));      // no alert role: it is not news at each redraw
  if (model.state === "error") return { ...base, body: [...notes, failure(model.error, onRetry, model.platform)] };
  if (model.state === "older") return { ...base, body: [...notes, para(model.line || "")] };      // the app runs: nothing failed, so nothing to try again

  const word = model.channel || "not started";
  const rows = /** @type {Array<[string, string | HTMLElement]>} */ ([["Platform", model.platform], ["State", badge(word, CHANNEL_TONES[word])]]);
  rows.push(["Last activity", model.lastActivity || ""]);
  if (model.pausedSince) rows.push(["Paused since", model.pausedSince]);
  rows.push(["Notice mode", model.noticeMode || ""], ["Public HTTPS address", model.publicAddress || ""]);
  const details = section("Details", {}, ...notes, kv(rows), model.reason ? para(model.reason) : null);

  const commands = model.command ? section("Commands", { note: "Run it when the channel stops; nothing restarts a bridge by itself." },
    command(model.command.label, model.command.text, { onCopy, copied: model.copied })) : null;

  const senders = model.senders || [];
  const table = h("div", { class: "wb-blk-pl-tbox", tabindex: "0", role: "region", "aria-label": "Senders", "data-key": `senders ${model.platform}` },
    h("table", { class: "pui-table pui-hoverable wb-blk-pl-table" },
      h("caption", { class: "wb-blk-pl-sr", text: "Who speaks through the channel, by profile" }),
      h("colgroup", {}, h("col", { class: "wb-blk-pl-c-profile" }), h("col", { class: "wb-blk-pl-c-num" }), h("col", {})),
      h("thead", {}, h("tr", {}, h("th", { scope: "col", text: "Profile" }), h("th", { scope: "col", class: "wb-blk-pl-num", text: "Senders" }), h("th", { scope: "col", text: "May use" }))),
      h("tbody", {}, ...senders.map((row) => h("tr", {},
        h("td", {}, h("span", { class: "wb-blk-pl-cut", title: row.profile, text: row.profile })),
        h("td", { class: "wb-blk-pl-num", text: String(row.senders) }),
        h("td", {}, ...row.groups.map(([group, meaning]) => h("span", { class: "wb-blk-pl-grp" }, h("b", { text: group }), `: ${meaning}`))))))));
  const sendersSection = senders.length
    ? section("Senders", {}, table, linkButton("Open the holders table", onOpenHolders))
    : section("Senders", {}, emptyBlock("No sender is listed, so the bridge skips this channel."));

  const widening = model.widening || [];
  const wideningSection = widening.length ? section("Widening", { count: widening.length },
    h("ul", { class: "pui-list wb-blk-pl-items" }, ...widening.map((item) => h("li", { class: "pui-list-item wb-blk-pl-item" },
      h("span", { class: "wb-blk-pl-item-l" }, h("b", { text: item.group }), ` for the profile ${item.profile}`),
      h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: item.meaning })))),
    h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pl-note", text: "It is accepted in the terminal." }),
    linkButton("Open the control room's Connections tab", onOpenConnections)) : null;

  const interpreter = section("Interpreter", {},
    line("sparkles", model.interpreter ? "The interpreter reads this channel's lines." : "The interpreter does not read this channel's lines."));

  return { ...base, body: [details, commands, leaves(model.leave || [], model.never || []), sendersSection, wideningSection, interpreter] };
}
