// @ts-check
// The fictional setup read of SCREEN-24's boards (s24-c, s24-p): Northwind site with its required parts done, so the guide opens on Connections; there the
// communication channels and the sources are done, the integrations and the phone pairing still to do; the four parts of Agents' work are not done
// (agent-chains not available yet); the quick conversation answers. The parts' texts are the interface's and the commands the runtime's, as the boards
// write them. Every name is made up.

/** @typedef {import("../js/blocks/guide-model.js").Part} Part */
/** @typedef {import("../js/blocks/guide-model.js").Lane} Lane */

const P = "--project northwind-site";

/** The parts in the runtime's order. @type {Part[]} */
export const PARTS = [
  { id: "project", title: "Project", required: true, state: "done", text: "The project’s configuration exists and is accepted.",
    commands: [{ label: "Accept the configuration", command: `openhora accept-config ${P}` }] },
  { id: "areas", title: "Areas", required: true, state: "done", text: "The configuration lists at least one area.",
    commands: [{ label: "Add an area", command: `openhora add-area marketing ${P}` }] },
  { id: "agents", title: "Agents", required: true, state: "done", text: "At least one agent works in an area.",
    commands: [{ label: "Add an agent", command: `openhora add-agent bruno --area marketing ${P}` }] },
  { id: "channels", title: "Communication channels", required: false, state: "done", text: "Telegram is running; WhatsApp is paused.",
    commands: [{ label: "Start a channel", command: `openhora channel start whatsapp ${P}` }], link: "Open the Reception’s channels" },
  { id: "integrations", title: "Integrations", required: false, state: "to-do", text: "Each requirement class has a provider.",
    commands: [{ label: "Store a credential in the secret store", command: "openhora secret set main-key" }], link: "Open the control room’s Connections tab" },
  { id: "sources", title: "Sources", required: false, state: "done", text: "The Archive lists at least one source.",
    commands: [{ label: "Add a source", command: `openhora source add brand-guide ${P}` }], link: "Open the Archive’s sources" },
  { id: "phone-pairing", title: "Phone pairing", required: false, state: "to-do", text: "At least one phone is paired.",
    commands: [{ label: "Open the service to the local network", command: `openhora serve ${P} --lan` }], link: "Open the control room’s Phones section" },
  { id: "profiles", title: "Profiles", required: false, state: "to-do", text: "Every agent has a profile.",
    commands: [{ command: null, sentence: "No command is shown for this step: the profile file’s path cannot be written safely." }], link: "Open an agent’s Profile tab" },
  { id: "delegations", title: "Delegations", required: false, state: "to-do", text: "A delegation is in force for the project.",
    commands: [{ label: "List the delegations of an agent", command: "openhora delegations --agent ada" }] },
  { id: "autonomous-mode", title: "Autonomous work mode", required: false, state: "to-do", text: "A consent for the autonomous work mode is recorded.",
    commands: [{ label: "Widen an agent’s mode", command: "openhora set-mode ada autonomous" }] },
  { id: "agent-chains", title: "agent-chains", required: false, state: "not-available-yet", text: "A messaging profile holds the group agent-chains.",
    reason: "No messaging profile exists in this project yet." },
];

/** The quick conversation block, answering. @type {Lane} */
export const LANE = {
  state: "answering", route: "provider-one", model: "example-model-a",
  leaves: [
    "The agent’s profile and the newest part of its conversation.",
    "Its working memory: its tasks, their state and what they wait for.",
    "Memory items and the passages of sources that the search finds.",
  ],
  retention: "The route keeps requests for 30 days.",
  command: { label: "Turn it off for the whole project", command: `openhora lane-off ${P}` },
};

/** Where each part's link and its tour go on the screens page: the section of the screen the board links to. @type {Record<string, string>} */
export const LINKS = { "channels": "#screen-12", "integrations": "#screen-20", "sources": "#screen-13", "phone-pairing": "#screen-20", "profiles": "#screen-04" };
export const TOUR = "#screen-25";
