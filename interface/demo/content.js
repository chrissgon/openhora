// The words and the numbers of the demo world: the screens' one fictional dataset (onboarding REQ-39; demo/screens-data.js): three projects,
// Northwind site, Harbor app and Atlas docs, their agents (Ada, Bruno and Clara beside each project's Reception), their requests, the documents,
// profiles, sources and reminders they hold, and the story of the request "Add the pricing page". Everything here is invented: the site, the people
// ("Demo Person"), the costs and the post. The one exception is the skills list of the Control room, which is the workbench's own
// (fixtures/skills.json, from docs/inventory.md). An agent's key is the service's (lower-case); its profile gives the name it goes by. An age is in
// minutes before the world started.

export const PERSON = "Demo Person";

export const FLOWS = [
  { flow: "launch-page", title: "Launch a page", tasks: 2 },
  { flow: "fix-bug", title: "Fix a bug", tasks: 3 },
  { flow: "write-docs", title: "Write documentation", tasks: 2 },
];

/** The skills each pack holds in the demo, as an agent's profile lists them (`added.skills`): the skills the world's tasks run. */
export const PACK_SKILLS = {
  planning: ["biz-market-analysis"],
  engineering: ["eng-docs", "eng-implement", "eng-root-cause", "eng-unit-tests", "ops-pull-request"],
  content: ["mkt-messaging", "mkt-social-copy"],
  design: ["design-execute", "design-handoff"],
};

const STATE_MD = (name) => `# Workbench state

- Project: ${name}
- Docs in git: none
- Autonomy: milestones

## Decisions

- ${PERSON} chose the demo's fictional data: nothing here is a real project.
`;

/** An agent's profile as its owner wrote it: who it is, how it speaks and what it never does. */
const profile = (name, role, speaks, never) => `# ${name}\n\n## Role\n${role}\n\n## How it speaks\n${speaks}\n\n## Never\n${never}\n`;

const RECEPTION = profile("Reception", "Takes every request of the project, plans it and asks before anything leaves it.", "Short replies, plain words.",
  "Promises a date the team has not confirmed.");
const ADA = profile("Ada", "Builds and checks the pages and the app.", "Names the file and the line, and says what was not tested.", "Merges a change nobody reviewed.");
const BRUNO = profile("Bruno", "Writes the copy and the posts.", "Warm and short, one idea a sentence.", "Posts anything before it is approved.");
const CLARA = profile("Clara", "Designs the cards, the pages and the screens.", "Shows the choice and the reason in one line.", "Hands over a design without its sizes.");

export const PROJECTS = [
  {
    id: "3f9a1c07d2b4",
    name: "northwind-site",
    folder: "/home/demo/northwind-site",
    agents: [
      { name: "planning", pack: "planning", mode: "supervised", maxRuns: 12, maxUsd: 5, runs: 2, usd: 0 },
      { name: "ada", pack: "engineering", mode: "milestones", maxRuns: 8, maxUsd: 4, runs: 1, usd: 0, maxParallel: 2 },
      { name: "bruno", pack: "content", mode: "supervised", maxRuns: 6, maxUsd: 2, runs: 0, usd: 0.35 },
      { name: "clara", pack: "design", mode: "supervised", maxRuns: 6, maxUsd: 3, runs: 1, usd: 0, maxParallel: 3 },
    ],
    requests: [
      {
        id: 1, title: "Prepare the pricing copy and cards", flow: "launch-page", state: "done", ago: 240,
        tasks: [
          { id: 2, key: "pricing-copy", title: "Write the pricing copy", skill: "mkt-messaging", agent: "bruno", state: "done", ago: 235, text: "Write the copy of the three pricing plans." },
          { id: 3, key: "pricing-cards", title: "Design the pricing cards", skill: "design-handoff", agent: "clara", state: "done", after: ["pricing-copy"], ago: 235, text: "Design the pricing cards in three sizes." },
        ],
      },
    ],
    runs: [
      { task: 2, status: "ok", ending: "done", ago: 150, minutes: 4, tokens: 18200 },
      { task: 3, status: "ok", ending: "done", ago: 100, minutes: 7, tokens: 24100 },
    ],
    pending: [],
    messages: [
      { id: 1, role: "user", text: "Prepare the pricing copy and cards", ago: 242 },
      { id: 2, role: "assistant", text: "Recorded as request 1. The planning agent planned it from the flow launch-page. The plan was approved.", task: 1, ago: 241 },
    ],
    docs: [
      { path: "docs/workbench/state.md", owner: null, agent: null, kind: "markdown", ago: 50, text: STATE_MD("northwind-site") },
      { path: "docs/design/pricing-cards.md", owner: "design-handoff", agent: "clara", kind: "markdown", ago: 50, text: "# Pricing cards\n\n- Status: draft\n\n| Plan | Price a month | Card |\n|---|---|---|\n| Starter | $9 | small |\n| Team | $29 | medium, marked as the usual choice |\n| Studio | $79 | large |\n" },
      { path: "docs/marketing/pricing-copy.md", owner: "mkt-messaging", agent: "bruno", kind: "markdown", ago: 60, text: "# Pricing copy\n\n- Status: draft\n- Starter: for one person who keeps a small site.\n- Team: for a team that edits the site together.\n- Studio: for a studio that runs sites for others.\n" },
      { path: "docs/brand/voice.md", owner: "brand-voice", agent: null, kind: "markdown", ago: 4000, text: "# Voice of Northwind\n\n- Plain and warm, never loud.\n- Prices are written with the currency sign and no decimals when they are round.\n- One exclamation mark per post, at most.\n" },
    ],
    profiles: { planning: RECEPTION, ada: ADA, bruno: BRUNO, clara: CLARA },
    // a change the Reception proposed to its own profile, open until the person accepts or rejects it
    proposals: { planning: { text: RECEPTION + "- Answers a question about prices only from the pricing copy.\n", by: "agent:planning", ago: 30 } },
    sources: [
      { id: "pricing-plans", origin: "pricing-plans.csv", description: "The three plans and their prices, a month and a year.", ago: 300,
        text: "plan,month,year\nStarter,9,90\nTeam,29,290\nStudio,79,790\n" },
    ],
    // a reminder that waits (due in two hours) and one that went unsent (due half an hour ago), for the person's own Telegram chat
    reminders: [
      { id: 1, in: 120, status: "open", text: "Check the pricing page on a phone before the launch." },
      { id: 2, in: -30, status: "missed", why: "late", text: "Send the new prices to the support team." },
    ],
  },
  {
    id: "a84e6b2f0c19",
    name: "harbor-app",
    folder: "/home/demo/harbor-app",
    agents: [
      { name: "planning", pack: "planning", mode: "supervised", maxRuns: 10, maxUsd: 4, runs: 1, usd: 0 },
      { name: "ada", pack: "engineering", mode: "supervised", maxRuns: 6, maxUsd: 3, runs: 1, usd: 0, maxParallel: 4 },
      { name: "clara", pack: "design", mode: "supervised", maxRuns: 6, maxUsd: 3, runs: 0, usd: 0 },
    ],
    // Ada holds all four of her slots: the oldest task runs and three wait for the person (PAR-7)
    requests: [
      {
        id: 1, title: "Document the offline mode", flow: "write-docs", state: "planned", ago: 180,
        tasks: [
          { id: 2, key: "draft-offline", title: "Draft the offline section", skill: "eng-docs", agent: "ada", state: "running", ago: 175, text: "Write the section that explains what the app does with no network." },
          { id: 3, key: "write-examples", title: "Write the sync examples", skill: "eng-docs", agent: "ada", state: "waiting", ago: 175, text: "Write three examples of a change made offline and synced later." },
          { id: 4, key: "list-conflicts", title: "List the conflict cases", skill: "eng-docs", agent: "ada", state: "waiting", ago: 175, text: "List what the app does when two phones changed the same item." },
          { id: 5, key: "update-changelog", title: "Update the changelog", skill: "eng-docs", agent: "ada", state: "waiting", ago: 175, text: "Add the offline mode to the changelog of the next version." },
        ],
      },
    ],
    runs: [
      { task: 2, status: "running", ending: null, ago: 12, minutes: 0, tokens: null },
      { task: 3, status: "ok", ending: "done", ago: 40, minutes: 6, tokens: 21400 },
      { task: 4, status: "ok", ending: "done", ago: 30, minutes: 5, tokens: 16800 },
      { task: 5, status: "ok", ending: "done", ago: 20, minutes: 3, tokens: 9300 },
    ],
    pending: [
      {
        id: 1, kind: "review", task: 3, agent: "ada", ago: 35, run: 2, title: "eng-docs: done",
        body: "- Examples: `docs/offline-examples.md` (Status: draft)\n- Three examples: a change made offline, two changes made offline in a row, and one made while the sync runs.\n- Next: the examples are run\n",
        returned: [{ class: "document", path: "docs/offline-examples.md" }],
      },
      {
        id: 2, kind: "review", task: 4, agent: "ada", ago: 25, run: 3, title: "eng-docs: done",
        body: "- Conflicts: `docs/offline-conflicts.md` (Status: draft)\n- Lists the three answers the app gives when two phones changed the same item.\n- Next: the section links to the list\n",
        returned: [{ class: "document", path: "docs/offline-conflicts.md" }],
      },
      {
        id: 3, kind: "review", task: 5, agent: "ada", ago: 15, run: 4, title: "eng-docs: done",
        body: "- Changelog: `docs/CHANGELOG.md` (Status: draft)\n- Adds one line for the offline mode under the next version.\n- Next: the version is chosen by the maintainer\n",
        returned: [{ class: "document", path: "docs/CHANGELOG.md" }],
      },
    ],
    messages: [
      { id: 1, role: "user", text: "Document the offline mode", ago: 182 },
      { id: 2, role: "assistant", text: "Recorded as request 1. The planning agent planned it from the flow write-docs. The plan was approved.", task: 1, ago: 181 },
    ],
    docs: [
      { path: "docs/workbench/state.md", owner: null, agent: null, kind: "markdown", ago: 40, text: STATE_MD("harbor-app") },
      { path: "docs/offline.md", owner: "eng-docs", agent: "ada", kind: "markdown", ago: 40, text: "# The offline mode\n\nThe app keeps every change made with no network and sends it when the network is back, oldest first.\n" },
    ],
    profiles: { planning: RECEPTION, ada: ADA, clara: CLARA },
    proposals: {},
    sources: [],
    reminders: [],
  },
  {
    id: "5c27d90e81fa",
    name: "atlas-docs",
    folder: "/home/demo/atlas-docs",
    agents: [
      { name: "planning", pack: "planning", mode: "supervised", maxRuns: 10, maxUsd: 4, runs: 1, usd: 0 },
      { name: "clara", pack: "design", mode: "supervised", maxRuns: 6, maxUsd: 3, runs: 0, usd: 0 },
    ],
    requests: [{ id: 1, title: "Name the getting-started guide", flow: null, state: "requested", ago: 70, tasks: [] }],
    runs: [],
    pending: [
      {
        id: 1, kind: "question", task: 1, agent: null, ago: 65, run: null, title: "planning: question",
        body: "Nothing was named yet: the reader is your decision.\n\n1. Which reader should the guide's name speak to first: new users or administrators? Recommended: new users, because they open the guide first.\n",
        returned: [],
      },
    ],
    messages: [
      { id: 1, role: "user", text: "Name the getting-started guide", ago: 72 },
      { id: 2, role: "assistant", text: "Recorded as request 1. The planning agent has a question before it can plan it.", task: 1, ago: 70 },
    ],
    docs: [{ path: "docs/workbench/state.md", owner: null, agent: null, kind: "markdown", ago: 70, text: STATE_MD("atlas-docs") }],
    profiles: { planning: RECEPTION, clara: CLARA },
    proposals: {},
    sources: [],
    reminders: [],
  },
];

// The story of the request "Add the pricing page" in northwind-site (the next request of the project and its two tasks).
export const STORY = {
  title: "Add the pricing page",
  flow: "launch-page",
  planTasks: [
    { key: "build-page", skill: "eng-implement", agent: "ada", title: "Build the pricing page", milestone: false, web: false, depends_on: [],
      text: "Build the pricing page: the three pricing cards, the copy of each plan and the questions people ask before they choose." },
    { key: "launch-post", skill: "mkt-social-copy", agent: "bruno", title: "Post the pricing launch on Telegram", milestone: true, web: false, depends_on: ["build-page"],
      text: "Write one short post that announces the pricing page, and stop at the gate to post it on Telegram." },
  ],
  review: {
    title: "eng-implement: done",
    body: "- Page: `docs/engineering/pricing-page.md` (Status: draft)\n- Built the pricing page: the cards of Starter, Team and Studio, the copy of each plan and five questions with their answers.\n- Next: mkt-social-copy writes the launch post\n- Open question: should the yearly price show the saving as a percentage or as an amount?\n",
    returned: [{ class: "document", path: "docs/engineering/pricing-page.md" }, { class: "state", path: "docs/workbench/state.md" }],
    doc: "# Pricing page\n\n- Status: draft\n- Cards: Starter ($9), Team ($29, the usual choice), Studio ($79)\n- Questions: five, with their answers\n- Yearly prices: two months free\n",
  },
  effect: {
    title: "Post the pricing launch on Telegram",
    account: "northwind-site",
    text: "Northwind site has a pricing page now: Starter, Team and Studio, each with what it holds. See it at northwind.example/pricing",
    doc: "# Launch post\n\n- Status: waiting for approval\n- Account: northwind-site\n\nNorthwind site has a pricing page now: Starter, Team and Studio, each with what it holds. See it at northwind.example/pricing\n",
  },
  acceptance: {
    body: "Both tasks of the request are done: the page is built and the post is published.\n\nAccept it to close the request.",
  },
};
