// @ts-check
// The mount of SCREEN-6, the bottom panel's feed: a part with no route of its own (its open or closed state is memory only, activity REQ-1), built once
// with the app and kept across routes. It owns the panel every base draws in its frame (`panel()`, the shell's `ctx.panel`) and the panel's handlers
// (`handlers`, which the shell's frame handlers call): the tabs Feed, Team and Replay, the handle, the day, the search, a line opened, Copy and Send.
// So it holds the panel's memory (`models/feed.js`) and the Team column's state too, since that column stands beside the Feed whenever the panel is open
// on a computer: the project's conversation read while the column is seen, the send in flight, its error and the text the field is set to once after a
// send. The team channel's mount (`team.js`) and the replay's (`replay.js`) draw the routes of the panel's two other tabs from this panel and its handlers.
// On a computer the base draws the panel; this part opens the Feed screen in the base's frame while the panel stands open on Feed. On a phone the panel
// is the sheet's closed line, and the Feed column stands in the frame's sheet at half while the memory says so and no route holds the sheet.
// The feed's lines are not read (G-15, G-16): the column draws its read-failed state, or the not-accepted band with the service's command (D-4). A team
// message goes to `say` in the project's conversation (D-10), followed to its end; the erase control does nothing until the team erase lands (G-37).
// Drawing again: the shell draws on every answer, route and write; a choice of the panel that moves no route asks one draw by opening the route that is
// open (`ctx.go` of the current route only draws again), and a draw whose panel came from an older memory asks one more.

import { build } from "../routes.js";
import { createHostedScreen } from "../../screens/activity_feed.js";
import * as feeds from "../models/feed.js";
import * as teams from "../models/team.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("./index.js").Mounted} Mounted
 * @typedef {import("../../blocks/feed.js").PanelModel} PanelModel
 * @typedef {import("../models/feed.js").PanelMemory} PanelMemory
 * @typedef {import("../models/feed.js").PanelMove} PanelMove
 * @typedef {import("../models/feed.js").LineRef} LineRef
 * @typedef {import("../models/feed.js").LineTarget} LineTarget
 * @typedef {import("../models/team.js").SendError} SendError
 * @typedef {import("../reads.js").ReadHandle} ReadHandle
 */

/** Two panels the same for the eye: the text the field is set to once is left out (it is drawn once, then never again). @param {PanelModel} a @param {PanelModel} b */
export function samePanel(a, b) {
  const plain = (/** @type {PanelModel} */ p) => JSON.stringify({ ...p, team: { ...p.team, draft: undefined } });
  return plain(a) === plain(b);
}

/** @param {string} text */
async function copyText(text) {
  const nav = typeof navigator === "undefined" ? null : navigator;
  try {
    if (nav && nav.clipboard) await nav.clipboard.writeText(text);
  } catch (e) {
    // the clipboard refused: the command stays on the screen to select
  }
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  /** @type {import("../routes.js").RouteName} */
  let routeName = first.route.name;
  /** @type {PanelMemory} */
  let memory = feeds.followRoute(feeds.START, null, first.route.name);
  /** @type {{ project: string, handle: ReadHandle } | null} the project's conversation, held while the Team column is seen */
  let held = null;
  let sending = false;
  /** @type {SendError | null} */
  let error = null;
  /** @type {{ text: string | undefined, seq: number }} the text the field is set to once, and its turn; `drawn` is the last turn drawn */
  let draft = { text: undefined, seq: 0 };
  let drawn = 0;
  /** @type {ReturnType<typeof createHostedScreen> | null} */
  let screen = null;
  /** @type {MountContext["frame"]} */
  let screenFrame = null;
  /** @type {Map<string, { target: LineTarget, ref: LineRef }>} what each line drawn opens, by its id; empty until the feed's lines are read (PS-G15) */
  const lines = new Map();

  /** Draw again: open the route that is open, which only draws again (`main.js` `go`). */
  const redraw = () => ctx.go(build(ctx.route));

  /** @param {PanelMove} move */
  function moveTo(move) {
    if (!move) redraw();
    else if (move.kind === "go") ctx.go(move.hash);
    else ctx.close();
  }

  /** @param {string} text */
  function setDraft(text) {
    draft = { text, seq: draft.seq + 1 };
  }

  /** The agents of the route's project, by the service's names (the mention chips). @param {MountContext} c */
  function agentsOf(c) {
    const rail = c.chrome.rail;
    return rail && Array.isArray(rail.agents) ? rail.agents.map((a) => String(a.id)) : [];
  }

  /** Whether the page may send to the team now: a project whose configuration is accepted and read, whose permissions allow `say`. @param {MountContext} c */
  function mayPost(c) {
    return Boolean(c.route.project) && c.service.state === "ready" && c.can("say");
  }

  /** @param {MountContext} c */
  function teamOf(c) {
    const state = held && held.project === c.route.project ? held.handle.state() : null;
    return teams.teamModel({
      answer: state && state.loaded ? /** @type {import("../models/team.js").ConversationAnswer} */ (state.value) : null, agents: agentsOf(c),
      state: teams.receptionState(c.chrome.rail), canSend: mayPost(c), error, draft: draft.seq !== drawn ? draft.text : undefined,
    });
  }

  /** The panel the bases draw. @returns {PanelModel} */
  function panel() {
    const c = ctx;
    const feed = feeds.feedModel({ state: c.service.state, command: c.service.command, search: memory.search });
    return feeds.panelOf({ memory, layout: c.layout, feed, team: teamOf(c) });
  }

  /** Hold the project's conversation while the Team column is seen, and let it go when it is not. */
  function holdConversation() {
    const project = feeds.teamSeen(memory, ctx.layout, ctx.route) ? ctx.route.project : null;
    if (held && held.project === project) return;
    if (held) held.handle.release();
    held = project ? { project, handle: ctx.reads.use({ project, read: "conversation" }, ctx.api.conversation, project, { conversation: teams.CONVERSATION }) } : null;
  }

  /** Send a team message (D-10): `say` in the project's conversation, followed to its end; the text stays in the field when it did not go. @param {string} text */
  async function send(text) {
    const project = ctx.route.project;
    if (sending || !project || !mayPost(ctx) || !String(text || "").trim()) return;
    sending = true;
    error = null;
    /** @type {any} */
    let job;
    try {
      job = await ctx.api.say(project, text);
    } catch (e) {
      sending = false;
      error = teams.sendError(e);
      redraw();
      return;
    }
    sending = false;
    setDraft("");
    redraw();
    if (!job || (typeof job.job !== "string" && typeof job.job !== "number")) return;
    /** @type {any} */
    let last = null;
    try {
      // the service gives a job's id as a number; the read cache follows ids written as text
      last = await ctx.reads.follow({ ...job, job: String(job.job) });
    } catch (e) {
      return;   // a poll that failed says nothing of the line: the conversation read shows whether it was stored
    }
    if (last && last.state === "failed") {
      error = teams.sendError(last.error);
      setDraft(text);
      redraw();
    }
  }

  /** The panel's handlers (the shell's frame handlers call them on a computer; the phone's Feed column is given them). */
  const handlers = {
    /** @param {string} tab */
    onTab: (tab) => { const chosen = feeds.chooseTab(memory, tab, ctx.route); memory = chosen.memory; moveTo(chosen.move); },
    onHandle: () => { const toggled = feeds.toggleView(memory, ctx.route); memory = toggled.memory; moveTo(toggled.move); },
    onJumpNew: () => {},
    /** @param {string} day */
    onDay: (day) => { memory = { ...memory, day }; redraw(); },
    /** @param {string} text */
    onSearch: (text) => { memory = { ...memory, search: text }; },
    /** @param {string} id */
    onOpenLine: (id) => {
      const line = lines.get(id);
      const project = ctx.route.project;
      const hash = line && project ? feeds.lineHash(project, line.target, line.ref) : null;
      if (hash) ctx.go(hash);
    },
    onBackToToday: () => { memory = { ...memory, day: "" }; redraw(); },
    onRetry: () => ctx.reload(),
    /** @param {string} command */
    onCopy: (command) => { copyText(command); },
    onErase: () => {},
    /** @param {string} text */
    onSend: (text) => { send(text); },
  };

  /** The Feed screen in the base's frame: built again for a new frame, open while the memory and the route say so. */
  function placeScreen() {
    const frame = ctx.frame;
    if (!frame) return;
    if (frame !== screenFrame) {
      if (screen) screen.set(null);
      screenFrame = frame;
      screen = createHostedScreen({ frame, handlers: { panel: handlers, onClose: () => { memory = { ...memory, view: "closed" }; } }, agentLook: ctx.agentLook });
    }
    if (!screen) return;
    if (feeds.feedOpen(memory, ctx.layout, ctx.route)) {
      const now = panel();
      screen.set({ newCount: now.newCount, feed: now.feed, team: now.team });
    } else {
      screen.set(null);
    }
  }

  /** @param {MountContext} next */
  function update(next) {
    const before = routeName;
    ctx = next;
    routeName = next.route.name;
    memory = feeds.followRoute(memory, before, next.route.name);
    holdConversation();
    if (next.panel.team && next.panel.team.draft !== undefined) drawn = draft.seq;
    placeScreen();
    // the panel of this draw was made before this update: when the memory, the reads or the service moved since, draw once more
    if (!samePanel(panel(), next.panel)) redraw();
  }

  return {
    update,
    dispose() {
      if (held) held.handle.release();
      held = null;
      if (screen) screen.set(null);
      screen = null;
    },
    panel,
    handlers,
  };
}

