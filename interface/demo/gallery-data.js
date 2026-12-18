// The fictional data of the blocks' gallery: plain objects, nothing imported. Every name here is made up.

export const SCALE = {
  types: [
    { role: "Title", cls: "wb-blk-t-title", sample: "Waiting for you", spec: "Pixelify Sans 16/1.5 · 600" },
    { role: "Wordmark", cls: "wb-blk-t-wordmark", sample: "openhora", spec: "Space Grotesk 20/1.25 · 500 · −0.02em" },
    { role: "Section heading", cls: "wb-blk-t-section", sample: "Now", spec: "Inter 15/1.5 · 600" },
    { role: "Counter figure", cls: "wb-blk-t-fig", sample: "4", spec: "17/1.15 · 600" },
    { role: "Body", cls: "", sample: "Bruno needs you in Northwind site: effect", spec: "14/1.5 · 400" },
    { role: "Control", cls: "button", sample: "Answer", spec: "14/1.25" },
    { role: "Name", cls: "wb-blk-t-name", sample: "Ada", spec: "13/1.5 · 600" },
    { role: "Small", cls: "wb-blk-t-small", sample: "writing site/pricing.html · 3 min", spec: "12/1.5" },
    { role: "Micro", cls: "wb-blk-t-micro", sample: "main-key", spec: "11/1.3" },
    { role: "Badge", cls: "badge", sample: "effect", spec: "12/1.25" },
    { role: "Code", cls: "wb-blk-t-code", sample: "git show 9f2c4e7a1b0d", spec: "JetBrains Mono 12/1.5" },
    { role: "Reading", cls: "wb-blk-t-reading", sample: "The plan has three steps.", spec: "13/1.5" },
    { role: "World label", cls: "wb-blk-t-world-label", sample: "Clara", spec: "12/1.2" },
    { role: "World title", cls: "wb-blk-t-world-title", sample: "Reception", spec: "Pixelify Sans 12/1.2 · 600" },
  ],
  colours: [
    { group: "Library", prop: "--pui-bg", role: "background, on-colour" },
    { group: "Library", prop: "--pui-bg-muted", role: "muted background" },
    { group: "Library", prop: "--pui-bg-emphasis", role: "meter and tab track" },
    { group: "Library", prop: "--pui-text", role: "text" },
    { group: "Library", prop: "--pui-text-muted", role: "meta" },
    { group: "Library", prop: "--pui-muted", role: "idle square, field edge" },
    { group: "Library", prop: "--pui-border", role: "hairlines" },
    { group: "Library", prop: "--pui-theme", role: "brand pair, focus" },
    { group: "Library", prop: "--pui-success", role: "working, meter under 80%" },
    { group: "Library", prop: "--pui-warn", role: "waiting amber, meter from 80%" },
    { group: "Library", prop: "--pui-error", role: "failures, meter at 100%" },
    { group: "Aliases", prop: "--wb-raised", role: "raised surface" },
    { group: "Aliases", prop: "--wb-ground", role: "page ground" },
    { group: "Aliases", prop: "--wb-sunken", role: "sunken surface" },
    { group: "Mixes", prop: "--wb-ink-theme", role: "theme ink" },
    { group: "Mixes", prop: "--wb-ink-warn", role: "warning ink" },
    { group: "Mixes", prop: "--wb-ink-error", role: "error ink" },
    { group: "Mixes", prop: "--wb-tint-selected", role: "selected tint" },
    { group: "Mixes", prop: "--wb-tint-reserved", role: "reserved tint" },
    { group: "Closed list", prop: "--wb-kind-doing", role: "the world's doing kind" },
    { group: "Closed list", prop: "--wb-link", role: "the one link colour" },
  ],
  contrasts: [
    { pair: "text on raised", light: "21.00", dark: "17.74" },
    { pair: "muted on raised", light: "5.18", dark: "6.99" },
    { pair: "link on raised", light: "6.62", dark: "10.32" },
    { pair: "link on sunken", light: "6.02", dark: "8.54" },
    { pair: "bg on theme", light: "8.45", dark: "8.33" },
    { pair: "ink-warn on raised", light: "6.25", dark: "10.20" },
    { pair: "ink-error on raised", light: "8.73", dark: "6.88" },
  ],
  gaps: ["2px", "4px", "8px", "12px", "16px"],
  radii: [
    { value: "var(--pui-radius)", label: "10 px: controls, chips, badges, panels" },
    { value: "calc(var(--pui-radius) * 1.5)", label: "15 px: cards, plates, the phone sheet's top corners" },
    { value: "calc(var(--pui-radius) * 2)", label: "20 px: the live drawer" },
    { value: "9999px", label: "round: dots, meters, handle" },
  ],
};

export const TOPBAR = {
  projects: [{ id: "northwind-site", name: "Northwind site" }, { id: "harbor-app", name: "Harbor app" }, { id: "atlas-docs", name: "Atlas docs" }],
  selected: "northwind-site",
  longName: "Northwind site, the pricing launch and the spring catalogue",
  sets: {
    default: [
      { name: "main-key", unit: "usd", usdRecorded: 1.87, usdReserved: 0, runs: 0, limit: 4 },
      { name: "team-plan", unit: "runs", usdRecorded: 0.54, usdReserved: 0, runs: 5, limit: 12 },
    ],
    warn: [
      { name: "main-key", unit: "usd", usdRecorded: 3.4, usdReserved: 0, runs: 0, limit: 4 },
      { name: "team-plan", unit: "runs", usdRecorded: 0.22, usdReserved: 0, runs: 5, limit: 12 },
    ],
    error: [
      { name: "main-key", unit: "usd", usdRecorded: 4, usdReserved: 0, runs: 0, limit: 4 },
      { name: "team-plan", unit: "runs", usdRecorded: 0.12, usdReserved: 0, runs: 0, limit: 0 },
    ],
    unknown: [
      { name: "main-key", unit: "usd", usdRecorded: 1.87, usdReserved: 0, runs: 0, limit: null },
      { name: "team-plan", unit: "runs", usdRecorded: 0.54, usdReserved: 0, runs: 5, limit: null },
    ],
    reserved: [
      { name: "main-key", unit: "usd", usdRecorded: 2.37, usdReserved: 0.5, runs: 0, limit: 4 },
      { name: "team-plan", unit: "runs", usdRecorded: 0, usdReserved: 0, runs: 5, limit: 12 },
    ],
  },
  live: { usdPerMin: 0.04, tokPerMin: 18000 },
  notLive: 2,
  settings: { mode: "dark", bubbles: "important", daylight: "automatic", sound: false, seasons: true, storage: "ok", lan: false, disabled: false },
};

export const INBOX = {
  now: "2026-12-17T12:00:00Z",
  chosen: "northwind-site",
  items: [
    {
      id: 11, project: "northwind-site", projectName: "Northwind site", kind: "effect", title: "Post the pricing launch on Telegram", agent: "bruno", createdAt: "2026-12-17T11:00:00Z",
      content: {
        label: "Exact content of the publish (what will be sent):", name: "Exact content of the publish",
        text: "Telegram · Northwind channel\nThe pricing page is live: three plans, one clear price list. northwind.example/pricing",
        actions: [["approved", "Approve this content"], ["rejected", "Reject"]],
      },
    },
    { id: 12, project: "northwind-site", projectName: "Northwind site", kind: "question", title: "Which plans go on the pricing page?", agent: "ada", createdAt: "2026-12-17T11:57:00Z" },
    { id: 21, project: "harbor-app", projectName: "Harbor app", kind: "review", title: "Review the release notes for 2.4", agent: "clara", createdAt: "2026-12-17T10:00:00Z" },
    { id: 31, project: "atlas-docs", projectName: "Atlas docs", kind: "plan", title: "Move the guides to the new layout", agent: "ada", createdAt: "2026-12-17T11:35:00Z" },
  ],
};

// The live section's decisions: every one carries the content its card shows, so each row can open into its card.
export const LIVE_INBOX = {
  now: "2026-12-17T12:00:00Z",
  chosen: "northwind-site",
  items: [
    INBOX.items[0],
    {
      id: 12, project: "northwind-site", projectName: "Northwind site", kind: "question", title: "Which plans go on the pricing page?", agent: "ada", createdAt: "2026-12-17T11:57:00Z",
      content: { label: "The question:", name: "The question", text: "Which plans go on the pricing page?\nstarter, team and studio, or only the first two?", actions: [["answered", "Answer"], ["skipped", "Not now"]] },
    },
    {
      id: 21, project: "harbor-app", projectName: "Harbor app", kind: "review", title: "Review the release notes for 2.4", agent: "clara", createdAt: "2026-12-17T10:00:00Z",
      content: { label: "The release notes:", name: "The release notes", text: "version 2.4 adds offline mode and fixes the sync of shared lists.", actions: [["approved", "Approve"], ["rejected", "Reject"]] },
    },
    {
      id: 31, project: "atlas-docs", projectName: "Atlas docs", kind: "plan", title: "Move the guides to the new layout", agent: "ada", createdAt: "2026-12-17T11:35:00Z",
      content: { label: "The plan:", name: "The plan", text: "1. move the guides\n2. fix the links\n3. check the search", actions: [["approved", "Approve"], ["rejected", "Reject"]] },
    },
  ],
};

// The fixed look of each fictional agent, so its bust is the same on every load: what the office's lookFor(name) gives for "Ada", "Bruno" and "Clara" (the same look the canvas draws), written out so the gallery needs no import of it.
export const LOOKS = {
  ada: { skin: "#7a4a2b", hair: "#1d1d22", hairStyle: "side_part", eyes: "#6b5b8c", top: "#39c68b", topAccent: "#94dbbe", topStyle: "sweater", bottom: "#2b3445", shoes: "#e8e6e0", accessory: "glasses", accessoryColor: "#2e7d6b", lanyard: null, look: "f", facialHair: "none", bottomStyle: "shorts" },
  bruno: { skin: "#c98f5f", hair: "#1d1d22", hairStyle: "mohawk", eyes: "#252a33", top: "#c68239", topAccent: "#dbb994", topStyle: "blouse", bottom: "#4a5a6a", shoes: "#e8e6e0", accessory: "none", accessoryColor: "#2e7d6b", lanyard: null, look: "f", facialHair: "none", bottomStyle: "shorts" },
  clara: { skin: "#f1c9a5", hair: "#2a1b14", hairStyle: "pigtails", eyes: "#5a3a22", top: "#84c639", topAccent: "#badb94", topStyle: "shirt_tie", bottom: "#232834", shoes: "#20222a", accessory: "earrings", accessoryColor: "#2b2f3a", lanyard: null, look: "m", facialHair: "mustache", bottomStyle: "shorts" },
};
