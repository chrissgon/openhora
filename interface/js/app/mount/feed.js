// @ts-check
// The mount of SCREEN-6, the bottom panel's feed: a part with no route of its own (its open or closed state is memory only, activity REQ-1), built once
// with the app and kept across routes. It owns the panel every base draws in its frame (`panel()`, the shell's `ctx.panel`) and the panel's handlers
// (`handlers`, which the shell's frame handlers call): the tabs Feed, Team and Replay, the handle, the day, the search, a line opened, Copy and Send.
// So it holds the panel's memory (`models/feed.js`) and the Team column's state too, since that column stands beside the Feed whenever the panel is open
// on a computer: the project's conversation read while the column is seen, the send in flight, its error and the text the field is set to once after a
// send. The team channel's mount (`team.js`) and the replay's (`replay.js`) draw the routes of the panel's two other tabs from this panel and its handlers.
// On a computer the base draws the panel; this part opens the Feed screen in the base's frame while the panel stands open on Feed. On a phone the panel
// is the sheet's closed line, and the Feed column stands in the frame's sheet at half while the memory says so and no route holds the sheet.
// While a project's panel stands (open, or its closed line with the newest line as the marquee) the part holds, through the read cache, the feed day
// read of the day picked (`feed-day`, G-15; today's with no day argument, so one read stands for today), the runtime's clock (`clock`, G-6) and the
// day's activity summary (`activity-summary`, G-25, the summary line); a search waits for the typing to pause, then holds the feed search of its words
// (`feed-search`, G-16), read once for those words. A client without a read (an older service) draws the column's read-failed state with the
// sentence of decision Q-1, or the not-accepted band with the service's command (D-4). A team message goes to `say` in the project's conversation
// (D-10), followed to its end; the erase control does nothing until the team erase lands (G-37).
// Drawing again: the shell draws on every answer, route and write; a choice of the panel that moves no route asks one draw by opening the route that is
// open (`ctx.go` of the current route only draws again), and a draw whose panel came from an older memory asks one more.

import { build } from "../routes.js";
import { createHostedScreen, lineTarget } from "../../screens/activity_feed.js";
import * as feeds from "../models/feed.js";
import * as teams from "../models/team.js";
import { threadsOpen } from "../models/gaps.js";
import { NEWER } from "../models/day.js";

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

/** How long the typing in the search field pauses before the search is read, in milliseconds: one read for the words, not one a key. */
export const SEARCH_PAUSE_MS = 250;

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
  // what was sent, refused or searched is one project's: it is kept by project and drawn on that project alone
  /** @type {Set<string>} the projects with a line on its way */
  const sending = new Set();
  /** @type {Map<string, SendError | null>} */
  const errors = new Map();
  /** @type {Map<string, string>} the text a project's field is set to, until it is drawn once */
  const drafts = new Map();
  /** @type {Map<string, { day: string, search: string }>} the day picked and the words searched in the projects left */
  const left = new Map();
  let shownProject = first.route.project || "";
  /** @type {ReturnType<typeof createHostedScreen> | null} */
  let screen = null;
  /** @type {MountContext["frame"]} */
  let screenFrame = null;
  /** @type {Map<string, { target: LineTarget, ref: LineRef }>} what each line drawn opens, by its id */
  const lines = new Map();
  /** @type {{ key: string, read: ReadHandle, clock: ReadHandle | null, summary: ReadHandle | null, summaryDay: string } | null} the feed's reads */
  let feedHeld = null;
  /** @type {{ key: string, handle: ReadHandle } | null} the search's read, for the words searched */
  let searchHeld = null;
  /** the words the search reads: the field's text once the typing paused */
  let query = "";
  /** @type {ReturnType<typeof setTimeout> | null} */
  let typing = null;

  /** Draw again: open the route that is open, which only draws again (`main.js` `go`). */
  const redraw = () => ctx.go(build(ctx.route));

  /** @param {PanelMove} move */
  function moveTo(move) {
    if (!move) redraw();
    else if (move.kind === "go") ctx.go(move.hash);
    else ctx.close();
  }

  /** The route moved to another project: the day and the words searched are kept for the one left, and the other's own come back. @param {string} project */
  function turn(project) {
    if (project === shownProject) return;
    left.set(shownProject, { day: memory.day, search: memory.search });
    shownProject = project;
    memory = { ...memory, ...(left.get(project) || { day: "", search: "" }) };
    if (typing !== null) clearTimeout(typing);
    typing = null;
    query = memory.search.trim();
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
    const project = c.route.project || "";
    if (!threadsOpen(c.api)) return { ...teams.teamModel({ answer: null, agents: agentsOf(c), state: teams.receptionState(c.chrome.rail), canSend: false, unavailable: NEWER, rail: c.chrome.rail }), project };
    const state = held && held.project === c.route.project ? held.handle.state() : null;
    return { ...teams.teamModel({
      answer: state && state.loaded ? /** @type {import("../models/team.js").ConversationAnswer} */ (state.value) : null, agents: agentsOf(c),
      state: teams.receptionState(c.chrome.rail), canSend: mayPost(c), error: errors.get(project) || null, draft: drafts.get(project), rail: c.chrome.rail,
    }), project };
  }

  /** The state a read the client does not have draws: a route the service does not have. @type {import("../models/feed.js").ReadState} */
  const MISSING = { value: undefined, error: { status: 404, word: "not_found", message: "" }, loaded: true };

  /** Hold the feed's reads while a project's panel stands, for the day picked, and the search's for its words; let go what is not wanted. */
  function holdFeed() {
    const c = ctx;
    const project = c.route.project;
    const wanted = Boolean(project) && c.service.state === "ready" && memory.view !== "hidden" && typeof c.api.feedDay === "function";
    const key = wanted ? `${project}\n${memory.day}` : "";
    if (feedHeld && feedHeld.key !== key) {
      feedHeld.read.release();
      if (feedHeld.clock) feedHeld.clock.release();
      if (feedHeld.summary) feedHeld.summary.release();
      feedHeld = null;
    }
    if (wanted && project && !feedHeld) {
      feedHeld = {
        key, read: c.reads.use({ project, read: "feed-day" }, c.api.feedDay, project, ...(memory.day ? [{ day: memory.day }] : [])),
        clock: typeof c.api.clock === "function" ? c.reads.use({ project: null, read: "clock" }, c.api.clock) : null, summary: null, summaryDay: "",
      };
    }
    if (feedHeld && project && typeof c.api.activitySummary === "function") {
      // the summary is read for a date: the day picked, or today's as the clock or the feed read gives it
      const answer = /** @type {any} */ (feedHeld.read.state().value);
      const today = feeds.clockOf(feedHeld.clock ? feedHeld.clock.state().value : null).today || (answer && typeof answer.day === "string" ? answer.day : "");
      const day = memory.day || today;
      if (day && day !== feedHeld.summaryDay) {
        if (feedHeld.summary) feedHeld.summary.release();
        feedHeld.summary = c.reads.use({ project, read: "activity-summary" }, c.api.activitySummary, project, day);
        feedHeld.summaryDay = day;
      }
    }
    const words = wanted && project && query && typeof c.api.feedSearch === "function" ? `${project}\n${query}` : "";
    if (searchHeld && searchHeld.key !== words) { searchHeld.handle.release(); searchHeld = null; }
    if (words && project && !searchHeld) searchHeld = { key: words, handle: c.reads.use({ project, read: "feed-search" }, c.api.feedSearch, project, query) };
  }

  /** The panel the bases draw. @returns {PanelModel} */
  function panel() {
    const c = ctx;
    const searched = memory.search.trim();
    /** @type {import("../models/feed.js").ReadState | null} */
    let found = null;
    if (searched && typeof c.api.feedSearch !== "function") found = MISSING;
    else if (searchHeld && searched === query) found = searchHeld.handle.state();
    const view = feeds.feedView({
      state: c.service.state, command: c.service.command, problem: c.service.problem ? c.service.message : null, search: memory.search, day: memory.day,
      read: feedHeld ? feedHeld.read.state() : (typeof c.api.feedDay === "function" ? null : MISSING),
      summary: feedHeld && feedHeld.summary ? feedHeld.summary.state() : null, found,
      clock: feedHeld && feedHeld.clock ? feedHeld.clock.state().value : null,
      agents: c.chrome.rail && Array.isArray(c.chrome.rail.agents) ? c.chrome.rail.agents : [],
    });
    lines.clear();
    for (const line of view.feed.lines) lines.set(line.id, { target: lineTarget(line), ref: view.refs[line.id] || {} });
    return feeds.panelOf({ memory, layout: c.layout, feed: view.feed, team: teamOf(c) });
  }

  /** Hold the project's conversation while the Team column is seen, and let it go when it is not. */
  function holdConversation() {
    if (!threadsOpen(ctx.api)) { if (held) held.handle.release(); held = null; return; }
    const project = feeds.teamSeen(memory, ctx.layout, ctx.route) ? ctx.route.project : null;
    if (held && held.project === project) return;
    if (held) held.handle.release();
    held = project ? { project, handle: ctx.reads.use({ project, read: "conversation" }, ctx.api.conversation, project, { conversation: teams.CONVERSATION }) } : null;
  }

  /** Send a team message (D-10): `say` in the project's conversation, followed to its end; the text stays in the field when it did not go. @param {string} text */
  async function send(text) {
    const project = ctx.route.project;
    if (!project || sending.has(project) || !mayPost(ctx) || !threadsOpen(ctx.api) || !String(text || "").trim()) return;
    sending.add(project);
    errors.delete(project);
    /** @type {any} */
    let job;
    try {
      job = await ctx.api.say(project, text, teams.SAY_OPTIONS);
    } catch (e) {
      sending.delete(project);
      errors.set(project, teams.sendError(e));
      redraw();
      return;
    }
    sending.delete(project);
    drafts.set(project, "");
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
      errors.set(project, teams.sendError(last.error));
      drafts.set(project, text);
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
    onDay: (day) => { memory = { ...memory, day }; holdFeed(); redraw(); },
    /** The field keeps what is typed; the search is read once the typing paused (`SEARCH_PAUSE_MS`). @param {string} text */
    onSearch: (text) => {
      memory = { ...memory, search: text };
      if (typing !== null) clearTimeout(typing);
      typing = setTimeout(() => {
        typing = null;
        query = memory.search.trim();
        holdFeed();
        redraw();
      }, SEARCH_PAUSE_MS);
    },
    /** @param {string} id */
    onOpenLine: (id) => {
      const line = lines.get(id);
      const project = ctx.route.project;
      const hash = line && project ? feeds.lineHash(project, line.target, line.ref) : null;
      if (hash) ctx.go(hash);
    },
    onBackToToday: () => { memory = { ...memory, day: "" }; holdFeed(); redraw(); },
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
    turn(next.route.project || "");
    memory = feeds.followRoute(memory, before, next.route.name);
    holdConversation();
    holdFeed();
    const set = next.panel.team;
    if (set && set.draft !== undefined && drafts.get(set.project || "") === set.draft) drafts.delete(set.project || "");
    placeScreen();
    // the panel of this draw was made before this update: when the memory, the reads or the service moved since, draw once more
    if (!samePanel(panel(), next.panel)) redraw();
  }

  return {
    update,
    dispose() {
      if (held) held.handle.release();
      held = null;
      if (typing !== null) clearTimeout(typing);
      typing = null;
      query = "";
      if (feedHeld) { feedHeld.read.release(); if (feedHeld.clock) feedHeld.clock.release(); if (feedHeld.summary) feedHeld.summary.release(); }
      feedHeld = null;
      if (searchHeld) searchHeld.handle.release();
      searchHeld = null;
      if (screen) screen.set(null);
      screen = null;
    },
    panel,
    handlers,
  };
}

