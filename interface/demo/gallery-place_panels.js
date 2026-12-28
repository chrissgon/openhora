// The gallery's section of the place panels (UB-18): every state the boards UB-18, UB-18b, UB-18c, UB-18d and UB-18e draw, with their captions, built
// once for the dark column and again for the light one. The data is fictional and lives here; the blocks reach nothing.

import { h } from "../js/dom.js";
import { createPlacePanel, section, kv, badge, command, leaves, failure, emptyBlock } from "../js/blocks/place-panel.js";
import { channelView } from "../js/blocks/place-channel.js";
import { deliveryWords } from "../js/app/models/delivery.js";
import { archiveView } from "../js/blocks/place-archive.js";
import { newSourceView } from "../js/blocks/place-new-source.js";
import { sourceView } from "../js/blocks/place-source.js";
import { boardView } from "../js/blocks/place-board.js";
import { instructionsView, heldFilesView, routinesView, videosView } from "../js/blocks/place-forms.js";
import { remindersView, reminderFormView } from "../js/blocks/place-reminders.js";
import { dropZone } from "../js/blocks/dropzone.js";
import { LOOKS } from "./gallery-data.js";

/** The boards' captions, verbatim, by state: UB-18, UB-18b, UB-18c, UB-18d and UB-18e, in their order. */
const CAPTIONS = {
  "ub-18/head": "Panel head, the default: the panel's title (its data: a platform, a source id, a room, or the place's word) and Close at the right, in the card header with no fill. Escape closes the drawer",
  "ub-18/head-back": "Panel head opened from another panel: “Back to <opener>” on its own line above the title (a source over the Archive panel; a card or a task over a room board). Escape goes back to the opener first, then closes the drawer",
  "ub-18/long-title": "A long title is cut with an ellipsis; its whole value shows in the one tooltip on hover and on keyboard focus (here, focus), closed with Escape",
  "ub-18/focus-close": "Keyboard focus on Close: the ordinary ring, 2 px, 2 px away",
  "ub-18/section": "A section of a panel: its title with the count right after it, a muted line saying what it holds, then its rows; a 1 px rule and 12 px separate it from the one above. Details are a key and value list, values cut with an ellipsis",
  "ub-18/leaves": "What leaves this machine: the runtime's fixed text for the platform or the source type, as two bulleted lists (fictional text here)",
  "ub-18/command": "A command to copy (the Copy field of block 9): the runtime's ready string, shown whole, wrapping onto the next line; Copy, then “Copied” for 2 seconds",
  "ub-18/read-failed": "A read that failed: the panel's own failure notice with the service's message, else “This could not be read.”, and Try again; no part of the panel is drawn from old data",
  "ub-18/withheld": "A write control the page's permissions withhold is not drawn at all (here the Archive with no New source); a routine's Pause and Cancel are never withheld",
  "ub-18/phone-sheet": "On the phone the same panel is the bottom sheet: the grip “Panel size, half” (or full) above the same head; the sheet keeps its grip when collapsed",
  "ub-18/in-place-channel": "On a computer at 900 px: the Telegram row of the Places tab chosen (Tab to it, Enter), so the channel panel opens in the right drawer at #/p/<id>/object/channel/telegram; the agent rail, in the column at the right edge, and the list at the left edge stay; the drawer floats over the world, 8 px left of the column. The body scrolls inside the drawer. The channel objects in the Reception are not exported yet, so the Reception shows none",
  "ub-18/in-place-archive": "On a computer: the Archive's label tab chosen in the world, so the Archive panel opens at #/p/<id>/object/archive/sources; the Archive room is not exported yet (captioned in the art, never drawn by hand), so the camera shows the Reception beside where it stands. The list shows its Rooms tab",
  "ub-18/in-place-phone-half": "On the phone at 390 px: the same panel in the bottom sheet at half (a channel, a source and a room board open at half); the world stays live above it. The body scrolls inside. The agent row stands at the foot of the world, on the line where the zoom buttons stand (this frame draws no zoom group, so the row stands 16 px from the right edge, 16 px above the sheet).",
  "ub-18/in-place-phone-full": "On the phone: the reminders panel in the sheet at full (a form or a long list: the Archive, the long forms and the reminders open at full, phone REQ-57); the world under it is inert, and the agent row is hidden with the world group. The body scrolls inside",
  "ub-18/channel-running": "Running, the default (SCREEN-12): Details, Commands, What leaves this machine, Senders with the link to the holders table, Widening with the link to the Connections tab, and the Interpreter line, in the regions' order. The body scrolls inside",
  "ub-18/channel-long-focus": "Long text and keyboard focus: a long masked reason wraps whole; a long profile name wraps whole in its Widening row; focus on the link to the Connections tab",
  "ub-18/channel-stopped": "Stopped: the meaning sentence of the exit code and the start command, because nothing restarts a bridge by itself; Copy pressed, “Copied”",
  "ub-18/channel-paused": "Paused: the masked reason and the time the pause began (here days ago, EDGE-7), and the mend command (for an unofficial WhatsApp device, the pairing command)",
  "ub-18/channel-not-started": "Not started: the service runs without this platform in --messaging, so the state is “not started” and the command starts it",
  "ub-18/channel-not-by-service": "Not started by this service (EDGE-54): a bridge started by hand is not seen; the sentence says so and that the start command exits with code 4 while that bridge holds the platform",
  "ub-18/channel-empty": "Empty: no sender is listed, so the senders table gives way to the sentence; the bridge skips this channel. The interpreter does not read it",
  "ub-18/channel-error": "Error: the channel read failed; the failure notice with the service's message and Try again",
  "ub-18/channel-undelivered": "Not delivering: the app says it did not deliver some messages; a warning note for each failure comes first in Details",
  "ub-18/channel-undelivered-older-service": "Not delivering, on a service without the channel read: the warning notes stand above the one neutral line",
  "ub-18/archive-default": "Default (SCREEN-13): the head holds the title, New source and Close; under it Sources with its count, a Search sources field, every source with its status and last activity; a row opens the source panel with “Back to Archive”",
  "ub-18/archive-empty": "Empty: no source yet; the sentence points to New source in the head, the terminal command stays under it, and New source is still offered (EDGE-2)",
  "ub-18/archive-no-new-source": "New source hidden: the page's permissions withhold sources, so New source is not drawn; the list stays, and a row still opens its source panel. Keyboard focus on a row",
  "ub-18/archive-search": "Search filled: “pricing” in the Search sources field, between Sources and the list; the list holds the sources whose short name, description or file name match, and the count reads 1 of 4. It filters in the page, with no request. Not drawn in the empty Archive",
  "ub-18/archive-no-match": "Search with no match: the sentence names the text and Clear search puts the whole list back",
  "ub-18/archive-added": "After an add: the line “Source added: launch-plan.” above the list and the new row marked just added (as the Reminders panel marks its new reminder); the default panel (the cell before) carries neither",
  "ub-18/archive-more-than-24": "More than 24 sources (EDGE-34), New source still in the head: the Archive room draws 24 objects; the panel lists all 30, its count on the heading and one muted line saying so. A long id is cut with an ellipsis and shows whole in its tooltip. The body scrolls inside",
  "ub-18/archive-removed-open": "Removed, open: after the list a row Removed with its count, closed by default; open, it lists the removed sources, each muted with its name, the day it was removed and Restore, as the Reminders panel lists its forgotten ones. When nothing is removed the row is not drawn",
  "ub-18/archive-after-remove": "After Remove from Archive on the source panel: the panel returns to the list with the line “brand-guide was removed.” and Undo above it, as Source added is drawn; Removed 1 stays closed under the list. There is no confirm dialog, since Undo and Restore bring it back",
  "ub-18/archive-all-removed": "Every source removed: Sources reads 0 and the empty sentence stands, as when there was never a source; the row Removed with its count (4) stays under it, closed, so every one can be restored",
  "ub-18/new-source-where": "Where is it?, none chosen (opened from New source in the head): “Back to sources”, the title, and four places, 2 by 2; nothing is typed, the source is picked from where it lives. A card is a button; choosing one selects it with the theme border and shows its picker under the cards",
  "ub-18/new-source-files": "This computer, several files (the drop zone reads “Drop files here or click to choose” and takes several files at once): the box stays so more can be added; under it one row per file with its icon, name, size, its short name with the small edit button (as the Drive rows) and Remove. A file that is refused (too large, a type that cannot be read) is its row with a red edge and the reason, and is not counted; the foot counts the others and adds them in one go. With one file the one-file state below stands instead",
  "ub-18/new-source-one-file": "This computer, one file chosen: the box stays (it takes more files) and holds the file row; with one file the short name is filled from the file name, with its help line under the field and the same text in the (i) tooltip; then “Add source”. The several-files state is the cell above",
  "ub-18/new-source-refused": "Error: Add refused; the service's sentence under the field it names, the edge red, what was typed kept (EDGE-45)",
  "ub-18/new-source-phone": "On the phone: the same view in the bottom sheet at full height; the four places in one column, each with its icon, name and muted line",
  "ub-18/drive-two": "Google Drive, connected, two selected: the breadcrumb (a folder row opens the folder), the search field, a row per folder or file with its modified date and a checkbox for each file; a file that cannot be read is greyed with its reason. Each selected row shows its short name with a small edit button; the foot counts the selection and adds them in one go",
  "ub-18/drive-one": "Google Drive, one file picked (the list is the result of a search, so it is short): the foot gives way to the fields of the one source, as for a file from this computer; the short name is filled from the file name",
  "ub-18/drive-not-connected": "Google Drive, not connected: one sentence and the terminal command that connects the account once, with Copy; nothing else is drawn",
  "ub-18/drive-read-failed": "Google Drive, the read failed: the picker pane holds the panel’s failure notice with the sentence below and Try again; the four places stay above it, and nothing is drawn from old data",
  "ub-18/drive-phone": "On the phone, Google Drive connected with two selected: the picker under the cards, the sheet body scrolls",
  "ub-18/onedrive-two": "OneDrive, connected, two selected: the same picker as Google Drive; its search field reads “Search in OneDrive”",
  "ub-18/onedrive-not-connected": "OneDrive, not connected: the same two lines as Google Drive, with the command of the Microsoft account",
  "ub-18/notion": "Notion, connected: a search field “Search pages” and the pages the integration can see, each with its edited date and a checkbox; the foot adds the selection",
  "ub-18/notion-not-connected": "Notion, not connected: the page is shared with openhora's read-only integration in Notion, and its token is saved once in the terminal; the command has Copy",
  "ub-18/new-source-already": "Error: a file that is already a source: the service's sentence “<name> is already the source <id>.” under its file, the row with the red edge and not counted; the other file stays and the foot counts it (SCREEN-13 States)",
  "ub-18/board-default": "Default (SCREEN-15): the room's name, the waiting row first (in the accent), then To do, In progress and Done (today only), each with its count; a held row carries the pin, its reason and its command. A waiting row opens its decision's card; any other row the task's detail, each with “Back to Engineering”",
  "ub-18/board-focus": "Keyboard focus on a row: the arrow keys move through the rows, Enter opens one",
  "ub-18/board-held": "Held: the service dispatches nothing, so every ready task is held as dispatch off with its command (EDGE-31)",
  "ub-18/board-error": "Error: the board read failed",
  "ub-18/board-empty": "Empty: no task in this room yet (EDGE-32)",
  "ub-18/board-reception": "The Reception's board: a task with no agent stands here (EDGE-33)",
  "ub-18/instructions": "Instructions, default (opened from the Reception's notice board): today's form, the text, the count against 4,000 and Save; no hash is shown (the hash of the file read is sent with Save)",
  "ub-18/held-files": "Held files, default (opened from the in-tray on the Reception desk): each file with what it is, the source it would become and when it expires (the second came in a forwarded message, and its line says so), Discard and Add as a source; the latest decisions. Never who sent it",
  "ub-18/routines-empty": "Routines, empty",
  "ub-18/instructions-error": "Instructions, error: the file changed since it was opened; today's sentence under the field, the text kept, Save refused by the service (EDGE-28)",
  "ub-18/videos": "Videos, default (opened from the camera): today's form, a recording and a post, Upload and start; each video with its state and what it offers. The caption review, the storyboard, the picture and focus cards, the licensed pictures, the credits and the delivery preview open from “Check the captions” and the delivery card as today",
  "ub-18/routines-withheld": "Routines, writes withheld: Pause and Cancel stay, since they are brakes; Review and approve, Resume and New routine are not drawn",
  "ub-18/held-files-empty": "Held files, empty",
  "ub-18/videos-lan": "Videos, on the LAN page: the upload and the download are replaced by their sentence (EDGE-30)",
  "ub-18/routines-default": "Routines, default (opened from the wall calendar in the control room): each routine with its state and last fire, Pause or Review and approve, Cancel; the approval of its exact content with the consent warning; New routine. No hash is shown: the approval sends the whole sha256 of the content it shows",
  "ub-18/source-ok": "Ok, the default (SCREEN-14), opened from its object in the Archive: the summary (the status, then type · versions · the date of the newest), the description with its pencil, one row of actions (Open, Upload new version), Details with the newest version, Versions newest first (three shown, Show all 4), What leaves this machine, the command and, last, Remove from Archive with its muted line and no confirm dialog (it can be undone). Drawn whole; in the panel the body scrolls inside",
  "ub-18/source-edit": "Description, edit open: the pencil opens a textarea with the text in place, its help line and Save (primary) and Cancel; the rest of the panel stands as in the ok panel. With no description the line reads “No description yet.” with the same pencil (drawn in the missing example)",
  "ub-18/source-error": "Error: the source read failed",
  "ub-18/source-empty": "Empty: the source has no version yet; Versions says so. Download is not drawn: there is no file",
  "ub-18/source-changed": "Changed, a file source, opened from the Archive panel: “Back to Archive” at its head; between the actions and Details a notice that the file changed outside openhora, with Keep as version 5 (EDGE-9)",
  "ub-18/source-upload-open": "Upload new version, open: under the row of actions the drop zone for one file, the line that the earlier versions stay and Agents read the newest one, Upload (disabled until a file is chosen) and Cancel",
  "ub-18/source-upload-type": "Upload new version, a file chosen whose type differs from the newest version's: the file row, and under it a notice in the warning tone, not an error; Upload stays enabled",
  "ub-18/source-upload-refused": "Error: the upload refused by the credential scan; the file stays in the drop zone as a row with the red border, the sentence under it, no version kept (EDGE-44)",
  "ub-18/source-notion": "A source read from somewhere else (a Notion page): Download and Check for updates in the row, and under it when it was last checked; there is no Upload new version, since the runtime refuses a file in a Notion source",
  "ub-18/source-stale": "Stale (a mail source older than 26 hours, or of unknown age): the stale mark beside its status, and the runtime's sentence under Check for updates (EDGE-11)",
  "ub-18/source-missing": "Missing, with no description: the status as the runtime gives it; the line “No description yet.” with the pencil; the details it still has. Download is not drawn: there is no file",
  "ub-18/source-version-gone": "Ok, a version whose file is gone: the row keeps its text and the muted words “file no longer kept” stand where Download would be; the other versions keep theirs. The rest stands as in the ok panel",
  "ub-18/source-open-refused": "Download refused: under the row of actions the service’s own sentence (here that the file is not the one that was kept) in a muted error tone; both actions stay as they were and Download can be pressed again. The rest stands as in the ok panel",
  "ub-18/source-withheld": "Writes withheld: the page’s permissions withhold sources, so the panel holds Download and the Download of each version only; no description pencil, no Upload new version, no Keep as version and no Remove from Archive. Download is a read",
  "ub-18/drop-idle": "Idle, as in Upload new version of the source panel, which adds a new version of one existing source and so stays one file: “Drop a file here or click to choose”. A dashed 2 px box, the upload icon, one line to say what to do and one muted line for the types and the size. The whole box is the click target (a visually hidden file input inside a label); a file dropped on it is taken the same way",
  "ub-18/drop-over": "Dragging over: the theme border and a soft theme fill, the text reads “Drop to add”",
  "ub-18/drop-chosen": "Chosen: the file row (icon, name, size, a remove button) replaces the box's text; Remove returns to idle",
  "ub-18/drop-too-large": "Refused, too large: the red border and the sentence under the box; nothing is kept",
  "ub-18/drop-type": "Refused, a type that cannot be read",
  "ub-18/drop-recording": "The recording of a new video, in the Videos panel: the same box, with its own types and size on the muted line",
  "ub-18/drop-several": "New source, this computer: the same box takes several files (a file input with multiple); it reads “Drop files here or click to choose” and the muted line ends “each”",
  "ub-18/reminders-default": "Default (SCREEN-17, opened from the Reception's wall clock): the head holds the title, New reminder and Close; under it the tabs Waiting and Not sent with their counts; Waiting selected, the waiting reminders soonest first with Forget; About reminders closed at the foot. The body scrolls inside (maintainer decision 2026-12-01) In “made by Ada” her avatar (20 px, with its state mark) and her name as a link stand just before and after.",
  "ub-18/reminders-empty": "Empty: no reminder yet; the sentence and the button New reminder stand under the Waiting tab (EDGE-50)",
  "ub-18/reminders-refused": "The form view with an error: a refusal sentence under the text, in the error ink (here the cap; the others: recipient no longer allowed, text like a credential, time out of range); the form keeps what was typed",
  "ub-18/reminders-focus-forget": "Keyboard focus on Forget",
  "ub-18/reminders-restore-error": "Error on Restore: less than a minute before its time, or already back; the sentence under its row",
  "ub-18/reminders-withheld": "Write controls hidden: the page's permissions withhold reminders, so no New reminder, no form, no Forget and no Restore",
  "ub-18/reminders-after-save": "After saving: the panel returns to Waiting with the new reminder at its place, marked just added, and the confirmation line above the list",
  "ub-18/reminders-not-sent": "The Not sent tab: the last 7 days, newest first, with Restore",
  "ub-18/reminders-about-open": "About reminders open: the subsection “Clock and limits” with the clock and the limits, and the sentence that a reminder does nothing in the world",
  "ub-18/reminders-form": "The form as its own view, opened by New reminder: Back to reminders at the top, then Time, Text, Recipient and Set reminder (disabled until the time, the text and the recipient are given)",
};

const none = () => {};
let seq = 0;
const ids = () => { seq += 1; return `wb-gal-pl-${seq}`; };
const look = (agent) => LOOKS[agent];

/** One state: a figure with its caption and the block inside an element of class wb-blk. */
function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: caption }));
}

/** A panel drawn whole from a view; `focus` marks the element the state draws with the keyboard's ring. */
function panel(view, focus) {
  const p = createPlacePanel({ onClose: none, onBack: none, onGrip: none });
  p.set(view);
  if (focus) {
    const node = typeof focus === "function" ? focus(p.el) : p.el.querySelector(focus);
    if (node) node.classList.add("is-focus");
  }
  if (view.sheet) return h("div", { class: "wb-gal-w390" }, p.el);
  return p.el;
}

/** A view with only a body, for the shell's own states. */
const shell = (title, name, body, more = {}) => ({ title, name, body, ...more });

// --- the channel panel ----------------------------------------------------------------------------------------------------------

const LEAVE = ["The text of each card sent to a listed sender", "The files you attach to a reply"];
const NEVER = ["The bot token", "Lines from senders who are not listed", "Your projects' files"];
const START = { label: "Start", text: "openhora serve --project northwind-site --messaging telegram" };
const MEND = { label: "Mend", text: "openhora channel pair whatsapp --project northwind-site" };
const SENDERS = [
  { profile: "owner", senders: 2, groups: [["release", "lets a held task go"], ["approve-effect-send", "approves an effect that sends"]] },
  { profile: "the channel's default", senders: 1, groups: [["release", "lets a held task go"]] },
];
const WIDENING = [{ group: "approve-effect-send", profile: "owner", meaning: "approves an effect that sends" }];
const TELEGRAM = {
  state: "ready", platform: "Telegram", channel: "running", lastActivity: "10:00 today", noticeMode: "text", publicAddress: "not needed",
  command: START, leave: LEAVE, never: NEVER, senders: SENDERS, widening: WIDENING, interpreter: true,
};
const UNDELIVERED = [
  deliveryWords("whatsapp-cloud", { code: 131042, cause: "payment", count: 3 }, "3 Sep 2026 14:05"),
  deliveryWords("whatsapp-cloud", { code: 131026, cause: "person", count: 1 }, "3 Sep 2026 15:20"),
];
const channel = (changes, focus) => panel(channelView({ ...TELEGRAM, ...changes }, {}), focus);
const linkNamed = (word) => (el) => Array.from(el.querySelectorAll(".wb-blk-pl-link")).find((b) => b.textContent === word);

// --- the Archive ----------------------------------------------------------------------------------------------------------------

const SOURCES = [
  { id: "brand-guide", type: "file", status: "ok", date: "28 Nov", file: "guide.pdf", description: "The brand guide: logo, colours and voice." },
  { id: "pricing-notes", type: "mail", status: "ok", stale: true, date: "27 Nov", description: "Mail about prices." },
  { id: "launch-plan", type: "notion", status: "ok", date: "30 Nov", description: "The launch plan, week by week." },
  { id: "team-drive", type: "drive", status: "missing", date: "20 Nov" },
];
const ADD = { label: "Add a source", text: "openhora source add brand-guide --project northwind-site" };
const MANY = [
  { id: "brand-guide", type: "file", status: "ok", date: "28 Nov" }, { id: "pricing-notes", type: "mail", status: "ok", stale: true, date: "27 Nov" }, { id: "launch-plan", type: "notion", status: "changed", date: "26 Nov" },
  { id: "team-drive", type: "drive", status: "missing", date: "20 Nov" }, { id: "faq-drafts", type: "file", status: "ok", date: "25 Nov" }, { id: "logo-files", type: "drive", status: "ok", date: "25 Nov" },
  { id: "press-kit", type: "file", status: "ok", date: "24 Nov" }, { id: "meeting-notes", type: "notion", status: "ok", date: "24 Nov" }, { id: "price-history", type: "file", status: "ok", date: "23 Nov" },
  { id: "support-inbox", type: "mail", status: "ok", date: "23 Nov" }, { id: "style-sheet", type: "file", status: "ok", date: "22 Nov" }, { id: "roadmap", type: "notion", status: "ok", date: "22 Nov" },
  { id: "team-calendar", type: "calendar", status: "ok", date: "21 Nov" }, { id: "copy-deck", type: "file", status: "ok", date: "21 Nov" }, { id: "product-photos", type: "drive", status: "ok", date: "20 Nov" },
  { id: "legal-terms", type: "file", status: "ok", date: "20 Nov" }, { id: "onboarding-notes", type: "notion", status: "ok", date: "19 Nov" }, { id: "release-log", type: "file", status: "ok", date: "19 Nov" },
  { id: "partner-list", type: "drive", status: "ok", date: "18 Nov" }, { id: "blog-ideas", type: "notion", status: "ok", date: "18 Nov" }, { id: "survey-results", type: "file", status: "ok", date: "17 Nov" },
  { id: "pricing-page-copy-for-the-harbor-app-launch-week", type: "file", status: "ok", date: "17 Nov" }, { id: "icon-set", type: "drive", status: "ok", date: "16 Nov" }, { id: "board-minutes", type: "file", status: "ok", date: "16 Nov" },
  { id: "glossary", type: "notion", status: "ok", date: "15 Nov" }, { id: "client-briefs", type: "drive", status: "ok", date: "15 Nov" }, { id: "tone-of-voice", type: "file", status: "ok", date: "14 Nov" },
  { id: "media-kit", type: "file", status: "ok", date: "14 Nov" }, { id: "field-notes", type: "notion", status: "ok", date: "13 Nov" }, { id: "archive-2025", type: "drive", status: "ok", date: "13 Nov" },
];
const archive = (changes, focus) => panel(archiveView({ state: "ready", sources: SOURCES, canWrite: true, addCommand: ADD, ...changes }, {}), focus);

// --- New source ---------------------------------------------------------------------------------------------------------------

const DRIVE_ITEMS = [
  { kind: "folder", name: "Campaigns", date: "20 Nov" },
  { kind: "file", name: "brand-guide.pdf", date: "28 Nov", checked: true, short: "brand-guide" },
  { kind: "file", name: "pricing-notes.docx", date: "27 Nov", checked: true, short: "pricing-notes" },
  { kind: "file", name: "Q4 plan", sub: "Google Doc", date: "26 Nov" },
  { kind: "file", name: "launch-video.mp4", sub: "Not supported: video", date: "24 Nov", disabled: true, glyph: "video" },
];
const ONEDRIVE_ITEMS = [
  { kind: "folder", name: "Documents", date: "18 Nov" },
  { kind: "file", name: "team-roster.csv", date: "27 Nov", checked: true, short: "team-roster" },
  { kind: "file", name: "budget-2027.xlsx", date: "25 Nov", checked: true, short: "budget-2027" },
  { kind: "file", name: "site-walkthrough.mov", sub: "Not supported: video", date: "22 Nov", disabled: true, glyph: "video" },
];
const NOTION_ITEMS = [
  { kind: "file", name: "Launch plan", date: "30 Nov", checked: true, short: "launch-plan" },
  { kind: "file", name: "Brand voice", date: "29 Nov", checked: true, short: "brand-voice" },
  { kind: "file", name: "Pricing page notes", date: "27 Nov" },
  { kind: "file", name: "Meeting notes, week 48", date: "25 Nov" },
];
const FILES = [
  { name: "brand-guide.pdf", size: "2.1 MB", short: "brand-guide" },
  { name: "pricing-notes.docx", size: "86.0 KB", short: "pricing-notes" },
  { name: "launch-video.mp4", size: "412.0 MB", refused: "launch-video.mp4 · This type of file cannot be read." },
];
const drive = (changes = {}) => ({ state: "ready", crumbs: ["My Drive", "Marketing"], items: DRIVE_ITEMS, ...changes });
const newSource = (model) => panel(newSourceView(model, {}, ids()));

// --- the source panel ---------------------------------------------------------------------------------------------------------

const SOURCE_LEAVE = ["Passages of this source, in quick conversation turns and in run prompts, to the model provider"];
const SOURCE_NEVER = ["The files themselves", "The origin path", "Earlier versions"];
const BRAND = {
  state: "ready", id: "brand-guide", status: "ok", type: "file", versionsCount: 4, updated: "28 Nov", description: "The brand guide: logo, colours and voice.",
  canWrite: true, canOpen: true, origin: "docs/brand/guide.pdf",
  newest: { name: "guide.pdf", fileType: "pdf", size: "2.1 MB", date: "28 Nov 2026 10:00", warnings: "none" },
  versions: [
    { label: "v4 · guide.pdf · 28 Nov 10:00", name: "v4 guide.pdf" }, { label: "v3 · guide.pdf · 21 Nov 09:30", name: "v3 guide.pdf" },
    { label: "v2 · guide.pdf · 14 Nov 16:45", name: "v2 guide.pdf" }, { label: "v1 · guide.pdf · 7 Nov 11:20", name: "v1 guide.pdf" },
  ],
  leave: SOURCE_LEAVE, never: SOURCE_NEVER, command: { label: "Check for updates", text: "openhora source refresh brand-guide --project northwind-site" },
};
const source = (changes, focus) => panel(sourceView({ ...BRAND, ...changes }, {}, ids()), focus);
const refresh = (id) => ({ label: "Check for updates", text: `openhora source refresh ${id} --project northwind-site` });

// --- the room board -----------------------------------------------------------------------------------------------------------

const ENGINEERING = {
  state: "ready", room: "Engineering",
  waiting: [{ id: "t1", title: "Review the pricing page plan", agent: "Ada", state: "waiting for you", extra: "waits for you: review" }],
  todo: [
    { id: "t2", title: "Check the links of the pricing page", agent: "Ada", state: "ready", held: { reason: "slots full", command: "openhora tasks --held --project northwind-site" } },
    { id: "t3", title: "Write the plan cards", agent: "Ada", state: "planned" },
  ],
  doing: [{ id: "t4", title: "Build the pricing table", agent: "Ada", state: "running" }],
  done: [{ id: "t5", title: "Set up the page skeleton", agent: "Ada", state: "done" }],
};
const DISPATCH = { reason: "dispatch off", command: "openhora dispatch on --project northwind-site" };
const board = (model, focus) => panel(boardView(model, { agentLook: look }), focus);

// --- the long forms -----------------------------------------------------------------------------------------------------------

const INSTRUCTIONS = "Write in plain English. Every page links back to the pricing page. Never publish a post without Dana's review.";
const HELD = {
  state: "ready",
  files: [
    { id: "h1", name: "price-list.pdf", what: "(pdf, 3.5 KB)", line: "From telegram, profile owner. Adding it makes the new source price-list. It is deleted on 2026-12-06 if you do not answer." },
    { id: "h2", name: "brand-guide-v2.pdf", what: "(pdf, 2.4 MB)", line: "From whatsapp, profile owner. It came in a forwarded message. Adding it makes a new version of the source brand-guide. It is deleted on 2026-12-05 if you do not answer." },
  ],
  decisions: ["handbook.pdf: added as handbook, version 1", "photo.jpg: discarded", "notes.txt: refused (credential)"],
};
const ROUTINES = [
  { name: "weekly-digest", flow: "digest", schedule: "every Monday at 08:00", state: "active", lastFire: "2026-11-23 08:00: done" },
  { name: "daily-links", flow: "check-links", schedule: "every day at 08:00", state: "draft: not approved", lastFire: "not fired yet", draft: true },
];
const PREVIEW = {
  name: "daily-links", schedule: "every day at 08:00", flow: "check-links", model: "example-model-b",
  covers: [["Schedule", "every day at 08:00"], ["Flow", "check-links"], ["Fixed arguments", "site=northwind"], ["Skills", "check-links 1.0"],
    ["Eval image", "the image of 20 Nov 2026"], ["Model", "example-model-b"], ["Language", "pt-BR"], ["Consent", "not given"], ["Providers", "none"]],
  warning: "example-model-b has no reliable evidence for check-links: its tasks wait at their first review. A model you name runs even where it has no reliable evidence.",
};
const VIDEOS = {
  state: "ready", posts: ["docs/marketing/content/launch-post.md"],
  videos: [
    { title: "Recording rec00412 · 2026-11-28 · 84.2 MB", state: "Waiting for you: check the captions.", waiting: true, actions: ["Check the captions"] },
    { title: "Recording rec00398 · 2026-11-21 · 61.0 MB", state: "Delivered.", actions: ["Watch the video", "Download"] },
  ],
};

// --- the reminders ------------------------------------------------------------------------------------------------------------

const R7 = { id: 7, when: "Today 10:15 · Europe/Lisbon", text: "Send the pricing review to Dana.", meta: "#7 · open · for owner on Telegram · made by You" };
const R8 = { id: 8, when: "Tomorrow 09:00 · Europe/Lisbon", text: "Check the Harbor app build.", meta: "#8 · open · for owner on WhatsApp · made by", maker: { name: "Ada", state: "working", href: "#" } };
const R9 = { id: 9, when: "Today 10:15 · Europe/Lisbon", text: "Send the pricing review to Dana.", meta: "#9 · open · for owner on Telegram · made by You", isNew: true };
const NOT_SENT = [
  { id: 6, text: "#6 · Call the printer", meta: "cancelled by You 3 min ago" },
  { id: 5, text: "#5 · Post the launch thread", meta: "missed: it fired more than 6 hours late" },
  { id: 4, text: "#4 · Ask Dana for the logo", meta: "dropped: the recipient left the configuration" },
];
const ABOUT = [["Clock", "09:41"], ["Zone", "Europe/Lisbon"], ["Open at most", "100 in the project"], ["A chat a day", "30"], ["Text", "300 characters"], ["Late window", "6 h"]];
const REMINDERS = { state: "ready", waiting: [R7, R8], notSent: NOT_SENT, canWrite: true, about: ABOUT };
const reminders = (changes, focus) => panel(remindersView({ ...REMINDERS, ...changes }, { agentLook: look }), focus);
const RECIPIENTS = ["owner, Telegram", "owner, WhatsApp"];

// --- the drop zone, alone -----------------------------------------------------------------------------------------------------

const TYPES = "PDF, Word, Excel, PowerPoint, HTML, CSV or text · up to 26.2 MB";
const drop = (spec) => h("div", { class: "pui-card wb-gal-pad wb-gal-w380" }, dropZone({ id: ids(), label: "File", hint: TYPES, ...spec }));

// --- in place -----------------------------------------------------------------------------------------------------------------

/** A stand-in of the world with the panel in place: the drawer at the right on a computer, the sheet at the foot on the phone. */
function inPlace(kind, label, view) {
  const p = createPlacePanel({ onClose: none, onBack: none, onGrip: none });
  p.set(view);
  const phone = kind !== "computer";
  p.el.classList.add(phone ? `wb-gal-sheet-${kind}` : "wb-gal-place-drawer");
  return h("div", { class: phone ? "wb-gal-place is-phone" : "wb-gal-place" }, h("p", { class: "wb-gal-place-label", text: label }), p.el);
}

const DRAW = {
  "ub-18/head": () => panel(shell("Telegram", "Telegram channel", [h("p", { class: "wb-blk-t-small wb-blk-t-muted", text: "The channel panel's body." })])),
  "ub-18/head-back": () => panel(shell("brand-guide", "Source brand-guide", [h("p", { class: "wb-blk-t-small wb-blk-t-muted", text: "The source panel's body." })], { back: "Archive" })),
  "ub-18/long-title": () => {
    const el = panel(shell("pricing-notes-for-the-harbor-app-launch-week", "Source pricing-notes-for-the-harbor-app-launch-week",
      [h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-gal-tipgap", text: "The source panel's body." })], { cut: true }), ".wb-blk-pl-title");
    el.querySelector(".wb-blk-pl-tip").hidden = false;
    return el;
  },
  "ub-18/focus-close": () => panel(shell("Telegram", "Telegram channel", [h("p", { class: "wb-blk-t-small wb-blk-t-muted", text: "The channel panel's body." })]), "[aria-label=\"Close\"]"),
  "ub-18/section": () => h("div", { class: "wb-blk-pl wb-gal-w380 wb-gal-pad" },
    section("Details", {}, kv([["Platform", "Telegram"], ["State", badge("running", "success")], ["Last activity", "10:00 today"], ["Notice mode", "text"], ["Public HTTPS address", "not needed"]])),
    section("Sources", { count: 4, note: "What the section holds, in one muted line." }, h("p", { class: "wb-blk-t-small wb-blk-t-muted", text: "Rows" }))),
  "ub-18/leaves": () => h("div", { class: "wb-blk-pl wb-gal-w380 wb-gal-pad" }, leaves(LEAVE, NEVER)),
  "ub-18/command": () => h("div", { class: "wb-blk-pl wb-gal-w380 wb-gal-pad wb-gal-stack" }, command(START.label, START.text), command(MEND.label, MEND.text, { copied: true })),
  "ub-18/read-failed": () => panel(shell("WhatsApp", "WhatsApp channel", [failure(null, none)])),
  "ub-18/withheld": () => archive({ canWrite: false }),
  "ub-18/phone-sheet": () => panel(shell("Telegram", "Telegram channel", [h("p", { class: "wb-blk-t-small wb-blk-t-muted", text: "The channel panel's body." })], { sheet: "half" })),

  "ub-18/in-place-channel": () => inPlace("computer", "world, 900 px: the list at the left, the agent rail at the right", channelView(TELEGRAM, {})),
  "ub-18/in-place-archive": () => inPlace("computer", "world, the Reception in view", archiveView({ state: "ready", sources: SOURCES, canWrite: true }, {})),
  "ub-18/in-place-phone-half": () => inPlace("half", "phone, 390 px: the world, live", channelView({ ...TELEGRAM, sheet: "half" }, {})),
  "ub-18/in-place-phone-full": () => inPlace("full", "phone, 390 px: the world, inert", remindersView({ ...REMINDERS, sheet: "full" }, { agentLook: look })),

  "ub-18/channel-running": () => channel({}),
  "ub-18/channel-long-focus": () => channel({
    platform: "WhatsApp", channel: "paused", lastActivity: "08:40 today", pausedSince: "09:12 today", command: MEND,
    reason: "The provider refused the session: the account was signed in on another device (key ****91c0); the bridge tries again in 5 minutes.",
    widening: [{ group: "release", profile: "support-team-weekends", meaning: "lets a held task go" }],
  }, linkNamed("Open the control room's Connections tab")),
  "ub-18/channel-stopped": () => channel({ channel: "stopped", reason: "Exit code 4: another bridge serves the platform.", copied: true }),
  "ub-18/channel-paused": () => channel({ platform: "WhatsApp", channel: "paused", lastActivity: "26 Nov 09:10", pausedSince: "26 Nov 09:12", reason: "The device was logged out (token ****7f2a).", command: MEND }),
  "ub-18/channel-not-started": () => channel({ channel: "not started" }),
  "ub-18/channel-not-by-service": () => channel({ channel: "not started by this service",
    reason: "A bridge started by hand is not shown here. The start command exits with code 4 while that bridge holds the platform." }),
  "ub-18/channel-empty": () => channel({ platform: "WhatsApp", senders: [], widening: [], interpreter: false, command: MEND }),
  "ub-18/channel-error": () => channel({ state: "error", error: "The read failed: the service did not answer in time." }),
  "ub-18/channel-undelivered": () => channel({ platform: "WhatsApp", undelivered: UNDELIVERED }),
  "ub-18/channel-undelivered-older-service": () => channel({ platform: "WhatsApp", state: "older",
    line: "WhatsApp is connected. The rest of this panel needs a newer version of openhora.", undelivered: UNDELIVERED }),

  "ub-18/archive-default": () => archive({}),
  "ub-18/archive-empty": () => archive({ sources: [] }),
  "ub-18/archive-no-new-source": () => archive({ canWrite: false, sources: SOURCES.map((s) => (s.id === "launch-plan" ? { ...s, status: "changed", date: "26 Nov" } : s)) },
    (el) => el.querySelectorAll(".wb-blk-pl-row")[1]),
  "ub-18/archive-search": () => archive({ query: "pricing" }),
  "ub-18/archive-no-match": () => archive({ query: "brand kit" }),
  "ub-18/archive-added": () => archive({ added: "launch-plan", sources: SOURCES.map((s) => (s.id === "launch-plan" ? { ...s, isNew: true } : s)) }),
  "ub-18/archive-more-than-24": () => archive({ sources: MANY }),
  "ub-18/archive-removed-open": () => archive({ sources: SOURCES.slice(1), removedList: [{ id: "brand-guide", date: "30 Nov" }], removedOpen: true }),
  "ub-18/archive-after-remove": () => archive({ sources: SOURCES.slice(1), removed: "brand-guide", removedList: [{ id: "brand-guide", date: "30 Nov" }] }),
  "ub-18/archive-all-removed": () => archive({ sources: [], removedList: SOURCES.map((s) => ({ id: s.id, date: "30 Nov" })) }),

  "ub-18/new-source-where": () => newSource({}),
  "ub-18/new-source-files": () => newSource({ place: "computer", files: FILES }),
  "ub-18/new-source-one-file": () => newSource({ place: "computer", files: [{ name: "launch-plan.pdf", size: "1.4 MB" }], one: { short: "launch-plan" } }),
  "ub-18/new-source-refused": () => newSource({ place: "computer", files: [{ name: "brand-guide.pdf", size: "2.1 MB" }],
    one: { short: "brand-guide", error: "A source named brand-guide already exists. Choose another short name." } }),
  "ub-18/new-source-phone": () => newSource({ sheet: "full" }),
  "ub-18/drive-two": () => newSource({ place: "drive", picker: drive() }),
  "ub-18/drive-one": () => newSource({ place: "drive", picker: drive({ query: "brand", items: [DRIVE_ITEMS[1], { ...DRIVE_ITEMS[2], checked: false }] }), one: { short: "brand-guide" } }),
  "ub-18/drive-not-connected": () => newSource({ place: "drive", picker: { state: "not-connected", command: "uv run providers/accounts/google_auth.py authorize" } }),
  "ub-18/drive-read-failed": () => newSource({ place: "drive", picker: { state: "error" } }),
  "ub-18/drive-phone": () => newSource({ place: "drive", picker: drive(), sheet: "full" }),
  "ub-18/onedrive-two": () => newSource({ place: "onedrive", picker: { state: "ready", crumbs: ["My files", "Marketing"], items: ONEDRIVE_ITEMS } }),
  "ub-18/onedrive-not-connected": () => newSource({ place: "onedrive", picker: { state: "not-connected", command: "uv run providers/accounts/microsoft_auth.py authorize" } }),
  "ub-18/notion": () => newSource({ place: "notion", picker: { state: "ready", items: NOTION_ITEMS } }),
  "ub-18/notion-not-connected": () => newSource({ place: "notion", picker: { state: "not-connected", command: "uv run --with keyring==25.7.0 keyring set openhora notion-sources" } }),
  "ub-18/new-source-already": () => newSource({ place: "computer", files: [{ name: "pricing-notes.docx", size: "86.0 KB", short: "pricing-notes" },
    { name: "guide.pdf", size: "2.1 MB", refused: "guide.pdf is already the source brand-guide." }] }),

  "ub-18/board-default": () => board(ENGINEERING),
  "ub-18/board-focus": () => board({ state: "ready", room: "Marketing", waiting: [{ id: "m1", title: "Approve the launch post", agent: "Bruno", state: "waiting for you", extra: "waits for you: effect" }] }, ".wb-blk-pl-task"),
  "ub-18/board-held": () => board({ ...ENGINEERING, todo: [{ ...ENGINEERING.todo[0], held: DISPATCH }, { ...ENGINEERING.todo[1], state: "ready", held: DISPATCH }] }),
  "ub-18/board-error": () => board({ state: "error", room: "Engineering" }),
  "ub-18/board-empty": () => board({ state: "ready", room: "Design" }),
  "ub-18/board-reception": () => board({ state: "ready", room: "Reception", todo: [{ id: "r1", title: "Plan the Harbor app release", agent: null, state: "requested" }] }),

  "ub-18/instructions": () => panel(instructionsView({ state: "ready", text: INSTRUCTIONS }, {}, ids())),
  "ub-18/held-files": () => panel(heldFilesView(HELD, {})),
  "ub-18/routines-empty": () => panel(routinesView({ state: "ready", routines: [], canWrite: true }, {})),
  "ub-18/instructions-error": () => panel(instructionsView({ state: "ready", text: INSTRUCTIONS,
    refused: "The file changed since you opened it. Save will be refused until you reload it; your text stays in the field." }, {}, ids())),
  "ub-18/videos": () => panel(videosView(VIDEOS, {}, ids())),
  "ub-18/routines-withheld": () => panel(routinesView({ state: "ready", routines: ROUTINES, canWrite: false, preview: PREVIEW }, {})),
  "ub-18/held-files-empty": () => panel(heldFilesView({ state: "ready", files: [], decisions: [] }, {})),
  "ub-18/videos-lan": () => panel(videosView({ ...VIDEOS, lan: true }, {}, ids())),
  "ub-18/routines-default": () => panel(routinesView({ state: "ready", routines: ROUTINES, canWrite: true, preview: PREVIEW }, {})),

  "ub-18/source-ok": () => source({}),
  "ub-18/source-edit": () => source({ editing: true }),
  "ub-18/source-error": () => source({ state: "error" }),
  "ub-18/source-empty": () => source({ id: "team-notes", status: "empty", type: "notion", versionsCount: 0, description: "Weekly meeting notes.", canOpen: false,
    lastChecked: null, origin: "notion:northwind/Meetings", newest: null, versions: [], command: refresh("team-notes") }),
  "ub-18/source-changed": () => source({ id: "price-list", status: "changed", updated: "26 Nov", description: "The price list, per plan.", changed: 5, back: "Archive",
    origin: "docs/pricing/price-list.xlsx", newest: { name: "price-list.xlsx", fileType: "xlsx", size: "84.0 KB", date: "26 Nov 2026 16:20", warnings: "none" },
    versions: [{ label: "v4 · price-list.xlsx · 26 Nov 16:20", name: "v4 price-list.xlsx" }, { label: "v3 · price-list.xlsx · 19 Nov 11:05", name: "v3 price-list.xlsx" },
      { label: "v2 · price-list.xlsx · 12 Nov 09:10", name: "v2 price-list.xlsx" }, { label: "v1 · price-list.xlsx · 5 Nov 14:30", name: "v1 price-list.xlsx" }],
    command: refresh("price-list") }),
  "ub-18/source-upload-open": () => source({ upload: { open: true } }),
  "ub-18/source-upload-type": () => source({ upload: { open: true, file: { name: "team-roster.csv", size: "· 12.0 KB" },
    warning: "Version 5 will be a CSV file; version 4 is a PDF. Agents will read the CSV from now on." } }),
  "ub-18/source-upload-refused": () => source({ upload: { open: true, file: { name: "brand-guide-keys.txt", size: "· 3.0 KB", refused: true },
    error: "The file holds a credential shape (an API key on line 12), so no version was kept." } }),
  "ub-18/source-notion": () => source({ id: "launch-plan", type: "notion", versionsCount: 2, updated: "26 Nov", description: "The launch plan, week by week.", lastChecked: "10:42",
    origin: "notion:northwind/Launch-plan", newest: { name: "Launch-plan.md", fileType: "markdown", size: "18.4 KB", date: "26 Nov 2026 16:20", warnings: "none" },
    versions: [{ label: "v2 · Launch-plan.md · 26 Nov 16:20", name: "v2 Launch-plan.md" }, { label: "v1 · Launch-plan.md · 19 Nov 11:05", name: "v1 Launch-plan.md" }],
    command: refresh("launch-plan") }),
  "ub-18/source-stale": () => source({ id: "pricing-notes", stale: true, type: "mail", versionsCount: 6, updated: "27 Nov", description: "Mail about prices.", lastChecked: "27 Nov 07:10",
    staleLine: "refresh it (source-refresh) or start the task yourself", origin: "mail:pricing at northwind.example",
    newest: { name: "2026-11-27.mbox", fileType: "mbox", size: "96.0 KB", date: "27 Nov 2026 07:10", warnings: "none" },
    versions: [27, 26, 25, 24, 23, 22].map((d, i) => ({ label: `v${6 - i} · 2026-11-${d}.mbox · ${d} Nov 07:10`, name: `v${6 - i} 2026-11-${d}.mbox` })),
    command: refresh("pricing-notes") }),
  "ub-18/source-missing": () => source({ id: "team-drive", status: "missing", type: "drive", versionsCount: 1, updated: "20 Nov", description: null, canOpen: false, lastChecked: "20 Nov 09:00",
    origin: "drive:folder/team", newest: { name: "team", fileType: "folder", size: "0 bytes", date: "20 Nov 2026 09:00", warnings: "none" },
    versions: [{ label: "v1 · team · 20 Nov 09:00", name: "v1 team" }], command: refresh("team-drive") }),
  "ub-18/source-version-gone": () => source({ versions: BRAND.versions.map((v, i) => (i === 2 ? { ...v, gone: true } : v)) }),
  "ub-18/source-open-refused": () => source({ openRefused: "The file of version 4 is not the one that was kept, so it was not sent. Add it again as a new version." }),
  "ub-18/source-withheld": () => source({ canWrite: false }),

  "ub-18/drop-idle": () => drop({}),
  "ub-18/drop-over": () => drop({ over: true }),
  "ub-18/drop-chosen": () => drop({ files: [{ name: "pricing-notes.docx", size: "86.0 KB" }] }),
  "ub-18/drop-too-large": () => drop({ error: "This file is larger than 26.2 MB." }),
  "ub-18/drop-type": () => drop({ error: "This type of file cannot be read." }),
  "ub-18/drop-recording": () => drop({ label: "Recording", hint: "MP4 or MOV · up to 1.0 GB" }),
  "ub-18/drop-several": () => drop({ label: "Files", hint: `${TYPES} each`, multiple: true }),

  "ub-18/reminders-default": () => reminders({}),
  "ub-18/reminders-empty": () => reminders({ waiting: [] }),
  "ub-18/reminders-refused": () => panel(reminderFormView({ time: "in 30m", text: "Send the pricing review to Dana.", recipient: RECIPIENTS[0], recipients: RECIPIENTS,
    error: "The chat of owner on Telegram already has 30 reminders for today." }, {}, ids())),
  "ub-18/reminders-focus-forget": () => reminders({ waiting: [R7] }, (el) => Array.from(el.querySelectorAll("button")).find((b) => b.textContent === "Forget")),
  "ub-18/reminders-restore-error": () => reminders({ tab: "notSent", notSent: [{ id: 6, text: "#6 · Call the printer", meta: "cancelled by You 9 min ago",
    error: "Too late to restore: its time is less than a minute away." }] }),
  "ub-18/reminders-withheld": () => reminders({ canWrite: false }),
  "ub-18/reminders-after-save": () => reminders({ waiting: [R7, R9, R8], saved: "Reminder #9 set for today 10:15." }),
  "ub-18/reminders-not-sent": () => reminders({ tab: "notSent" }),
  "ub-18/reminders-about-open": () => reminders({ aboutOpen: true }),
  "ub-18/reminders-form": () => panel(reminderFormView({ recipients: RECIPIENTS }, {}, ids())),
};

/** The section of the place panels: every state, in the boards' order. */
export function ub18(col) {
  for (const [state, caption] of Object.entries(CAPTIONS)) col.append(cell(state, caption, DRAW[state]()));
}
