"""Tests of the task detail and the day's decisions block (UB-16, UB-16b): the task's drawer content with its head, Retry, the held block and the runs;
the request detail with its steps and links; the day's list of decisions agents took and the head of the card an item opens, with Reopen; their rules,
icons and words; and their section of the gallery. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_task_detail.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

MODULES = ["task-detail-model.js", "task-detail-parts.js", "task-detail.js", "request-detail.js", "day-decisions.js"]

# Every rule of the UB-16 section, in order: (selector, declarations). The canvas's rule each stands for: openhora-bridge.css 1318-1385 (.wb-tk-*, .wb-dd-*,
# .wb-cd-*), 399-401 and 411 (.wb-agd-sect, .wb-agd-cmd), 452-454 (.wb-command, .wb-copy), 1031-1033 and 1776-1782 (the sheet and its grip), 2245 (.wb-title-num),
# 2450-2455 (.wb-av-s), 898-907 (.wb-tip), and the boards' own .wb-rq-* rules (UB-16, its style block).
RULES = [
    ('.wb-blk-tk-head', 'display: flex; flex-direction: column; align-items: stretch; gap: 6px; flex: none;'),
    ('.wb-blk-tk-top', 'display: flex; align-items: center; gap: 8px; min-width: 0;'),
    ('.wb-blk-tk-back', 'box-sizing: border-box; height: var(--wb-control-h); flex: 0 1 auto; min-width: 0; justify-content: flex-start; gap: 6px; padding: 0 8px 0 4px; margin-left: -4px;'),
    ('.wb-blk-tk-titlerow', 'display: flex; align-items: flex-start; gap: 8px; min-width: 0;'),
    ('.wb-blk-tk-title', 'flex: 1 1 auto; min-width: 0; white-space: normal; overflow-wrap: anywhere;'),
    ('.wb-blk-tk-titlerow > .wb-blk-icon-sm', 'flex: none;'),
    ('.wb-blk-tk-num', 'font-family: var(--wb-font-system);'),
    ('.wb-blk-tk-state', 'display: flex; align-items: center; gap: 8px; min-width: 0;'),
    ('.wb-blk-tk-state > .pui-badge', 'flex: none;'),
    ('.wb-blk-tk-badge', 'min-width: 72px; justify-content: center;'),
    ('.wb-blk-tk-prog', 'min-width: 0; overflow-wrap: anywhere;'),
    ('.wb-blk-tk-stack', 'display: grid; gap: 4px; min-width: 0;'),
    ('.wb-blk-tk-chosen', 'margin: 0; overflow-wrap: anywhere;'),
    ('.wb-blk-tk-body', 'display: flex; flex-direction: column; gap: 0; flex: 1 1 auto; min-height: 0; overflow-y: auto; padding: 12px; scrollbar-width: thin; scrollbar-color: var(--pui-text-muted) transparent;'),
    ('.wb-blk-tk-body > *', 'min-width: 0;'),
    ('.wb-blk-tk-sect', 'display: flex; flex-direction: column; gap: 8px; min-width: 0; padding: 12px 0; border-top: 1px solid var(--pui-border);'),
    ('.wb-blk-tk-sect:first-child', 'border-top: 0; padding-top: 0;'),
    ('.wb-blk-tk-sect-h', 'display: flex; align-items: center; gap: 8px; min-width: 0; min-height: 28px; margin: 0;'),
    ('.wb-blk-tk-actions', 'display: flex; flex-direction: column; align-items: flex-start; gap: 8px; min-width: 0;'),
    ('.wb-blk-tk-body > .wb-blk-tk-actions', 'padding-bottom: 12px;'),
    ('.wb-blk-tk-actions > .wb-blk-note', 'align-self: stretch;'),
    ('.wb-blk-tk-retry', 'box-sizing: border-box; height: var(--wb-control-h); gap: 6px; padding: 0 12px;'),
    ('.wb-blk-tk-reopen', 'box-sizing: border-box; height: var(--wb-control-h); gap: 6px;'),
    ('.wb-blk-tk-withheld', 'margin: 0;'),
    ('.wb-blk-tk-runs', 'display: flex; flex-direction: column; gap: 8px; min-width: 0;'),
    ('.wb-blk-tk-run', 'box-sizing: border-box; display: flex; flex-direction: column; gap: 6px; min-width: 0; padding: 10px 12px; border: 1px solid var(--pui-border); border-radius: var(--pui-radius);'),
    ('.wb-blk-tk-run-head', 'display: flex; align-items: center; gap: 8px; min-width: 0;'),
    ('.wb-blk-tk-run-name', 'flex: none; font-weight: 600;'),
    ('.wb-blk-tk-run-skill', 'flex: 0 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-tk-run-head > .pui-badge', 'flex: none;'),
    ('.wb-blk-tk-run-time', 'flex: none; margin-left: auto; font-variant-numeric: tabular-nums;'),
    ('.wb-blk-tk-kv', 'display: grid; grid-template-columns: max-content minmax(0, 1fr); column-gap: 12px; row-gap: 2px; margin: 0; font-size: 13px; line-height: 1.5;'),
    ('.wb-blk-tk-kv > dt', 'color: var(--pui-text-muted);'),
    ('.wb-blk-tk-kv > dd', 'margin: 0; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-variant-numeric: tabular-nums;'),
    ('.wb-blk-tk-fail', 'display: inline-flex; align-items: center; gap: 4px; color: var(--pui-error-ink, var(--wb-ink-error)); font-weight: 600;'),
    ('.wb-blk-tk-fail > .wb-icon', 'flex: none;'),
    ('.wb-blk-tk-sentence', 'margin: 0; font-size: 13px; line-height: 1.5; overflow-wrap: anywhere;'),
    ('.wb-blk-tk-needs', 'margin: 0; padding: 6px 8px; border: 1px dashed var(--pui-border); border-radius: var(--pui-radius); color: var(--pui-text-muted);'),
    ('.wb-blk-tk-held', 'margin: 0; font-size: 13px; line-height: 1.5;'),
    ('.wb-blk-tk-cmd', 'display: flex; flex-direction: column; gap: 4px; min-width: 0;'),
    ('.wb-blk-tk-command', 'box-sizing: border-box; display: flex; align-items: flex-start; gap: 8px; min-width: 0; padding: 6px 6px 6px 10px; border-radius: var(--pui-radius); background-color: var(--wb-sunken);'),
    ('.wb-blk-tk-command-code', 'flex: 1 1 auto; min-width: 0; margin: 0; padding-top: 3px; overflow-wrap: anywhere; white-space: pre-wrap;'),
    ('.wb-blk-tk-copy', 'box-sizing: border-box; height: 28px; padding: 0 10px; font-size: 12px; flex: none;'),
    ('.wb-blk-tk-avs', 'width: 20px; height: 20px; display: inline-grid; vertical-align: middle; margin: -4px 4px -4px 0;'),
    ('.wb-blk-tk-avs > .wb-blk-avatar-art', 'width: 20px; height: 20px; border-radius: 0;'),
    ('.wb-blk-tk .wb-blk-avatar-mark.is-working', 'background-color: var(--pui-success);'),
    ('.wb-blk-tk-steps', 'list-style: none; margin: 0; padding: 0;'),
    ('.wb-blk-tk-steps > .pui-list-item', 'padding: 0; border-width: 0;'),
    ('.wb-blk-tk-step', 'box-sizing: border-box; width: 100%; display: grid; grid-template-columns: 20px minmax(0, 1fr); column-gap: 10px; row-gap: 4px; align-items: center; padding: 8px; border: 1px solid transparent; border-radius: var(--pui-radius); background: transparent; color: var(--pui-text); text-decoration: none; text-align: left;'),
    ('.wb-blk-tk-step:hover', 'background-color: var(--wb-sunken);'),
    ('.wb-blk-tk-step:hover .wb-blk-avatar-mark', 'box-shadow: 0 0 0 2px var(--wb-sunken);'),
    ('.wb-blk-tk-step-n', 'grid-row: 1; grid-column: 1; display: flex; align-items: center; justify-content: center; font-variant-numeric: tabular-nums;'),
    ('.wb-blk-tk-step-t', 'grid-row: 1; grid-column: 2; min-width: 0; font-size: 14px; line-height: 1.5; white-space: normal; overflow-wrap: anywhere;'),
    ('.wb-blk-tk-step-m', 'grid-row: 2; grid-column: 2; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; min-width: 0;'),
    ('.wb-blk-tk-sw-working', 'color: var(--pui-success-ink, color-mix(in oklab, var(--pui-success), var(--pui-text) 25%));'),
    ('.wb-blk-tk-sw-waiting', 'color: var(--pui-warn-ink, var(--wb-ink-warn));'),
    ('.wb-blk-tk-links', 'display: flex; flex-direction: column; align-items: stretch; gap: 0; min-width: 0;'),
    ('.wb-blk-tk-link', 'box-sizing: border-box; display: flex; justify-content: flex-start; align-items: center; gap: 8px; width: 100%; height: auto; min-height: var(--wb-control-h); padding: 0; min-width: 0; text-align: left; color: var(--wb-link); text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 2px; text-decoration-color: var(--wb-link);'),
    ('.wb-blk-tk-link:hover', 'text-decoration-thickness: 2px;'),
    ('.wb-blk-tk-link > span', 'min-width: 0; white-space: normal; overflow-wrap: anywhere;'),
    ('.wb-blk-tk-link > .pui-badge', 'flex: none; margin-left: auto;'),
    ('.wb-blk-tk-lead', 'margin: 0 0 12px;'),
    ('.wb-blk-tk-note', 'margin: 0;'),
    ('.wb-blk-tk-list', 'margin: 0; padding: 0; list-style: none;'),
    ('.wb-blk-tk-list > .pui-list-item', 'padding: 0; border-width: 0;'),
    ('.wb-blk-tk-tipwrap', 'position: relative; display: block;'),
    ('.wb-blk-tk-row', 'box-sizing: border-box; width: 100%; display: grid; grid-template-columns: auto minmax(0, 1fr) auto auto; align-items: center; column-gap: 8px; min-height: var(--wb-control-h); padding: 6px 8px; border: 1px solid transparent; border-radius: var(--pui-radius); background: transparent; color: var(--pui-text); font: inherit; text-align: left; cursor: pointer;'),
    ('.wb-blk-tk-row:hover', 'background-color: var(--wb-sunken);'),
    ('.wb-blk-tk-row:hover .wb-blk-avatar-mark', 'box-shadow: 0 0 0 2px var(--wb-sunken);'),
    ('.wb-blk-tk-row-main', 'display: flex; flex-direction: column; gap: 2px; min-width: 0;'),
    ('.wb-blk-tk-row-title', 'min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-tk-row-meta', 'display: flex; align-items: center; gap: 6px; min-width: 0; color: var(--pui-text-muted); font-size: 12px; line-height: 1.5;'),
    ('.wb-blk-tk-row-meta > span', 'min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-tk-row-meta > .wb-blk-avatar, .wb-blk-tk-row-meta > .wb-blk-name-link', 'flex: none;'),
    ('.wb-blk-tk-row-meta > .wb-blk-avatar', 'margin: -4px -2px -4px 0;'),
    ('.wb-blk-tk-time', 'flex: none; white-space: nowrap; font-variant-numeric: tabular-nums;'),
    ('.wb-blk-tk-tip', 'position: absolute; position-area: none; inset: auto; margin: 0; z-index: 4; left: 0; top: calc(100% + 8px); display: block; box-sizing: border-box; width: max-content; max-width: min(20rem, 90vw); white-space: normal; overflow-wrap: anywhere; background-color: var(--pui-bg); box-shadow: var(--wb-elev); font-size: 12px; line-height: 1.4; border-radius: var(--pui-radius);'),
    ('.wb-blk-tk-tip::after', 'content: ""; position: absolute; left: 16px; top: -5px; width: 8px; height: 8px; box-sizing: border-box; background-color: var(--pui-bg); rotate: 45deg; border-left: 1px solid var(--pui-border); border-top: 1px solid var(--pui-border);'),
    ('.wb-blk-tk-empty', 'display: flex; flex-direction: column; align-items: center; gap: 12px; padding: 32px 12px; text-align: center; color: var(--pui-text-muted);'),
    ('.wb-blk-tk-empty > p', 'margin: 0;'),
    ('.wb-blk-tk-cd-id', 'display: flex; align-items: center; gap: 6px; min-width: 0;'),
    ('.wb-blk-tk-cd-id > .pui-badge, .wb-blk-tk-cd-id > .wb-blk-icon-sm, .wb-blk-tk-cd-age', 'flex: none;'),
    ('.wb-blk-tk-cd-who', 'display: flex; align-items: center; gap: 6px; flex: 1 1 auto; min-width: 0;'),
    ('.wb-blk-tk-cd-who > .wb-blk-avatar', 'flex: none;'),
    ('.wb-blk-tk-cd-proj', 'flex: 0 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-tk-cd-body', 'display: flex; flex-direction: column; gap: 8px; min-width: 0;'),
    ('.wb-blk-tk-res', 'display: flex; flex-direction: column; align-items: stretch; gap: 6px; margin: 0; padding: 10px 12px; border-radius: var(--pui-radius); background-color: var(--wb-sunken); font-size: 13px; line-height: 1.5;'),
    ('.wb-blk-tk-res .wb-blk-avatar-mark', 'box-shadow: 0 0 0 2px var(--wb-sunken);'),
    ('.wb-blk-tk-res-top', 'display: flex; align-items: center; gap: 8px; min-width: 0;'),
    ('.wb-blk-tk-res-chip', 'flex: none;'),
    ('.wb-blk-tk-res-title', 'min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--pui-text-muted);'),
    ('.wb-blk-tk-res-by', 'display: flex; align-items: center; flex-wrap: wrap; gap: 6px; margin: 0;'),
    ('.wb-blk-tk-res-by > .wb-blk-avatar', 'margin: -4px -2px -4px 0;'),
    ('.wb-blk-tk-reversal', 'margin: 0; font-size: 13px; line-height: 1.5;'),
    ('.wb-blk-tk-sheet', 'box-sizing: border-box; display: flex; flex-direction: column; width: 100%; max-height: 100%; background-color: var(--wb-raised); border-style: solid; border-color: var(--pui-border); border-width: 1px 0 0 0; border-radius: calc(var(--pui-radius) * 1.5) calc(var(--pui-radius) * 1.5) 0 0; box-shadow: none; color: var(--pui-text);'),
    ('.wb-blk-tk-sheet .pui-card-header', 'background-color: transparent; color: var(--pui-text);'),
    ('.wb-blk-tk-sheet > .wb-blk-tk-grip + .wb-blk-tk-head', 'padding-top: 6px;'),
    ('.wb-blk-tk-grip', 'position: relative; box-sizing: border-box; display: flex; flex: none; align-items: center; justify-content: center; width: 100%; height: 24px; padding: 0; border-radius: 0;'),
    ('.wb-blk-tk-grip::before', 'content: ""; position: absolute; left: 0; right: 0; top: -20px; height: 20px;'),
    ('.wb-blk-tk-bar', 'display: block; width: 40px; height: 4px; border-radius: 2px; background-color: var(--pui-muted);'),
]

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
# the boards' own drawings of the three new icons, as files of icons/
ICONS = {
    "arrow-left": '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/></svg>',
    "circle-x": '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/></svg>',
    "undo": '<path d="M3 7v6h6"/><path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"/></svg>',
}

# The boards' captions, verbatim and in the boards' order (UB-16, then UB-16b).
CAPTIONS = [
    'Head, opened from a feed line or a lane notch\'s "Open task": the task\'s title whole, Close, and the state word under it, as the soft badge in the state\'s colour',
    'Head, opened from another drawer content: "Back to <opener>" on the first line, the link-style button of "Back to the city", with Close at the right; here opened from Ada\'s drawer, Tasks (world-layout REQ-19)',
    'Head, opened from a room board\'s row: "Back to Engineering", the board\'s own title',
    "Head, a long title: shown whole on as many lines as it needs, never cut (activity EDGE-3); Close stays on the first line",
    'Head, keyboard focus on "Back to Ada": the library\'s ring (2 px, offset 2 px); Enter returns to Ada\'s drawer, as Escape does',
    "Open question, a labelled placeholder: the task's agent and its request (activity OPEN-16, a NEEDS-USER question); nothing else is drawn for it",
    "Run, done: its number and skill, the state word, the start time at the right; then its ending (today's ending words), its duration and its cost",
    'Run, running: the duration so far, and a cost the runtime has not recorded yet reads "unknown", never a number',
    "Run, cancelled: the muted state word; no ending",
    "Error: the task read failed",
    "Run, failed: the failure word from the runtime's closed list with the circle-x mark, in the error ink; the runtime's sentence for it as text; and the command the read gives, with Copy (activity REQ-46)",
    "Run, failed, with no command in the read: the failure word and the sentence only; the page builds no command",
    "Copy of the run's command, keyboard focus",
    'Retry, on a failed or blocked task: the library\'s outline button, one control high, named "Retry task t-0415"',
    'Retry, sent: "Retrying..." with the scale\'s spinner, the button disabled until the answer; under reduced motion the spinner holds still. No consent and no card is asked (activity REQ-50)',
    "Retry, refused: the service's sentence beside it, in the soft error note, and Retry stays for another try",
    "Retry, withheld: the page's permissions do not allow retry, so no button is drawn and the line stands in its place",
    "Held: the runtime's reason, then each command that gets past it, with Copy",
    'Failed (the default): opened from the feed\'s task line. Retry, then the task\'s one run (as SCREEN-8 draws it): it timed out and the read gives a command; the run that ended when the adapter failed is drawn in "Run, failed, with no command in the read"',
    "Held: a ready task the dispatcher does not start; the runtime's reason and its command, then its earlier run. No Retry: the task is not failed or blocked",
    "Done: one run with its ending; no Retry",
    "Error: the read failed. The head names the task by the id in its route, since the read gave no title",
    "Cancelled: one cancelled run; no Retry",
    'The same failed task opened from Ada\'s drawer, on a page whose permissions withhold retry: "Back to Ada" at the head, the withheld line in Retry\'s place',
    'Blocked: the last run ended with "Blocked, an input is missing", so the task offers Retry',
    "After Retry: the next read gives the task as ready; Retry is gone and the failed runs stay in place (activity REQ-62)",
    "Running: the run in progress, its duration so far and its cost unknown; no Retry",
    'Request detail, the default (the request "#12 · Add the pricing page", opened from a team-channel request line or a feed line): the head holds the title whole and the state badge with "2 of 5 steps done · now in Engineering"; the body holds "Steps" with its count and one row for each task, then the link "Decisions of this request" with the count waiting for you (opens the decision, s5) and "Messages between agents" (opens the chain, s9). Route #/p/northwind-site/request/12',
    "Request detail with what was chosen for it: under the state line, one muted line names the model and the language; only what was chosen is named",
    'Head, opened from another drawer content (here the team channel\'s request line): "Back to Team" on the first line, with Close at the right, then the title whole and the state line',
    'Steps alone: the rows by state, each the step\'s number (a check mark once done), the task\'s title whole, and under it the agent (the avatar with its state mark, the name) and the task\'s state word, "done", "running", "ready" or "waiting for you"; a row is one link that opens the task\'s detail (SCREEN-8, a task\'s own half)',
    "Step, hover: the sunken fill; keyboard focus: the ring inside the row (offset -2 px); the arrow keys move through the rows and Enter opens the task's detail",
    "Links, keyboard focus: the ring on the decision link, then on the messages link (Tab order: Close, the steps, the decision link, the messages link)",
    'Error: the request read failed; the head names the request by its number, "Request #12", since the read gave no title',
    "On a computer (868 px, the narrowest the layout serves): the detail opened from the feed's task line, in the 380 px drawer over the world, 8 px left of the column at the right edge that holds the agent rail and the floating world group, with the list at the left edge; the feed's closed line stands at the foot of the screen with its handle above it, and the group's bottom edge is level with the drawer's (the drawer, the list and the group stop above the handle, 730 px tall). Escape closes the drawer",
    'On the phone (390 px): the same detail in the bottom sheet at half, its handle on top ("Panel size, half"); the body scrolls inside. The agent row stands at the foot of the world, on the line where the zoom buttons stand (this frame draws no zoom group, so the row stands 16 px from the right edge, 16 px above the sheet).',
    "Lead line: one muted line says what the list holds (block rule 29)",
    "Section head with its count right after the title (the Drawer section row)",
    'Item, a review approved between agents: the kind badge, the review\'s title and under it its task, "#<request number> · <task title>", the time it was approved and a chevron; the whole row is one button that opens the card',
    "Item, a decision taken under a delegation: under its title the resolving agent (the avatar with its state mark, then the name, with the link look inside the row) and the delegation",
    "Item, hover: the sunken fill; the avatar's mark takes the sunken ring",
    "Item, keyboard focus: the ring inside the row (offset -2 px); the arrow keys move through the list, Enter opens the card (FLOW-34)",
    "Item, a long title: cut with an ellipsis and shown whole in the one tooltip, on hover and on keyboard focus, dismissible with Escape",
    "Reopen refused: the service's sentence under Reopen (here a run of the task is in progress)",
    "The count past the 10: a muted line under the section's head, from the read's total (12) and the 10 lines the feed shows",
    'The card\'s head, opened from an item: "Back to the day\'s decisions" on its own line, then block 15\'s head (the kind, the agent who asked with the project, the age, Close) and its resolved line "decided by <agent> under delegation "<delegation>"" with Reopen. The card itself is block 15\'s: only its head and its resolved line are drawn here',
    'Keyboard focus on "Back to the day\'s decisions": Enter, or Escape, returns to the list at its route',
    "Resolved line and Reopen, keyboard focus on Reopen. Reopen adds a reversal record and opens a new decision for you with the same body (decisions REQ-46)",
    "Reopened: the agent's resolution keeps its resolved line, Reopen is gone, and the line of the reversal record stands under it (decisions REQ-56); the new question waits in the inbox",
    "Reopen withheld: the page's policy does not allow it, so no button and the line in its place (FLOW-34)",
    "The list (the default): the lead line, then the two sections with their counts",
    "Loading: the scale's spinner and one line; under reduced motion the spinner holds still",
    "Empty: no decision taken by an agent on that day (a copied link or Back to a quiet day)",
    "Error: the summary read failed",
    "On a computer (868 px): the list in the 380 px drawer over the world, 8 px left of the column at the right edge that holds the agent rail and the floating world group, with the list of agents at the left edge; the feed's closed line stands at the foot with its handle above it, and the group's bottom edge is level with the drawer's (the drawer, the list and the group stop above the handle, 730 px tall). Escape closes it",
    "On the phone (390 px): the same list in the bottom sheet at half, its handle on top; the body scrolls inside. The agent row stands at the foot of the world, on the line where the zoom buttons stand (this frame draws no zoom group, so the row stands 16 px from the right edge, 16 px above the sheet).",
]


def ub16_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-16 task detail and the day's decisions --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules, the icons and the modules --------------------------------------------------------------------------------------


def test_the_task_detail_rules():
    section = strip_comments(ub16_section())
    lines = [ln for ln in section.splitlines() if ln.strip()]
    assert [ln.split(" {", 1)[0] for ln in lines] == [s for s, _ in RULES], "the section holds exactly the rules of the table, in order"
    for selector, text in RULES:
        assert rule(selector) == declarations(text), selector
        assert "wb-blk-tk" in selector, f"{selector!r}: every rule of the block is in its own part of the namespace"
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(", section), "no colour literal and no image in the section"
    # the inks are the library's (--pui-*-ink), with the page's own mix while the vendored library lacks them (OPEN-4)
    assert rule(".wb-blk-tk-fail")["color"] == "var(--pui-error-ink, var(--wb-ink-error))"
    assert rule(".wb-blk-tk-sw-waiting")["color"] == "var(--pui-warn-ink, var(--wb-ink-warn))"
    assert "--wb-ink-success" not in section


def test_the_three_new_icons_are_files_and_names():
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name, shape in ICONS.items():
        assert (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8") == WRAPPER + shape + "\n", name
    for name in (*ICONS, "x", "circle-alert", "check", "chevron-right", "inbox", "message-square"):
        assert f'"{name}"' in listed
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base


def test_the_modules_draw_with_icon_files_and_reach_nothing():
    for name in MODULES:
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert text.startswith("// @ts-check"), name
        assert "<svg" not in text and "innerHTML" not in text and "location" not in text, name
    model = (BLOCKS / "task-detail-model.js").read_text(encoding="utf-8")
    assert "document" not in model.replace("No document.", ""), "the model is pure"


# --- the model ------------------------------------------------------------------------------------------------------------------

MODEL = r"""
import * as m from "@JS@/blocks/task-detail-model.js";
console.log(JSON.stringify({
  tones: ["failed", "blocked", "running", "done", "ready", "cancelled", "held", "queued", undefined].map(m.stateTone),
  costs: [1.26, 0, 0.01, null, undefined, NaN].map(m.costWord),
  retry: ["failed", "blocked", "ready", "done", "running", "cancelled", undefined].map(m.retryOffered),
  task: [m.taskRegionName("ready", { id: "t-0415", state: "failed" }), m.taskRegionName("ready", { id: "t-0416", state: "ready", held: { reason: "x", commands: [] } }),
    m.taskRegionName("error", { id: "t-0415" }), m.taskRegionName("ready", { id: "t-0415", state: "failed" }, "half")],
  run: m.runName({ number: 88, state: "failed" }),
  request: [m.requestRegionName("ready", { number: 12, state: "running" }), m.requestRegionName("error", { number: 12 }), m.requestTitle({ number: 12, title: "Add the pricing page" }),
    m.requestTitle({ number: 12 }), m.progressLine({ done: 2, total: 5, room: "Engineering" }), m.stepsName({ done: 2, total: 5 })],
  step: m.stepName({ n: 3, title: "Build the pricing page", agent: "Ada", state: "running" }),
  words: ["running", "waiting for you", "ready", "done"].map(m.stepWordClass),
  marks: ["working", "waiting for you", "idle", "off"].map(m.markOf),
  items: [m.dayItemName({ kind: "review", title: "Review the pricing page copy", task: "#12 · Build the pricing page", time: "11:40" }),
    m.dayItemName({ kind: "question", title: "Which plan is the default on the pricing page?", agent: "Ada", delegation: "pricing-reviews", time: "16:20" })],
  day: [m.dayRegionName("2026-11-29", "ready", false), m.dayRegionName("2026-11-29", "loading", false), m.dayRegionName("2026-11-29", "ready", true),
    m.dayRegionName("2026-11-29", "error", false), m.dayRegionName("2026-11-29", "ready", false, "half")],
  ten: [m.pastTenNote(12), m.pastTenNote(10), m.pastTenNote(3)],
  card: [m.decidedName({ kind: "question", asker: "Bruno", project: "Northwind site", agent: "Ada", delegation: "pricing-reviews" }),
    m.resultChip({ kind: "question", outcome: "answered" }), m.reversalLine("question"), m.reversalLine("review")],
  names: [m.retryName("t-0415"), m.copyName("Run the next task from the terminal"), m.gripName("half"), m.backWord("Ada"), m.waitingName(1)],
}));
"""


@needs_node
def test_the_model_words_and_names(tmp_path):
    o = run_node(tmp_path, MODEL)
    assert o["tones"] == ["error", "error", "success", "muted", "muted", "muted", "muted", "muted", "muted"]
    assert o["costs"] == ["$1.2600", "$0.0000", "$0.0100", "unknown", "unknown", "unknown"], "a cost not recorded reads unknown, never a number"
    assert o["retry"] == [True, True, False, False, False, False, False], "Retry is offered on a failed or blocked task only (activity REQ-50)"
    assert o["task"] == ["Task t-0415, failed", "Task t-0416, ready, held", "Task t-0415, the read failed", "Task t-0415, failed, half"]
    assert o["run"] == "Run #88, failed"
    assert o["request"] == ["Request #12, running", "Request #12", "#12 · Add the pricing page", "Request #12", "2 of 5 steps done · now in Engineering", "Steps, 2 of 5 done"]
    assert o["step"] == "Step 3, Build the pricing page, Ada, running"
    assert o["words"] == ["wb-blk-tk-sw-working", "wb-blk-tk-sw-waiting", "wb-blk-t-muted", "wb-blk-t-muted"]
    assert o["marks"] == ["is-working", "is-waiting", "", ""]
    assert o["items"] == [
        "review, Review the pricing page copy, approved between agents, task #12 · Build the pricing page, 11:40",
        'question, Which plan is the default on the pricing page?, decided by Ada under delegation "pricing-reviews", 16:20',
    ]
    assert o["day"] == ["Decisions agents took on 2026-11-29", "Decisions agents took on 2026-11-29, loading", "Decisions agents took on 2026-11-29, empty",
                        "Decisions agents took on 2026-11-29, the read failed", "Decisions agents took on 2026-11-29, half"]
    assert o["ten"] == ["12 decided under a delegation this day; the first 10 are also in the feed.", "", ""]
    assert o["card"] == ['Question from Bruno, Northwind site, decided by Ada under delegation "pricing-reviews"', "Question answered",
                         "Reopened by you. A new question waits for you.", "Reopened by you. A new review waits for you."]
    assert o["names"] == ["Retry task t-0415", "Copy: Run the next task from the terminal", "Panel size, half", "Back to Ada", "1 waiting for you"]


# --- the task detail ------------------------------------------------------------------------------------------------------------

TASK_JS = r"""
import "@FAKE@";
import { createTaskDetail } from "@JS@/blocks/task-detail.js";
const calls = [];
const RETRY = "openhora retry --task t-0415 --timeout 60m --project northwind-site";
const runs = [
  { number: 81, skill: "build-page 1.2.0", state: "failed", time: "09:20", failure: "The adapter failed", duration: "2 min", cost: 0.03, sentence: "adapter-a stopped with exit code 1 before its first answer." },
  { number: 88, skill: "build-page 1.2.0", state: "failed", time: "10:05", failure: "Timed out", duration: "30 min", cost: 0.42, sentence: "The run passed its time limit of 30 minutes.", command: RETRY },
];
const task = { id: "t-0415", title: "Build the preview", state: "failed", runs };
const d = createTaskDetail({ onClose: () => calls.push("close"), onBack: () => calls.push("back"), onRetry: (id) => calls.push(`retry ${id}`), onCopy: (c) => calls.push(`copy ${c}`) });
const texts = (sel) => d.el.querySelectorAll(sel).map((n) => n.textContent);
const attrs = (sel, a) => d.el.querySelectorAll(sel).map((n) => n.attrs[a] || null);
const snap = () => ({ name: d.el.attrs["aria-label"], cls: d.el.attrs.class, role: d.el.attrs.role, title: texts(".wb-blk-tk-title"), badges: texts(".wb-blk-tk-state .pui-badge"),
  badgeCls: attrs(".wb-blk-tk-state .pui-badge", "class"), back: texts(".wb-blk-tk-back"), close: attrs(".wb-blk-icon-sm", "aria-label"),
  retry: d.el.querySelectorAll(".wb-blk-tk-retry").map((b) => ({ label: b.attrs["aria-label"], text: b.textContent, busy: b.attrs["aria-busy"] || null, disabled: "disabled" in b.attrs,
    spin: b.querySelectorAll(".wb-blk-spin-12").length })),
  notes: texts(".wb-blk-note-text"), withheld: texts(".wb-blk-tk-withheld"), sections: attrs(".wb-blk-tk-sect", "aria-label"), counts: texts(".wb-blk-tk-sect-h .pui-badge"),
  runs: attrs(".wb-blk-tk-run", "aria-label"), heads: texts(".wb-blk-tk-run-head"), kv: d.el.querySelectorAll(".wb-blk-tk-kv").map((k) => k.children.map((c) => c.textContent)),
  fail: attrs(".wb-blk-tk-fail .wb-icon", "class"), sentences: texts(".wb-blk-tk-sentence"), commands: texts(".wb-blk-tk-command-code"), copies: attrs(".wb-blk-tk-copy", "aria-label"),
  held: texts(".wb-blk-tk-held"), heldLabels: d.el.querySelectorAll(".wb-blk-tk-cmd").map((c) => c.children[0]).filter((c) => c && (c.attrs.class || "").includes("wb-blk-t-small")).map((c) => c.textContent),
  order: d.el.querySelector(".wb-blk-tk-body").children.map((c) => c.attrs["aria-label"] || c.attrs.class) });
const out = {};
d.set({ state: "ready", task });
out.failed = snap();
const close = d.el.querySelector(".wb-blk-icon-sm");
const retry = d.el.querySelector(".wb-blk-tk-retry");
retry.click();
d.el.querySelectorAll(".wb-blk-tk-copy")[0].click();
close.click();
const esc = () => d.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
esc();
d.set({ state: "ready", task, retry: { permitted: true, status: "sending" } });
out.sending = snap();
d.el.querySelector(".wb-blk-tk-retry").click();   // sent: a second press sends nothing
d.set({ state: "ready", task, retry: { permitted: true, status: "refused", refusal: "The task is already ready: it was retried from the terminal." } });
out.refused = snap();
out.kept = { close: close.dropped || 0, retry: retry.dropped || 0, same: d.el.querySelector(".wb-blk-tk-retry") === retry, closeSame: d.el.querySelector(".wb-blk-icon-sm") === close };
d.set({ state: "ready", task, back: "Ada", retry: { permitted: false } });
out.withheld = snap();
esc();
d.set({ state: "ready", task: { ...task, state: "ready" } });
out.after = snap();
d.set({ state: "ready", task: { id: "t-0416", title: "Add the questions to the pricing page", state: "ready", runs: [], held: { reason: "The next task waits because dispatch is off.",
  commands: [{ label: "Run the next task from the terminal", command: "openhora run-next --project northwind-site" }] } } });
out.held = snap();
d.el.querySelector(".wb-blk-tk-copy").click();
d.set({ state: "error", task: { id: "t-0415" } });
out.error = snap();
d.set({ state: "ready", task: { id: "t-0417", title: "Write the pricing page", state: "running", runs: [{ number: 90, skill: "build-page 1.2.0", state: "running", time: "10:38", ending: null, duration: "for 4 min", cost: null }] } });
out.running = snap();
const sheet = createTaskDetail({ onClose() {}, onRetry() {}, onCopy() {}, onGrip: () => calls.push("grip"), size: "half" });
sheet.set({ state: "ready", task });
sheet.el.children[0].click();
out.sheet = { name: sheet.el.attrs["aria-label"], cls: sheet.el.attrs.class, grip: sheet.el.children[0].attrs["aria-label"], first: sheet.el.children[0].attrs.class, bar: sheet.el.children[0].children[0].attrs.class };
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_task_detail_in_each_state(tmp_path):
    o = run_node(tmp_path, TASK_JS)
    f = o["failed"]
    assert f["cls"] == "wb-blk wb-blk-tk pui-card wb-blk-drawer" and f["role"] == "region" and f["name"] == "Task t-0415, failed"
    assert f["title"] == ["Build the preview"] and f["badges"] == ["failed"] and f["badgeCls"] == ["pui-badge pui-soft pui-error wb-blk-tk-badge"]
    assert f["back"] == [] and f["close"] == ["Close"]
    assert f["retry"] == [{"label": "Retry task t-0415", "text": "Retry", "busy": None, "disabled": False, "spin": 0}]
    assert f["order"] == ["wb-blk-tk-actions", "Runs"], "Retry first, then the runs"
    assert f["counts"] == ["2"] and f["runs"] == ["Run #88, failed", "Run #81, failed"], "the runs newest first, with their count"
    assert f["heads"] == ["Run #88build-page 1.2.0failed10:05", "Run #81build-page 1.2.0failed09:20"]
    assert f["kv"] == [["Failure", "Timed out", "Duration", "30 min", "Cost", "$0.4200"], ["Failure", "The adapter failed", "Duration", "2 min", "Cost", "$0.0300"]]
    assert f["fail"] == ["wb-icon wb-icon-circle-x wb-i14"] * 2, "the failure word after the circle-x mark"
    assert f["sentences"] == ["The run passed its time limit of 30 minutes.", "adapter-a stopped with exit code 1 before its first answer."]
    assert f["commands"] == ["openhora retry --task t-0415 --timeout 60m --project northwind-site"], "the command the read gives, and none built by the page"
    assert f["copies"] == ["Copy the command"]
    s = o["sending"]
    assert s["retry"] == [{"label": "Retry task t-0415", "text": "Retrying...", "busy": "true", "disabled": True, "spin": 1}]
    r = o["refused"]
    assert r["retry"][0]["text"] == "Retry" and not r["retry"][0]["disabled"] and r["notes"] == ["The task is already ready: it was retried from the terminal."]
    assert o["kept"] == {"close": 0, "retry": 0, "same": True, "closeSame": True}, "a re-render keeps Close and Retry in the page"
    w = o["withheld"]
    assert w["retry"] == [] and w["withheld"] == ["The project's settings do not allow this on the page: retry."] and w["back"] == ["Back to Ada"]
    assert w["title"] == ["Build the preview"] and w["close"] == ["Close"]
    a = o["after"]
    assert a["retry"] == [] and a["withheld"] == [] and a["badges"] == ["ready"] and a["runs"] == ["Run #88, failed", "Run #81, failed"], "after Retry the runs stay"
    h = o["held"]
    assert h["name"] == "Task t-0416, ready, held" and h["badges"] == ["ready", "held"] and h["retry"] == []
    assert h["sections"] == ["Held", "Runs"] and h["held"] == ["The next task waits because dispatch is off."]
    assert h["heldLabels"] == ["Run the next task from the terminal"] and h["copies"] == ["Copy: Run the next task from the terminal"] and h["counts"] == ["0"]
    e = o["error"]
    assert e["name"] == "Task t-0415, the read failed" and e["title"] == ["Task t-0415"] and e["badges"] == [] and e["notes"] == ["The read failed."] and e["runs"] == []
    run = o["running"]
    assert run["retry"] == [] and run["badgeCls"] == ["pui-badge pui-soft pui-success wb-blk-tk-badge"]
    assert run["kv"] == [["Ending", "-", "Duration", "for 4 min", "Cost", "unknown"]]
    assert o["sheet"] == {"name": "Task t-0415, failed, half", "cls": "wb-blk wb-blk-tk pui-card wb-blk-tk-sheet", "grip": "Panel size, half",
                          "first": "pui-btn pui-link pui-surface wb-blk-tk-grip", "bar": "wb-blk-tk-bar"}
    assert o["calls"] == ["retry t-0415", "copy openhora retry --task t-0415 --timeout 60m --project northwind-site", "close", "close", "back",
                          "copy openhora run-next --project northwind-site", "grip"], "Escape closes; with Back to <opener> it goes back; a sent Retry is not sent again"


# --- the request detail ---------------------------------------------------------------------------------------------------------

REQUEST_JS = r"""
import "@FAKE@";
import { createRequestDetail } from "@JS@/blocks/request-detail.js";
const calls = [];
const request = { number: 12, title: "Add the pricing page", state: "running", done: 2, total: 5, room: "Engineering", waiting: 1, steps: [
  { n: 1, title: "Write the pricing copy", agent: "Bruno", agentState: "waiting for you", state: "done", taskId: "t-0410" },
  { n: 2, title: "Design the pricing cards", agent: "Clara", agentState: "idle", state: "done", taskId: "t-0411" },
  { n: 3, title: "Build the pricing page", agent: "Ada", agentState: "working", state: "running", taskId: "t-0412" },
  { n: 4, title: "Post the pricing launch on Telegram", agent: "Bruno", agentState: "waiting for you", state: "waiting for you", taskId: "t-0413" },
  { n: 5, title: "Check the live page", agent: "Ada", agentState: "working", state: "ready", taskId: "t-0414" }] };
const d = createRequestDetail({ onClose: () => calls.push("close"), onBack: () => calls.push("back"), stepHref: (id) => `#/p/northwind-site/task/${id}`,
  decisionsHref: "#/p/northwind-site/request/12/decisions", messagesHref: "#/p/northwind-site/request/12/messages" });
d.set({ state: "ready", request });
const steps = d.el.querySelectorAll(".wb-blk-tk-step");
const list = d.el.querySelector(".wb-blk-tk-steps");
const key = (k) => list.listeners.keydown.forEach((fn) => fn({ key: k, preventDefault() {} }));
steps[0].focus(); key("ArrowDown"); const afterDown = steps.indexOf(document.activeElement); key("End"); const afterEnd = steps.indexOf(document.activeElement);
const out = {
  name: d.el.attrs["aria-label"], title: d.el.querySelector(".wb-blk-tk-title").textContent, state: d.el.querySelector(".wb-blk-tk-state").children.map((c) => [c.attrs.class, c.textContent]),
  listName: list.attrs["aria-label"], tag: list.tagName, count: d.el.querySelector(".wb-blk-tk-sect-h").textContent,
  steps: steps.map((s) => ({ tag: s.tagName, href: s.attrs.href, label: s.attrs["aria-label"], title: s.attrs.title, cls: s.attrs.class,
    n: s.children[0].textContent, check: s.children[0].children[0].attrs ? s.children[0].children[0].attrs.class : null, t: s.children[1].textContent,
    avatar: s.querySelector(".wb-blk-avatar").attrs["aria-label"], mark: s.querySelector(".wb-blk-avatar-mark").attrs.class,
    name: s.querySelector(".wb-blk-name-link").textContent, word: [s.children[2].children[2].attrs.class, s.children[2].children[2].textContent] })),
  links: d.el.querySelectorAll(".wb-blk-tk-link").map((a) => ({ href: a.attrs.href, text: a.textContent, icon: a.children[0].attrs.class, badge: a.querySelector(".pui-badge") ? [a.querySelector(".pui-badge").attrs.class, a.querySelector(".pui-badge").attrs["aria-label"]] : null })),
  afterDown, afterEnd,
};
d.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {} }));
d.set({ state: "ready", request, back: "Team" });
out.back = d.el.querySelector(".wb-blk-tk-back").textContent;
d.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {} }));
d.set({ state: "error", request: { number: 12 } });
out.error = { name: d.el.attrs["aria-label"], title: d.el.querySelector(".wb-blk-tk-title").textContent, note: d.el.querySelector(".wb-blk-note-text").textContent, state: d.el.querySelector(".wb-blk-tk-state") };
d.set({ state: "ready", request: { ...request, waiting: 0 } });
out.none = d.el.querySelectorAll(".wb-blk-tk-link .pui-badge").length;
const chosenOf = () => d.el.querySelectorAll(".wb-blk-tk-chosen").map((x) => [x.tagName, x.attrs.class, x.textContent]);
out.notChosen = chosenOf();
d.set({ state: "ready", request: { ...request, chosen: "Model: auto \u00b7 Language: en" } });
out.chosen = chosenOf();
out.stack = d.el.querySelector(".wb-blk-tk-stack").children.map((c) => c.attrs.class);
d.set({ state: "ready", request });
out.gone = chosenOf();
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_request_detail_its_steps_and_links(tmp_path):
    o = run_node(tmp_path, REQUEST_JS)
    assert o["name"] == "Request #12, running" and o["title"] == "#12 · Add the pricing page"
    assert o["state"] == [["pui-badge pui-soft pui-success wb-blk-tk-badge", "running"], ["wb-blk-t-small wb-blk-t-muted wb-blk-tk-prog", "2 of 5 steps done · now in Engineering"]]
    assert o["listName"] == "Steps, 2 of 5 done" and o["tag"] == "OL" and o["count"] == "Steps5"
    labels = ["Step 1, Write the pricing copy, Bruno, done", "Step 2, Design the pricing cards, Clara, done", "Step 3, Build the pricing page, Ada, running",
              "Step 4, Post the pricing launch on Telegram, Bruno, waiting for you", "Step 5, Check the live page, Ada, ready"]
    assert [s["label"] for s in o["steps"]] == labels
    assert [s["href"] for s in o["steps"]] == [f"#/p/northwind-site/task/t-04{n}" for n in (10, 11, 12, 13, 14)], "a row is one link to the task's detail"
    assert all(s["tag"] == "A" and "wb-blk-inset-focus" in s["cls"] for s in o["steps"]), "the ring inside the row"
    assert [s["check"] for s in o["steps"]] == ["wb-icon wb-icon-check wb-i12"] * 2 + [None] * 3 and [s["n"] for s in o["steps"]][2:] == ["3", "4", "5"]
    assert [s["avatar"] for s in o["steps"]] == ["Bruno, waiting for you", "Clara, idle", "Ada, working", "Bruno, waiting for you", "Ada, working"]
    assert [s["mark"] for s in o["steps"]] == ["wb-blk-avatar-mark is-waiting", "wb-blk-avatar-mark", "wb-blk-avatar-mark is-working", "wb-blk-avatar-mark is-waiting", "wb-blk-avatar-mark is-working"]
    assert [s["word"] for s in o["steps"]] == [["wb-blk-t-small wb-blk-t-muted", "done"], ["wb-blk-t-small wb-blk-t-muted", "done"], ["wb-blk-t-small wb-blk-tk-sw-working", "running"],
                                              ["wb-blk-t-small wb-blk-tk-sw-waiting", "waiting for you"], ["wb-blk-t-small wb-blk-t-muted", "ready"]]
    assert o["links"] == [
        {"href": "#/p/northwind-site/request/12/decisions", "text": "Decisions of this request1", "icon": "wb-icon wb-icon-inbox wb-i16", "badge": ["pui-badge pui-soft pui-warn pui-rounded-full", "1 waiting for you"]},
        {"href": "#/p/northwind-site/request/12/messages", "text": "Messages between agents", "icon": "wb-icon wb-icon-message-square wb-i16", "badge": None},
    ]
    assert o["afterDown"] == 1 and o["afterEnd"] == 4, "the arrow keys move through the rows"
    assert o["back"] == "Back to Team"
    assert o["error"] == {"name": "Request #12", "title": "Request #12", "note": "The read failed.", "state": None}
    assert o["none"] == 0, "no count when nothing waits"
    assert o["notChosen"] == [] and o["gone"] == [], "no line when neither a model nor a language was chosen"
    assert o["chosen"] == [["P", "wb-blk-t-small wb-blk-t-muted wb-blk-tk-chosen", "Model: auto \u00b7 Language: en"]], "one small muted line"
    assert o["stack"] == ["wb-blk-tk-state", "wb-blk-t-small wb-blk-t-muted wb-blk-tk-chosen"], "under the state line"
    assert o["calls"] == ["close", "back"]


# --- the day's decisions and the card's head -------------------------------------------------------------------------------------

DAY_JS = r"""
import "@FAKE@";
import { createDayDecisions, createDecidedCard } from "@JS@/blocks/day-decisions.js";
const calls = [];
const reviews = [{ id: 41, kind: "review", title: "Review the pricing page copy", task: "#12 · Build the pricing page", time: "11:40" },
  { id: 42, kind: "review", title: "Review the launch post", task: "#13 · Write the launch post", time: "15:05" }];
const delegated = [{ id: 51, kind: "question", title: "Which plan is the default on the pricing page?", agent: "Ada", agentState: "working", delegation: "pricing-reviews", time: "16:20" },
  { id: 52, kind: "question", title: "May the annual discount show on the plans table?", agent: "Ada", agentState: "working", delegation: "pricing-reviews", time: "17:45" }];
const d = createDayDecisions({ onClose: () => calls.push("close"), onOpenItem: (id) => calls.push(`open ${id}`) });
const body = () => d.el.querySelector(".wb-blk-tk-body");
const snap = () => ({ name: d.el.attrs["aria-label"], busy: d.el.attrs["aria-busy"] || null, title: d.el.querySelector(".wb-blk-tk-title").textContent,
  num: d.el.querySelector(".wb-blk-tk-num").textContent, body: body().children.map((c) => [c.attrs.class, c.attrs["aria-label"] || c.textContent]) });
const out = {};
d.set({ state: "loading", day: "2026-11-29" }); out.loading = snap();
d.set({ state: "error", day: "2026-11-29" }); out.error = snap();
d.set({ state: "ready", day: "2026-11-29" }); out.empty = snap();
d.set({ state: "ready", day: "2026-11-29", reviews, delegated, delegatedTotal: 12 }); out.list = snap();
out.heads = d.el.querySelectorAll(".wb-blk-tk-sect-h").map((x) => x.textContent);
out.note = d.el.querySelectorAll(".wb-blk-tk-note").map((x) => x.textContent);
const rows = d.el.querySelectorAll(".wb-blk-tk-row");
out.rows = rows.map((r) => ({ label: r.attrs["aria-label"], type: r.attrs.type, cls: r.attrs.class, badge: [r.children[0].attrs.class, r.children[0].textContent],
  title: r.querySelector(".wb-blk-tk-row-title").textContent, meta: r.querySelector(".wb-blk-tk-row-meta").children.map((c) => c.attrs.class || c.textContent),
  time: r.querySelector(".wb-blk-tk-time").textContent, chevron: r.children[3].attrs.class, tip: r.attrs["aria-describedby"] }));
rows[2].click();
const list = body();
const key = (k) => list.listeners.keydown.forEach((fn) => fn({ key: k, preventDefault() {} }));
rows[0].focus(); key("ArrowDown"); key("ArrowDown"); out.arrow = rows.indexOf(document.activeElement);
// the tooltip: only for a cut title, on hover and on keyboard focus; Escape hides it and stops there
const row = rows[3], tip = row.parent.children[1], title = row.querySelector(".wb-blk-tk-row-title");
const fire = (type, ev = {}) => (row.listeners[type] || []).forEach((fn) => fn(ev));
const seen = [];
fire("mouseenter"); seen.push(tip.hidden);
title.scrollWidth = 420; title.clientWidth = 260;
fire("mouseenter"); seen.push(tip.hidden);
fire("mouseleave"); seen.push(tip.hidden);
row.matches = (s) => s === ":focus-visible"; row.focus(); fire("focus"); seen.push(tip.hidden);
let stopped = false; fire("keydown", { key: "Escape", stopPropagation() { stopped = true; } }); seen.push(tip.hidden);
fire("focus"); fire("blur"); seen.push(tip.hidden);
out.tip = { seen, stopped, role: tip.attrs.role, cls: tip.attrs.class, text: tip.textContent, id: tip.attrs.id === row.attrs["aria-describedby"] };
d.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {} }));
d.set({ state: "ready", day: "2026-11-29", reviews, delegated: [], delegatedTotal: 0 });
out.onlyReviews = d.el.querySelectorAll(".wb-blk-tk-sect").map((s) => s.attrs["aria-label"]);

const card = createDecidedCard({ onBack: () => calls.push("back"), onClose: () => calls.push("card close"), onReopen: () => calls.push("reopen"), agentHref: (a) => `#/p/northwind-site/agent/${a.toLowerCase()}` });
const decided = { kind: "question", asker: "Bruno", askerState: "waiting for you", project: "Northwind site", age: "2 h", title: "Which plan is the default on the pricing page?",
  outcome: "answered", agent: "Ada", agentState: "working", delegation: "pricing-reviews" };
const csnap = () => ({ reopen: card.el.querySelectorAll(".wb-blk-tk-reopen").map((b) => [b.textContent, b.children[0].attrs.class]),
  notes: card.el.querySelectorAll(".wb-blk-note-text").map((n) => n.textContent), withheld: card.el.querySelectorAll(".wb-blk-tk-withheld").map((n) => n.textContent),
  reversal: card.el.querySelectorAll(".wb-blk-tk-reversal").map((n) => n.textContent) });
card.set({ card: decided, reopen: "offer" });
out.card = { name: card.el.attrs["aria-label"], headFirst: card.el.querySelector(".wb-blk-tk-head").children[0].textContent,
  id: card.el.querySelector(".wb-blk-tk-cd-id").children.map((c) => [c.tagName, c.attrs.class, c.textContent, c.attrs["aria-label"] || null]),
  links: card.el.querySelectorAll("a.wb-blk-name-link").map((a) => [a.textContent, a.attrs.href]),
  avatars: card.el.querySelectorAll(".wb-blk-avatar").map((a) => [a.attrs.class, a.attrs["aria-label"]]),
  res: [card.el.querySelector(".wb-blk-tk-res").attrs.role, card.el.querySelector(".wb-blk-tk-res-chip").textContent, card.el.querySelector(".wb-blk-tk-res-title").textContent,
    card.el.querySelector(".wb-blk-tk-res-by").textContent], offer: csnap() };
const reopen = card.el.querySelector(".wb-blk-tk-reopen");
reopen.click();
card.set({ card: decided, reopen: "refused", refusal: "A run of this task is in progress. Reopen it after the run ends." }); out.cardRefused = csnap();
out.reopenKept = { dropped: reopen.dropped || 0, same: card.el.querySelector(".wb-blk-tk-reopen") === reopen };
card.set({ card: decided, reopen: "withheld" }); out.cardWithheld = csnap();
card.set({ card: decided, reopen: "reopened" }); out.cardReopened = csnap();
card.el.querySelector(".wb-blk-tk-back").click();
card.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {} }));
card.el.querySelector(".wb-blk-icon-sm").click();
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_days_decisions_and_the_cards_head(tmp_path):
    o = run_node(tmp_path, DAY_JS)
    assert o["loading"]["name"] == "Decisions agents took on 2026-11-29, loading" and o["loading"]["busy"] == "true"
    assert o["loading"]["body"] == [["wb-blk-loading", "Loading the decisions..."]]
    assert o["loading"]["title"] == "Decisions agents took on 2026-11-29" and o["loading"]["num"] == "2026-11-29", "the day in the text face"
    assert o["error"]["body"] == [["wb-blk-note pui-soft pui-error", "The read failed."]] and o["error"]["name"].endswith(", the read failed")
    assert o["empty"]["body"] == [["wb-blk-tk-empty", "Agents took no decision on this day."]] and o["empty"]["name"].endswith(", empty")
    assert o["list"]["name"] == "Decisions agents took on 2026-11-29" and o["list"]["busy"] is None
    assert o["list"]["body"] == [["wb-blk-t-small wb-blk-t-muted wb-blk-tk-lead", "Reviews approved between agents, and the decisions taken under a delegation beyond the first 10 shown in the feed."],
                                 ["wb-blk-tk-sect", "Reviews approved between agents"], ["wb-blk-tk-sect", "Decided under a delegation"]]
    assert o["heads"] == ["Reviews approved between agents2", "Decided under a delegation2"]
    assert o["note"] == ["12 decided under a delegation this day; the first 10 are also in the feed."]
    rows = o["rows"]
    assert [r["label"] for r in rows] == [
        "review, Review the pricing page copy, approved between agents, task #12 · Build the pricing page, 11:40",
        "review, Review the launch post, approved between agents, task #13 · Write the launch post, 15:05",
        'question, Which plan is the default on the pricing page?, decided by Ada under delegation "pricing-reviews", 16:20',
        'question, May the annual discount show on the plans table?, decided by Ada under delegation "pricing-reviews", 17:45',
    ]
    for r in rows:
        assert r["type"] == "button" and r["cls"] == "wb-blk-tk-row wb-blk-inset-focus" and r["badge"][0] == "pui-badge pui-soft pui-muted"
        assert r["chevron"] == "wb-icon wb-icon-chevron-right wb-i16"
    assert [r["badge"][1] for r in rows] == ["review", "review", "question", "question"] and [r["time"] for r in rows] == ["11:40", "15:05", "16:20", "17:45"]
    assert rows[0]["meta"] == ["#12 · Build the pricing page"]
    assert rows[2]["meta"] == ["wb-blk-avatar wb-blk-tk-avs", "wb-blk-name-link", 'under delegation "pricing-reviews"']
    assert o["arrow"] == 2
    assert o["tip"] == {"seen": [True, False, True, False, True, True], "stopped": True, "role": "tooltip", "cls": "pui-tooltip wb-blk-tk-tip",
                        "text": "May the annual discount show on the plans table?", "id": True}
    assert o["onlyReviews"] == ["Reviews approved between agents"], "a section with no item is not drawn"
    c = o["card"]
    assert c["name"] == 'Question from Bruno, Northwind site, decided by Ada under delegation "pricing-reviews"'
    assert c["headFirst"] == "Back to the day's decisions", "Back on its own line, first"
    assert c["id"] == [["SPAN", "pui-badge pui-soft pui-warn", "question", None], ["SPAN", "wb-blk-tk-cd-who", "Bruno· Northwind site", None],
                       ["SPAN", "wb-blk-t-small wb-blk-t-muted wb-blk-tk-cd-age", "2 h", None], ["BUTTON", "pui-btn pui-link pui-surface wb-blk-icon-sm", "", "Close"]]
    assert c["links"] == [["Bruno", "#/p/northwind-site/agent/bruno"], ["Ada", "#/p/northwind-site/agent/ada"]]
    assert c["avatars"] == [["wb-blk-avatar", "Bruno, waiting for you"], ["wb-blk-avatar wb-blk-tk-avs", "Ada, working"]]
    assert c["res"] == ["status", "Question answered", "Which plan is the default on the pricing page?", 'decided by Ada under delegation "pricing-reviews"']
    assert c["offer"] == {"reopen": [["Reopen", "wb-icon wb-icon-undo wb-i16"]], "notes": [], "withheld": [], "reversal": []}
    assert o["cardRefused"]["reopen"] == [["Reopen", "wb-icon wb-icon-undo wb-i16"]] and o["cardRefused"]["notes"] == ["A run of this task is in progress. Reopen it after the run ends."]
    assert o["reopenKept"] == {"dropped": 0, "same": True}
    assert o["cardWithheld"] == {"reopen": [], "notes": [], "withheld": ["The project's settings do not allow this on the page: reopen."], "reversal": []}
    assert o["cardReopened"] == {"reopen": [], "notes": [], "withheld": [], "reversal": ["Reopened by you. A new question waits for you."]}
    assert o["calls"] == ["open 51", "close", "reopen", "back", "back", "card close"], "an item opens its card; Escape on the card returns to the list"


# --- the gallery ---------------------------------------------------------------------------------------------------------------

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-16"]);
const section = main.querySelector("#ub-16");
const out = { title: section.children[0].textContent, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => ({
    state: cell.attrs["data-state"], caption: cell.querySelector("figcaption").textContent,
    focus: cell.querySelectorAll(".is-focus").map((n) => n.attrs["aria-label"] || n.textContent),
    hover: cell.querySelectorAll(".is-hover").length,
    tips: cell.querySelectorAll(".wb-blk-tk-tip").filter((t) => !t.hidden).map((t) => t.textContent),
    regions: cell.querySelectorAll("section").filter((s) => s.attrs.role === "region").map((s) => s.attrs["aria-label"]),
    text: cell.children[0].textContent,
  }));
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_gallery_draws_every_state_of_the_two_boards(tmp_path):
    states = [s for s in EXPECTED_STATES if s.startswith("ub-16/")]
    assert len(states) == len(CAPTIONS) == 56
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["title"] == "UB-16 · Task detail and the day's decisions"
    for mode in ("wb-gal-dark", "wb-gal-light"):
        cells = o["cells"][mode]
        assert [c["state"] for c in cells] == states
        assert [c["caption"] for c in cells] == CAPTIONS, "the captions are the boards', word for word"
        by = {c["state"]: c for c in cells}
        assert by["ub-16/head-back-focus"]["focus"] == ["Back to Ada"]
        assert by["ub-16/copy-focus"]["focus"] == ["Copy the command"]
        assert by["ub-16/retry"]["focus"] == ["Retry task t-0415"]
        assert by["ub-16/steps-hover-focus"]["hover"] == 1 and by["ub-16/steps-hover-focus"]["focus"] == ["Step 3, Build the pricing page, Ada, running"]
        assert by["ub-16/links-focus"]["focus"] == ["Decisions of this request1", "Messages between agents"]
        assert by["ub-16/day-item-hover"]["hover"] == 1 and by["ub-16/day-item-focus"]["focus"][0].startswith("review, Review the pricing page copy")
        assert by["ub-16/day-item-long"]["tips"] == ["May the annual discount, the student price and the yearly plan all show on the plans table at launch?"]
        assert by["ub-16/card-back-focus"]["focus"] == ["Back to the day's decisions"] and by["ub-16/card-reopen-focus"]["focus"] == ["Reopen"]
        assert by["ub-16/failed"]["regions"] == ["Task t-0415, failed"] and by["ub-16/held-drawer"]["regions"] == ["Task t-0416, ready, held"]
        assert by["ub-16/error"]["regions"] == ["Task t-0415, the read failed"] and by["ub-16/request-error"]["regions"] == ["Request #12"]
        assert by["ub-16/in-place-phone"]["regions"] == ["Task t-0415, failed, half"] and by["ub-16/day-in-place-phone"]["regions"] == ["Decisions agents took on 2026-11-29, half"]
        assert by["ub-16/blocked"]["text"].count("Retry") == 1 and "Blocked, an input is missing" in by["ub-16/blocked"]["text"]
        assert "OPEN-16 (NEEDS-USER)" in by["ub-16/open-16"]["text"], "the open question is drawn as a labelled placeholder"
        assert "Retrying..." in by["ub-16/retry-sending"]["text"] and "The project's settings do not allow this on the page: retry." in by["ub-16/withheld"]["text"]
        assert "Reopened by you. A new question waits for you." in by["ub-16/card-reopened"]["text"]


def test_the_gallery_places_the_drawer_and_the_sheet():
    css = (INTERFACE / "demo" / "gallery.css").read_text(encoding="utf-8")
    placed = re.search(r"^\.wb-gal-tk-placed \{ (.*) \}$", css, re.M).group(1)
    assert "top: 88px;" in placed and "right: calc(var(--wb-edge) + 46px + 8px);" in placed and "bottom: 82px;" in placed, "8 px left of the 46 px column, above the feed's handle"
    assert "width: 868px;" in re.search(r"^\.wb-gal-tk-screen \{ (.*) \}$", css, re.M).group(1)
    assert "width: 390px;" in re.search(r"^\.wb-gal-tk-phone \{ (.*) \}$", css, re.M).group(1)
    assert "height: 50%;" in re.search(r"^\.wb-gal-tk-half \{ (.*) \}$", css, re.M).group(1)
    js = (INTERFACE / "demo" / "gallery.js").read_text(encoding="utf-8")
    assert js.count("gallery-task_detail.js") == 1 and js.count("UB16") == 2, "one import line and one entry"


# --- the review's findings (group D) ---------------------------------------------------------------------------------------------

REVIEW = r"""
import "@FAKE@";
import { createTaskDetail, taskHead } from "@JS@/blocks/task-detail.js";
import { createDayDecisions, createDecidedCard, dayRow } from "@JS@/blocks/day-decisions.js";
const out = {};
// a task read without a title keeps its state and "held" badges; only a failed read drops them
const t = createTaskDetail({ onClose: () => {}, onRetry: () => {}, onCopy: () => {} });
const untitled = { id: "t-0415", title: null, state: "blocked", held: { reason: "Waiting for the budget.", commands: [] }, runs: [] };
t.set({ state: "ready", task: untitled });
const badges = () => t.el.querySelectorAll(".wb-blk-tk-state .pui-badge").map((b) => b.textContent);
out.untitled = [t.el.querySelector(".wb-blk-tk-title").textContent, badges()];
t.set({ state: "error", task: { id: "t-0415" } });
out.failed = badges();
out.alone = taskHead({ task: { id: "t-0416", state: "failed" } }).querySelectorAll(".wb-blk-tk-state .pui-badge").map((b) => b.textContent);
// the refusal under Retry is kept while its words stay the same (a new alert node is announced again); new words are a new note
const failed = { id: "t-0415", title: "Build the preview", state: "failed", runs: [] };
const refused = (refusal) => t.set({ state: "ready", task: failed, retry: { permitted: true, status: "refused", refusal } });
refused("A run of this task is in progress.");
const note = t.el.querySelector(".wb-blk-tk-actions .wb-blk-note");
refused("A run of this task is in progress.");
out.retryNote = [t.el.querySelector(".wb-blk-tk-actions .wb-blk-note") === note, note.dropped || 0];
refused("The task was removed.");
out.retryNew = t.el.querySelector(".wb-blk-tk-actions .wb-blk-note") !== note;
// the same for the refusal under Reopen
const card = createDecidedCard({ onBack: () => {}, onClose: () => {}, onReopen: () => {}, agentHref: (a) => `#/p/northwind-site/agent/${a}` });
const decided = { kind: "question", asker: "Bruno", askerState: "waiting for you", project: "Northwind site", age: "2 h", title: "Which plan is the default?",
  outcome: "answered", agent: "Ada", agentState: "working", delegation: "pricing-reviews" };
card.set({ card: decided, reopen: "refused", refusal: "Task 31 is running." });
const reopenNote = card.el.querySelector(".wb-blk-note");
card.set({ card: decided, reopen: "refused", refusal: "Task 31 is running." });
out.reopenNote = [card.el.querySelector(".wb-blk-note") === reopenNote, reopenNote.dropped || 0];
// a day row is described by its tooltip only while its title is cut: its name already holds the whole title
const li = dayRow({ id: 51, kind: "review", title: "Review the pricing page copy", time: "11:40", task: "#12 · Build the pricing page" }, () => {});
const row = li.querySelector(".wb-blk-tk-row"), title = li.querySelector(".wb-blk-tk-row-title");
const fire = (type) => (row.listeners[type] || []).forEach((fn) => fn({}));
const described = [row.attrs["aria-describedby"] || null];
fire("focus"); described.push(row.attrs["aria-describedby"] || null);
title.scrollWidth = 420; title.clientWidth = 260;
fire("focus"); described.push(row.attrs["aria-describedby"] === li.querySelector(".wb-blk-tk-tip").attrs.id);
title.scrollWidth = 200;
fire("mouseenter"); described.push(row.attrs["aria-describedby"] || null);
out.described = described;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_findings_of_the_review_state_refusals_and_descriptions(tmp_path):
    o = run_node(tmp_path, REVIEW)
    assert o["untitled"] == ["Task t-0415", ["blocked", "held"]], "a task read without a title keeps its state line"
    assert o["failed"] == [] and o["alone"] == ["failed"]
    assert o["retryNote"] == [True, 0] and o["retryNew"] is True, "the same refusal is not inserted again"
    assert o["reopenNote"] == [True, 0]
    assert o["described"] == [None, None, True, None], "described by the tooltip only while the title is cut"


@needs_node
def test_a_request_with_no_step_says_so_instead_of_counting_zero(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import { progressLine } from "@JS@/blocks/task-detail-model.js";
console.log(JSON.stringify([progressLine({ done: 0, total: 0 }), progressLine({})]));
""")
    assert out == ["No steps yet", "No steps yet"]
