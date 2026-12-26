// The gallery's section of the feed block (UB-05): its fictional data and every state the boards draw, the Feed selected and the Team selected, the closed
// line, the hidden handle, the feed's states, the team channel's states and each part alone. gallery.js draws it once per mode, dark then light.
// Every name here is made up. A mention is written from its parts, so that no file of the demo holds a handle.

import { h } from "../js/dom.js";
import { createFeed, createTabs, createTools, newPill, feedHandle } from "../js/blocks/feed.js";
import { feedLine } from "../js/blocks/feed-line.js";
import { feedAvatar, stateWord } from "../js/blocks/feed-avatar.js";
import { createTeam } from "../js/blocks/team.js";
import { LOOKS } from "./gallery-data.js";

const AT = "@";
const agentHref = (agent) => `#/p/northwind-site/agent/${agent.toLowerCase()}`;
const agentLook = (id) => LOOKS[id];   // the agent's id, as the inbox and the toasts pass it

export const FEED = {
  days: [{ value: "today", label: "Today" }, { value: "yesterday", label: "Yesterday" }],
  olderDays: [{ value: "today", label: "Today" }, { value: "yesterday", label: "Yesterday" }, { value: "2026-11-24", label: "Mon 24 Nov" }],
  lines: [
    { id: "l1", time: "10:42", kind: "doing", agent: "Ada", agentId: "ada", area: "Engineering", state: "working", text: "writing site/pricing.html" },
    { id: "l2", time: "10:41", kind: "decision", agent: "Bruno", agentId: "bruno", area: "Marketing", state: "waiting", text: "opened · effect · Post the pricing launch on Telegram" },
    { id: "l3", time: "10:38", kind: "message", agent: "Ada", agentId: "ada", area: "Engineering", state: "working", to: { agent: "Clara", id: "clara", state: "idle" }, word: "question", text: "Which grid does the pricing page use?" },
    { id: "l4", time: "10:36", kind: "message", agent: "Clara", agentId: "clara", area: "Design", state: "idle", to: { agent: "Ada", id: "ada", state: "working" }, word: "delivery", text: "Pricing cards in three sizes" },
    { id: "l5", time: "10:31", kind: "message", agent: "Bruno", agentId: "bruno", area: "Marketing", state: "waiting", to: { agent: "Ada", id: "ada", state: "working" }, word: "request", text: "Add the launch date to the pricing page" },
    { id: "l6", time: "10:24", kind: "message", agent: "Ada", agentId: "ada", area: "Engineering", state: "working", to: { agent: "Bruno", id: "bruno", state: "waiting" }, word: "notice", text: "The pricing page is staged on the preview" },
    { id: "l7", time: "10:12", kind: "task", agent: "Ada", agentId: "ada", area: "Engineering", state: "working", text: "Write the pricing copy · done", repeat: 3 },
    { id: "l8", time: "10:05", kind: "request", agent: "Reception", agentId: "reception", area: "Reception", state: "idle", text: "#12 Add the pricing page · created" },
    { id: "l9", time: "Today", kind: "summary", text: "Decisions agents took today: 2 reviews approved, 12 decided under a delegation" },
  ],
  older: [
    { id: "o1", time: "16:20", kind: "task", agent: "Clara", agentId: "clara", area: "Design", state: "idle", text: "Pricing cards in three sizes · done" },
    { id: "o2", time: "09:05", kind: "request", agent: "Reception", agentId: "reception", area: "Reception", state: "idle", text: "#11 Write the pricing copy · created" },
  ],
  command: "openhora accept-config --project northwind-site",
};

const PERSON_FIRST = { kind: "person", parts: [{ mention: "Ada" }, " add the Pro plan to the pricing page, and ask ", { mention: "Clara" }, " for the cards in three sizes."], time: "10:02" };
const PLAN_LINE = { kind: "agent", agent: "Reception", agentId: "reception", state: "idle", time: "10:02",
  parts: ["I made ", { link: "one plan", href: "#/p/northwind-site/request/12" }, " for request #12, Add the pricing page: a task for Ada. Clara is not in the plan: it has no design task."] };
const ADD_PRO = [{ mention: "Ada" }, " add the Pro plan to the pricing page."];
const LONG = "add the Pro plan to the pricing page, with three sizes of card, a launch date, a short line for every plan and one more line for the footer, and ";

export const TEAM = {
  items: [
    PERSON_FIRST,
    PLAN_LINE,
    { kind: "system", text: "10:05 · plan approved", href: "#/p/northwind-site/request/12" },
    { kind: "system", text: "10:12 · task done · Write the pricing copy", href: "#/p/northwind-site/request/12" },
    { kind: "person", parts: [{ mention: "Ada" }, " keep the price list to one line per plan."], time: "10:42", status: "queued" },
  ],
  erased: [
    { kind: "tomb", text: "erased on 23 Nov by Dana" },
    { kind: "tomb", text: "erased on 23 Nov by Dana" },
    { kind: "tomb", text: "erased on 23 Nov by Dana" },
    { kind: "system", text: "10:30 · the team channel was erased" },
  ],
  notSent: [{ kind: "person", parts: ADD_PRO, time: "10:42", status: "not-sent" }],
  refused: [
    { kind: "person", parts: [{ mention: "Ada" }, " publish the pricing page."], time: "10:42" },
    { kind: "agent", agent: "Reception", agentId: "reception", state: "idle", time: "10:42", parts: ["I did not start a request for this message: the reception may not start one now."] },
  ],
  unmatched: [
    { kind: "person", parts: [`${AT}Dora add the Pro plan to the pricing page.`], time: "10:42" },
    { kind: "agent", agent: "Reception", agentId: "reception", state: "idle", time: "10:42", parts: ["I found no agent named Dora in this project, so I made no plan. The mention stayed as plain text."] },
  ],
  hidden: [{ kind: "person", parts: ADD_PRO, time: "10:42" }],
  drafts: {
    notSent: `${AT}Ada add the Pro plan to the pricing page.`,
    tooLong: `${AT}Ada ${LONG}${LONG}${LONG}...`,
    queueFull: `${AT}Ada add the launch date to the pricing page.`,
  },
};

/** One state: a figure with its caption and the block inside an element of class wb-blk (the gallery's own cell, as gallery.js draws it). */
function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: caption }));
}

const none = () => {};
const HANDLERS = {
  onTab: none, onJumpNew: none, onHandle: none, onDay: none, onSearch: none, onOpenLine: none, onBackToToday: none, onRetry: none, onCopy: none,
  onErase: none, onSend: none, agentHref, agentLook,
};
const grows = [];

/** One panel with the default data and the changes a state asks for. */
function panel({ view = "open", tab = "feed", feed = {}, team = {} } = {}) {
  const block = createFeed(HANDLERS);
  block.set({
    view, tab, newCount: 3,
    feed: { state: "ready", days: FEED.days, day: "today", search: "", heading: "Today", lines: FEED.lines, ...feed },
    team: { items: TEAM.items, draft: "", ...team },
  });
  grows.push(block.team.grow);
  return block.el;
}

function feedCell(state, caption, options) {
  return cell(state, caption, h("div", { class: "wb-gal-w868 wb-gal-froom wb-gal-feedh" }, panel(options)));
}

/** The team channel's column alone in its card, as the boards draw each state of the channel. */
function teamCell(state, caption, model) {
  const team = createTeam(HANDLERS);
  team.set({ items: [], draft: "", ...model });
  grows.push(team.grow);
  const card = h("section", { class: "pui-card wb-blk-feed is-open", role: "region", "aria-label": "Team channel" }, h("div", { class: "wb-blk-feed-cols is-one" }, team.el));
  return cell(state, caption, h("div", { class: "wb-blk-feed-wrap wb-gal-w408 wb-gal-feedh" }, card));
}

function lineList(lines) {
  return h("ul", { class: "pui-list wb-blk-feed-list" }, ...lines.map((line) => feedLine(line, { onOpen: none, agentLook })));
}

function nameRow(word, link) {
  return h("div", { class: "wb-gal-frow" }, feedAvatar("Ada", "working", { agentLook, id: "ada" }), link, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: word }));
}

function nameLink(agent, extra = "") {
  return h("a", { class: `wb-blk-t-name wb-blk-name-link${extra}`, href: agentHref(agent), text: agent });
}

function markRow(agent, state, word) {
  return h("div", { class: "wb-gal-frow" }, feedAvatar(agent, state, { agentLook, id: agent.toLowerCase() }), h("span", { class: "wb-blk-t-name wb-blk-name-link", text: agent }),
    word === undefined ? stateWord(state) : h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: word }));
}

function parts(col) {
  const tabs = createTabs(none);
  tabs.select("feed");
  const tools = createTools({ onDay: none, onSearch: none });
  tools.set({ days: FEED.days, day: "today" });
  tools.el.classList.add("wb-gal-bare");
  const handles = [feedHandle("open", none), feedHandle("closed", none)];
  handles.forEach((handle) => handle.classList.add("wb-gal-static"));
  const doing = [FEED.lines[0], { ...FEED.lines[1], text: "opened · effect · Post the pricing launch" }];
  const messages = [FEED.lines[2], FEED.lines[4], FEED.lines[3], FEED.lines[5]];
  col.append(
    cell("ub-05/part-tabs", "Tabs on the computer: Feed selected, Team, Replay", tabs.el),
    cell("ub-05/part-pill", "Pill \"N new\" after the tabs (Replay always shown, no clock button)", h("div", { class: "wb-gal-inline" }, newPill(3, none))),
    cell("ub-05/part-tools", "Day picker and search field", h("div", { class: "wb-gal-w486" }, tools.el)),
    cell("ub-05/part-handles", "Panel handles: \"Hide the feed\", \"Show the feed\"", h("div", { class: "wb-gal-inline wb-gal-pad" }, ...handles)),
    cell("ub-05/part-line-doing", "Feed line: doing-now, and decision", h("div", { class: "wb-gal-w868" }, lineList(doing))),
    cell("ub-05/part-line-messages", "Feed line: a message in each kind, the kind badge in its colour", h("div", { class: "wb-gal-w868" }, lineList(messages))),
    cell("ub-05/part-name-link",
      "Agent name link: rest, hover, focus-visible. The name keeps its own weight, in the one link colour (--wb-link: #1A56C4 light, #A8C7FA dark) with a solid 1 px underline in the same colour, 2 px below; hover thickens the underline to 2 px; focus-visible draws the ring; a visited name has no other colour. Every other text link (the request link, task titles, Show the whole reply) uses the same colour and underline; buttons, tabs, chips and badges never do. In a row that is already a button the name is a span with the same look and the row stays the one target; in a sentence each name is its own link and the arrow is not. The avatar before it is not part of the link.",
      h("div", { class: "wb-blk-panel wb-gal-fpanel" },
        nameRow("rest", nameLink("Ada")),
        nameRow("hover", nameLink("Ada", " wb-gal-fhover")),
        nameRow("focus-visible", nameLink("Ada", " is-focus")),
        nameRow("inside a button row: a span, the row is the target", h("span", { class: "wb-blk-t-name wb-blk-name-link", text: "Ada" })),
        h("div", { class: "wb-gal-frow" }, feedAvatar("Ada", "working", { agentLook, id: "ada" }), nameLink("Ada"), h("span", { class: "wb-blk-t-name", text: "→" }),
          feedAvatar("Clara", "working", { agentLook, id: "clara" }), nameLink("Clara"), h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "in a sentence" })))),
    cell("ub-05/part-avatar-mark",
      "Avatar state mark (32 px, the size where the avatar leads a row; a name in a meta line uses the 20 px avatar; the bust is the renderer's 20 × 20 avatar with its bottom rounded in the art, at 30 px (1.5x, crisp on a 2x screen) with no frame, centred in the 32 px box, never clipped): a small square over the avatar's top-right corner, 8 px, at the head's top-right corner, radius 2 px, in the status square's colour for the agent's state now: working --pui-success, waiting for you solid --pui-warn, held and not accepted the outline style in --pui-warn, queued, idle and off --pui-muted, and a muted outline while the state is not read yet. A 2 px ring in the surface behind it (--wb-raised, or --wb-sunken on a hovered or selected row) keeps it readable in both themes. The avatar is named \"<agent>, <state>\" for screen readers and has a tooltip; colour is never the only carrier. It is on every avatar, in a drawer's timeline entries too, where it shows the state the entry records, the same as the state word, which stands in its colour with no square before it. Owl: its own 20 × 20 bust, new art: the mascot's bust (ear tufts, dark wings, lighter belly with wave marks, small yellow beak) with the favicon's ringed eyes and a rounded bottom, at 2x in the same frame with a neutral tint.",
      h("div", { class: "wb-gal-stack" },
        h("div", { class: "wb-blk-panel wb-gal-fpanel" },
          markRow("Ada", "working"), markRow("Bruno", "waiting"), markRow("Clara", "held"), markRow("Ada", "queued"), markRow("Clara", "idle"), markRow("Bruno", "off"),
          markRow("Ada", "not-accepted", "not accepted (the project's state, not an agent's)"), markRow("Clara", "loading")),
        h("div", { class: "wb-blk-panel wb-gal-fpanel wb-gal-sunken" },
          h("div", { class: "wb-gal-frow" }, feedAvatar("Ada", "working", { agentLook, id: "ada", sunken: true }), h("span", { class: "wb-blk-t-name wb-blk-name-link", text: "Ada" }),
            h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "working, on the sunken fill of a hovered row: the ring takes that fill" }))))),
  );
}

/** The section's states, in the boards' order: UB-05, then UB-05b. */
export function ub05(col) {
  const hidden = h("div", { class: "wb-gal-fworld" }, panel({ view: "hidden" }));
  col.append(
    feedCell("ub-05/open-feed", "Open: the Feed and Team tabs, both showing the two columns, Feed selected: the Feed on the left with the day picker and the search field, the Team on the right"),
    feedCell("ub-05/closed", "Closed: one line high, the marquee", { view: "closed" }),
    cell("ub-05/hidden", "Hidden: the handle alone, \"Show the feed\"", hidden),
    feedCell("ub-05/no-match", "Search with no match", { feed: { search: "pricing grid", lines: [] } }),
    feedCell("ub-05/loading", "Loading", { feed: { state: "loading", lines: [] } }),
    feedCell("ub-05/empty-day", "Empty day: the chosen day holds no line (activity REQ-53, REQ-30; brief SCREEN-6 states; copy approved by the maintainer 2026-12-01)",
      { feed: { day: "yesterday", heading: "Yesterday", lines: [] } }),
    feedCell("ub-05/filtered", "Filtered out: the side list's state filter hides every line, so the note takes the place of the empty state (activity REQ-30; copy approved by the maintainer 2026-12-01)",
      { feed: { filter: "waiting for you", lines: [] } }),
    feedCell("ub-05/older-day", "Older day: the day picked by its date; no doing-now line, with the note that they are kept for today and yesterday (activity REQ-36, EDGE-26, REQ-53; copy approved by the maintainer 2026-12-01)",
      { feed: { days: FEED.olderDays, day: "2026-11-24", heading: "Mon 24 Nov", older: true, lines: FEED.older } }),
    feedCell("ub-05/not-accepted", "Not accepted: the last lines it read, dimmed, and the band with the command to copy; no new day is read (activity EDGE-10; copy approved by the maintainer 2026-12-01)",
      { feed: { lines: [FEED.lines[0], { ...FEED.lines[6], repeat: undefined }], notAccepted: { command: FEED.command } } }),
    feedCell("ub-05/read-failed", "Read failed: the feed could not read the day (activity REQ-53; copy approved by the maintainer 2026-12-01)", { feed: { state: "error", lines: [] } }),
  );
  parts(col);
  col.append(
    feedCell("ub-05/open-team", "Open: the Feed and Team tabs, Team selected: the Team on the left, the Feed with the day picker and the search field on the right", { tab: "team" }),
    teamCell("ub-05/team-empty", "Empty: no message yet, the words of the brief; the composer is ready", {}),
    teamCell("ub-05/team-erased", "Erased: the erased lines stay as tombstones with the day and who erased them; the channel is otherwise empty", { items: TEAM.erased }),
    teamCell("ub-05/team-not-sent", "Error, not sent: the service is unreachable; the line is marked not sent and the text stays in the composer",
      { items: TEAM.notSent, error: "not-sent", draft: TEAM.drafts.notSent }),
    teamCell("ub-05/team-too-long", "Error, too long: the text stays in the composer and the note says so", { error: "too-long", draft: TEAM.drafts.tooLong }),
    teamCell("ub-05/team-refused", "Error, the reception may not start: the refusal in the channel, in the reception’s own line", { items: TEAM.refused }),
    teamCell("ub-05/team-service-refused", "Error, the service refused the line: its own sentence, then that the text is kept below; the text stays in the composer",
      { error: { said: "Your message is too long: it has 9,120 characters and the limit is 8,000. Nothing was done." }, draft: TEAM.drafts.tooLong }),
    teamCell("ub-05/team-queue-full", "Error, 20 lines already wait: the words of the brief in a note, nothing was stored and the text stays in the composer",
      { error: "queue-full", draft: TEAM.drafts.queueFull }),
    teamCell("ub-05/team-unmatched", "Unmatched mention: the name shows as plain text, not a chip, and the reception’s reply names it", { items: TEAM.unmatched }),
    teamCell("ub-05/team-composer-hidden", "Composer hidden: the page’s permissions withhold sending, so the channel can be read and nothing can be written",
      { items: TEAM.hidden, canSend: false }),
  );
  // the fields grow to their text once the page has laid them out
  if (typeof requestAnimationFrame === "function") requestAnimationFrame(() => grows.forEach((grow) => grow()));
}
