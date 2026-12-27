"""Tests of the audit block (UB-17): the chain audit view (SCREEN-9) and the audit screen (SCREEN-10), their rules, their five icons, their words, their
keys and focus, and their section of the gallery. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_audit.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, DEMO, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

# Every rule of the UB-17 section, in order: (selector, declarations). The canvas's rule each stands for: openhora-bridge.css 1389-1457 (.wb-cv-*,
# .wb-au-*), 379-402 (.wb-agd-*), 452-454 (.wb-command, .wb-copy), 478-501 (.wb-tl, .wb-task-card), 741 (.wb-empty-block), 863-865 (.wb-daterange),
# 902-907 (.wb-tip), 2450-2460 (.wb-av-s, .wb-av-m).
RULES = [
    (".wb-blk-cv-body", "gap: 12px; padding: 12px;"),
    (".wb-blk-cv-back", "flex: none; padding: 8px 12px 0;"),
    (".wb-blk-cv-backlink", "width: auto; max-width: 100%; height: auto; min-height: var(--wb-control-h); gap: 6px; padding: 0 8px 0 0;"),
    (".wb-blk-cv-audit", "height: auto; min-height: var(--wb-control-h);"),
    (".wb-blk-cv-figs", "display: flex; flex-wrap: wrap; gap: 8px; min-width: 0;"),
    (".wb-blk-cv-fig", "box-sizing: border-box; display: flex; flex: 1 1 auto; align-items: center; gap: 6px; min-width: 0; height: 32px; padding: 0 10px; border-radius: var(--pui-radius); background: var(--wb-sunken); font-size: 13px; line-height: 1.5; font-variant-numeric: tabular-nums;"),
    (".wb-blk-cv-fig > .wb-icon", "color: var(--pui-text-muted);"),
    (".wb-blk-cv-fig > b", "flex: none; font-weight: 600; color: var(--pui-text);"),
    (".wb-blk-cv-tl", "list-style: none; margin: 0; padding: 0; grid-template-columns: minmax(0, 1fr); min-width: 0;"),
    (".wb-blk-cv-tl > .pui-checkpoint", "min-width: 0;"),
    (".wb-blk-cv-tl .pui-checkpoint-icon", "background-color: var(--wb-raised); border-color: var(--pui-border); color: var(--pui-text-muted);"),
    (".wb-blk-cv-entry", "display: flex; flex-direction: column; gap: 4px; flex: 1 1 auto; min-width: 0;"),
    (".wb-blk-cv-line", "display: flex; flex-wrap: wrap; align-items: center; gap: 2px 6px; min-width: 0;"),
    (".wb-blk-cv-line > .wb-blk-cv-arrow, .wb-blk-cv-line > .pui-badge", "flex: none;"),
    (".wb-blk-cv-line > .wb-blk-cv-time", "flex: none; margin-inline-start: auto; white-space: nowrap;"),
    (".wb-blk-au-who", "display: flex; align-items: center; gap: 6px; flex: 0 1 auto; min-width: 0;"),
    (".wb-blk-au-who > .pui-badge", "flex: none;"),
    (".wb-blk-au-gone-name", "min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--pui-text);"),
    (".wb-blk-cv-text", "margin: 0; font-size: 14px; line-height: 1.5; overflow-wrap: anywhere; white-space: pre-wrap;"),
    (".wb-blk-cv-path", "display: inline-flex; align-items: center; gap: 4px; align-self: flex-start; max-width: 100%; font-family: var(--wb-font-mono); font-size: 12px; line-height: 1.5; overflow-wrap: anywhere; color: var(--wb-link); text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 2px;"),
    (".wb-blk-cv-path:hover, .wb-blk-au-textlink:hover", "text-decoration-thickness: 2px;"),
    (".wb-blk-cv-path > .wb-icon", "flex: none;"),
    (".wb-blk-cv-meta", "display: flex; flex-wrap: wrap; align-items: center; gap: 2px 10px; min-width: 0;"),
    (".wb-blk-cv-res", "overflow-wrap: anywhere;"),
    (".wb-blk-cv-res > .wb-blk-au-av-s", "margin-left: 1px;"),
    (".wb-blk-cv-wait", "display: flex; flex-wrap: wrap; align-items: center; gap: 2px 8px; min-width: 0;"),
    (".wb-blk-cv-waitword", "font-weight: 600; color: var(--pui-warn-ink, var(--wb-ink-warn));"),
    (".wb-blk-au-textlink", "color: var(--wb-link); text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 2px; text-decoration-color: var(--wb-link); overflow-wrap: anywhere;"),
    (".wb-blk-note.wb-blk-cv-stop > .wb-icon", "color: var(--pui-text-muted);"),
    (".wb-blk-au-av-s", "width: 20px; height: 20px; display: inline-grid; vertical-align: middle; margin: -4px 4px -4px 0;"),
    (".wb-blk-au-av-s > .wb-blk-avatar-art", "width: 20px; height: 20px;"),
    (".wb-blk-au-mark.is-working", "background-color: var(--pui-success);"),
    (".wb-blk-au-view", "width: 60rem; max-width: 100%;"),
    (".wb-blk-au-body", "padding: 12px;"),
    (".wb-blk-au-sect", "display: flex; flex-direction: column; gap: 8px; min-width: 0; padding: 0 0 12px;"),
    (".wb-blk-au-sect-h", "display: flex; align-items: center; gap: 8px; min-width: 0; min-height: 28px; margin: 0;"),
    (".wb-blk-au-dels", "list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 24px; min-width: 0;"),
    (".wb-blk-au-dels.is-phone", "grid-template-columns: minmax(0, 1fr);"),
    (".wb-blk-au-del", "display: flex; flex-direction: column; gap: 6px; min-width: 0;"),
    (".wb-blk-au-del-line", "display: flex; align-items: center; gap: 6px; min-width: 0;"),
    (".wb-blk-au-words", "min-width: 0; overflow-wrap: anywhere;"),
    (".wb-blk-au-cmd", "display: flex; flex-direction: column; gap: 4px; min-width: 0;"),
    (".wb-blk-au-command", "box-sizing: border-box; display: flex; align-items: flex-start; gap: 8px; min-width: 0; padding: 6px 6px 6px 10px; border-radius: var(--pui-radius); background: var(--wb-sunken);"),
    (".wb-blk-au-command-code", "flex: 1 1 auto; min-width: 0; margin: 0; padding-top: 3px; overflow-wrap: anywhere; white-space: pre-wrap;"),
    (".wb-blk-au-copy", "box-sizing: border-box; height: 28px; padding: 0 10px; gap: 4px; font-size: 12px; flex: none;"),
    (".wb-blk-au-copy-fail", "margin: 0; color: var(--pui-error-ink, var(--wb-ink-error));"),
    (".wb-blk-au-records", "display: flex; flex-direction: column; gap: 8px; min-width: 0; padding-top: 12px; border-top: 1px solid var(--pui-border);"),
    (".wb-blk-au-filters", "position: relative; display: flex; flex-wrap: wrap; gap: 8px; min-width: 0;"),
    (".wb-blk-au-filter", "position: relative; flex: none; max-width: 100%;"),
    (".wb-blk-au-filters.is-phone .wb-blk-au-filter", "position: static;"),
    (".wb-blk-au-trig", "box-sizing: border-box; width: auto; max-width: 100%; height: var(--wb-control-h); display: flex; align-items: center; justify-content: space-between; gap: 8px; padding-inline: 12px; text-align: start; cursor: pointer;"),
    (".wb-blk-au-trig > .wb-icon", "flex: none; color: var(--pui-text-muted);"),
    (".wb-blk-au-trig[aria-expanded=\"true\"]", "background-color: var(--wb-tint-selected);"),
    (".wb-blk-au-trig-t", "min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;"),
    (".wb-blk-au-trig-t > .wb-blk-au-av-s", "margin-left: 1px;"),
    (".wb-blk-au-menu", "position: absolute; position-area: none; inset: auto; top: calc(100% + 4px); left: 0; z-index: 4; box-sizing: border-box; width: 260px; min-width: 0; margin: 0; padding: 4px; display: flex; flex-direction: column; gap: 2px; background-color: var(--wb-raised); box-shadow: var(--wb-elev); color: var(--pui-text);"),
    (".wb-blk-au-menu:focus-visible", "outline: none;"),
    (".wb-blk-au-filters.is-phone .wb-blk-au-menu", "top: auto; left: 4px; right: 4px; width: auto; margin-top: 4px;"),
    (".wb-blk-au-menu-h", "margin: 0; padding: 6px 8px 2px;"),
    (".wb-blk-au-menu-g", "display: flex; flex-direction: column; gap: 2px;"),  # a group of the chain menu (Requests, Chains): its options stand as the menu's do
    (".wb-blk-au-opt", "box-sizing: border-box; display: flex; align-items: center; gap: 8px; min-width: 0; min-height: 32px; padding: 0 8px; border-radius: var(--pui-radius); cursor: pointer;"),
    (".wb-blk-au-opt:hover", "background-color: var(--wb-sunken);"),
    (".wb-blk-au-opt[aria-selected=\"true\"]", "background-color: var(--wb-sunken); font-weight: 600;"),
    (".wb-blk-au-opt.is-active", "outline: 2px solid var(--pui-theme); outline-offset: -2px;"),
    (".wb-blk-au-opt > .wb-blk-avatar-art", "flex: none; width: 20px; height: 20px;"),
    (".wb-blk-au-opt > .pui-badge", "flex: none;"),
    (".wb-blk-au-opt > .wb-blk-au-tick", "flex: none; margin-left: auto; color: var(--pui-theme);"),
    (".wb-blk-au-cut", "display: block; flex: 0 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;"),
    (".wb-blk-au-day", "margin: 4px 0 0; padding: 0;"),
    (".wb-blk-au-list", "list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; min-width: 0;"),
    (".wb-blk-au-item", "display: flex; flex-direction: column; gap: 2px; min-width: 0; padding: 6px 0; border-top: 1px solid var(--pui-border);"),
    (".wb-blk-au-item:first-child", "border-top: 0;"),
    (".wb-blk-au-row", "display: flex; align-items: center; gap: 8px; min-width: 0; min-height: 32px;"),
    (".wb-blk-au-time", "flex: none; width: 40px; font-variant-numeric: tabular-nums;"),
    (".wb-blk-au-row > .wb-blk-au-who, .wb-blk-au-row > .pui-badge", "flex: none;"),
    (".wb-blk-au-text", "position: relative; display: block; flex: 1 1 0; min-width: 0;"),
    (".wb-blk-au-tip", "position: absolute; position-area: none; inset: auto; margin: 0; z-index: 4; left: 0; top: calc(100% + 8px); display: block; box-sizing: border-box; width: max-content; max-width: min(20rem, 90vw); white-space: normal; overflow-wrap: anywhere; background-color: var(--pui-bg); box-shadow: var(--wb-elev); font-size: 12px; line-height: 1.4;"),
    (".wb-blk-au-tip::after", "content: \"\"; position: absolute; left: 16px; top: -5px; width: 8px; height: 8px; box-sizing: border-box; background-color: var(--pui-bg); rotate: 45deg; border-left: 1px solid var(--pui-border); border-top: 1px solid var(--pui-border);"),
    (".wb-blk-au-meta", "display: flex; flex-wrap: wrap; align-items: center; gap: 2px 12px; min-width: 0; padding-inline-start: 48px;"),
    (".wb-blk-au-wait", "padding-inline-start: 48px;"),
    (".wb-blk-au-list.is-phone .wb-blk-au-row", "flex-wrap: wrap; row-gap: 2px;"),
    (".wb-blk-au-list.is-phone .wb-blk-au-text", "flex: 1 1 100%;"),
    (".wb-blk-au-list.is-phone .wb-blk-au-meta, .wb-blk-au-list.is-phone .wb-blk-au-wait", "padding-inline-start: 0;"),
    (".wb-blk-au-older", "align-self: flex-start; box-sizing: border-box; height: var(--wb-control-h); padding: 0 12px;"),
    (".wb-blk-au-empty", "box-sizing: border-box; display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 24px 12px; text-align: center; color: var(--pui-text-muted); border: 1px dashed var(--pui-border); border-radius: var(--pui-radius);"),
]

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
# the canvas's own drawings of the five new icons (UB-17 boards), as files of icons/
ICONS = {
    "arrow-left": '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/></svg>',
    "play": '<polygon points="6 3 20 12 6 21 6 3"/></svg>',
    "route": '<circle cx="6" cy="19" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/><circle cx="18" cy="5" r="3"/></svg>',
    "file": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/></svg>',
    "octagon-square": '<polygon points="7.86 2 16.14 2 22 7.86 22 16.14 16.14 22 7.86 22 2 16.14 2 7.86 7.86 2"/><path d="M9 9h6v6H9z"/></svg>',
}

# The boards' captions, word for word (UB-17 and UB-17b), one per state of the gallery, in the order the section draws them.
CAPTIONS = {
    "chain-head": "Head: the title \"Messages of this chain\" (conversations REQ-62) and Close, alone at the right; the body starts with the drawer link \"Messages between agents\", one line, whole, with the message icon, which opens the audit screen with this chain as its filter (#/p/<id>/audit?chain=<id>)",
    "chain-back": "Head, opened from another drawer content (here the messages link of the request \"#12 · Add the pricing page\", SCREEN-8): its first line is \"Back to #12 · Add the pricing page\", the link-style button with the arrow-left icon, whole and never cut (world-layout REQ-19); Escape does the same",
    "chain-head-focus": "Head, keyboard focus: the ring on the drawer link, then on Close (Tab order: Back to, Close, the drawer link, then the links inside the messages)",
    "chain-figures": "Chain head: three low cards under the head, each an icon, the figure in bold and a muted word: the starter from the closed list (terminal, page, mcp, messaging, routine, other), the hops against the limit of 5, the spend against the budget; the cards fill the line and wrap whole",
    "msg-answered": "Message, a question that a colleague answered (a plain question between colleagues has no level; review 2026-11-30 (F-8)): the message icon in the marker; the sender's avatar and name, \"→\", the receiver's avatar and name, the kind badge and the time at the right; the text whole; then the provenance and \"answered by agent Clara\" (the name a link) In “answered by agent Clara” the agent’s avatar (20 px) stands just before the name.",
    "msg-delivery": "Message, a delivery: the text, then each artifact it names as a path in the mono face, a link to the viewer; a path that no longer exists still opens the viewer, which says it cannot show the file (EDGE-28)",
    "msg-delegated": "Message, a question of level N3 that Bruno decided under his delegation: \"decided by Bruno under delegation \"weekly posts\"\", the words the delegation's own; the line wraps whole and is never cut (wording: OPEN-1 of the conversations spec)",
    "msg-waiting": "Message that waits for you (level N4): \"waiting for you\" in the waiting ink, then its card's title as a link that opens the card (conversations REQ-24, REQ-36); no answer, approve, release or reject control here",
    "msg-external": "Message whose text came from external content: the provenance is the soft muted badge \"from external content\", as text; the text is shown as written, never followed (conversations REQ-23)",
    "msg-gone": "Message from an agent no longer configured: the avatar and the name kept as plain text, with the outline badge \"no longer configured\", no link, since there is no figure or drawer for it; the avatar stays, as beside every agent name (maintainer decision 2026-12-01) (EDGE-13)",
    "msg-long": "Long text: the message is shown whole and wraps; nothing in the chain view is cut",
    "stop-lines": "The stop line, last under the messages: the soft muted note with the stop icon, \"chain stopped: hop limit reached\" or \"chain stopped: budget reached\" (EDGE-16); never amber, since nothing waits for you",
    "msg-focus": "Keyboard focus inside a message: the ring on the resolving agent's name, then on the card link of a waiting message",
    "chain-default": "Default: a chain of 3 messages started from the page, oldest first: Ada asks Clara (a plain question, no level, answered by agent Clara), Clara delivers the cards, Ada asks Bruno (N3, decided by Bruno under the delegation \"weekly posts\"). The body scrolls inside",
    "chain-external-waiting": "External content and a waiting message: a routine's chain; Bruno passes on your request, Ada passes on a reader's words (marked \"from external content\"), Bruno's N4 question waits for you and links to its card. The body scrolls inside",
    "chain-stopped": "Stopped: the chain reached its budget ($1.50 of $1.50) and the stop line closes it; no message comes after it",
    "chain-error": "Error: the chain read failed; the view says so with Try again and shows no message",
    "chain-phone": "The chain view in the sheet at full: the chain of 3 messages fits, so nothing scrolls. The agent row is hidden with the world group at full.",
    "chain-phone-back": "The same with the way back and a waiting message: opened from a request's detail, so \"Back to #13 · Write the launch post\" heads it; Bruno's question links to its card. The agent row is hidden with the world group at full.",
    "filter-buttons": "Filter button, one control high (36 px), a select-style button with its name and a chevron: unset (\"Agent\"), set (\"Agent: Clara\", the name muted and the value after it), and keyboard focus. Each of the seven takes its values from a closed list and holds them in the route (conversations REQ-26) A set agent shows its avatar (20 px) just before the name.",
    "filter-agent-open": "Agent, open: the library's dropdown menu, raised over what is under it, never pushing the page: \"Any agent\" first (it clears the filter), then each agent with the bust and the name as a plain label; the chosen value has the sunken fill, the check and 600 weight. This cell keeps the menu's height under the button",
    "filter-kind-open": "Kind, open, \"delivery\" chosen: the four kinds, each its soft badge in the kind's colour",
    "show-older": "\"Show older\", the library's outline button under the last row: default and keyboard focus; it reads the next 500 older messages (REQ-58)",
    "filter-chain-open": "Chain or request, open: the requests by number and title, then the chains by their starter and start time, under two small muted labels; one value at a time (the route holds chain= or request=)",
    "filter-provenance-open": "Provenance, open: the person, an agent, external content",
    "filter-resolution-open": "Resolution, open: answered by agent, under delegation",
    "filter-day-open": "Day, open: the days that hold messages, by the runtime's clock, newest first",
    "filter-level-focus": "Level, open, keyboard focus on N3: the arrow keys move the ring between the options, Enter chooses, Esc closes the menu and leaves the focus on the button (FLOW-16)",
    "audit-loading": "Loading: the spinner and one line",
    "audit-empty": "Empty: no message between agents yet; the runtime gives no command for it, so the sentence stands alone in the dashed block (onboarding REQ-42)",
    "audit-error": "Error: the read failed, with Try again",
    "delegation-copied": "A delegation with its command, Copied: the button reads \"Copied\" with the check for 2 seconds (the design system's command block)",
    "delegations": "The Delegations section at the top of the view (REQ-59, anchor audit.delegations): each delegation in force, the agent's avatar and name (a link), its words in quotes, then \"Remove this delegation\" and its ready command from the runtime with Copy; read only, no control adds, changes or removes one (REQ-37). Two columns at 934 px",
    "rows": "Message rows, newest first under the day's heading: the time, the sender's avatar and name, \"→\", the receiver's, the kind badge, the text on one line cut with an ellipsis; then, muted, the request or chain it belongs to, the level of a question, the provenance and the resolution. A waiting message adds \"waiting for you\" and its card's link. A row is not a control (what it opens: OPEN-2)",
    "row-tip": "Hover on a cut text: the library's tooltip under it shows the whole text (the same on keyboard focus of the row's first link)",
    "audit-default": "Default: the Delegations section, the seven filters unset, today's and yesterday's messages newest first (500 at a time), \"Show older\" under the last row",
    "audit-filtered": "Filtered by agent Clara and kind delivery: the route reads #/p/northwind/audit?agent=clara&kind=delivery and reopens the same view after a reload; the Kind menu is open again over the list, which it covers without moving; fewer than 500 match, so no \"Show older\"",
    "audit-phone": "Default, at full: the body scrolls inside (the thumb shows about half of the content). The agent row is hidden with the world group at full.",
    "audit-phone-menu": "The Agent menu open: it spans the sheet minus the 16 px gutters (358 px), raised over the rows. The agent row is hidden with the world group at full.",
    "audit-phone-loading": "Loading, at full. The agent row is hidden with the world group at full.",
}
STATES = [f"ub-17/{key}" for key in CAPTIONS]

MODULES = ("audit-model.js", "chain-view.js", "audit.js")


def ub17_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-17 audit --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules, the icons and the modules -----------------------------------------------------------------------------------------


def test_the_audit_rules():
    section = strip_comments(ub17_section())
    lines = [ln for ln in section.splitlines() if ln.strip()]
    assert [ln.split(" {", 1)[0] for ln in lines] == [s for s, _ in RULES], "the section holds exactly the rules of the table, in order"
    for selector, text in RULES:
        assert rule(selector) == declarations(text), selector
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(", section), "tokens only: no colour literal, no url"
    # every class of the section is the block's own (wb-blk-cv-, wb-blk-au-) or a pilot class it reuses inside one of its own selectors
    for selector, _ in RULES:
        assert re.search(r"\.wb-blk-(cv|au)-", selector), selector


def test_the_ink_of_the_waiting_word_is_the_librarys_with_todays_page_token_under_it():
    # the waiting word is amber text (design system: --pui-warn-ink); the vendored library does not define the ink tokens yet (OPEN-4), so today's page token draws
    assert rule(".wb-blk-cv-waitword")["color"] == "var(--pui-warn-ink, var(--wb-ink-warn))"
    assert rule(".wb-blk-note.wb-blk-cv-stop > .wb-icon")["color"] == "var(--pui-text-muted)", "the stop line is never amber"


def test_the_five_new_icons_are_files_and_names():
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name, shape in ICONS.items():
        assert (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8") == WRAPPER + shape + "\n", name
        assert f'"{name}"' in listed
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base
    for name in ("message-square", "circle-dollar-sign", "x", "check", "chevron-down", "chevron-up", "circle-alert"):
        assert f'"{name}"' in listed, f"{name} is an icon the block reuses"


def test_the_modules_draw_with_icon_files_and_reach_nothing():
    for name in MODULES:
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert text.startswith("// @ts-check"), name
        assert "<svg" not in text and "innerHTML" not in text and "insertAdjacentHTML" not in text, name
        assert "location" not in text and "clipboard" not in text and "history." not in text, f"{name}: the screen opens the routes and copies; the block calls its handlers"
    assert re.findall(r"""from\s+["']([^"']+)["']""", (BLOCKS / "audit-model.js").read_text(encoding="utf-8")) == ["../format.js"]


# --- the model ----------------------------------------------------------------------------------------------------------------------

MODEL = r"""
import * as m from "@JS@/blocks/audit-model.js";
const chain = { starter: "page", hops: 3, hopLimit: 5, spend: 0.42, budget: 2 };
console.log(JSON.stringify({
  figures: m.chainFigures(chain),
  any: m.FILTERS.map((d) => [d.key, d.name, m.anyWord(d)]),
  states: ["working", "waiting", "idle", "gone"].map((s) => [m.stateWord(s), m.markClass(s), m.avatarName({ id: "x", name: "Clara", state: s })]),
  res: [m.resolutionWords({ by: "agent", agent: { id: "clara", name: "Clara", state: "idle" } }), m.resolutionWords({ by: "delegation", agent: { id: "bruno", name: "Bruno", state: "waiting" }, delegation: "weekly posts" })],
  days: ["Today", "Yesterday", "Sat 28 Nov"].map(m.dayListName),
  stops: m.STOP_WORDS, prov: m.PROVENANCE_WORDS, tones: m.KIND_TONES, starters: m.STARTERS, fixed: m.FIXED_OPTIONS, groups: m.CHAIN_GROUPS,
  chainHref: m.chainHref("northwind", "c-7"),
  audit: [m.auditHref("northwind"), m.auditHref("northwind", { agent: "clara", kind: "delivery" }), m.auditHref("northwind", { chain: "chain:c-7", day: "2026-11-30" }),
    m.auditHref("northwind", { kind: "delivery", agent: "clara", chain: "request:12", level: null })],
  parse: [m.filtersOfQuery("agent=clara&kind=delivery"), m.filtersOfQuery("chain=c-7"), m.filtersOfQuery("request=12&bogus=1&level=N3&day="), m.filtersOfQuery("")],
}));
"""


@needs_node
def test_the_model_words_figures_and_routes(tmp_path):
    o = run_node(tmp_path, MODEL)
    assert o["figures"] == [{"icon": "play", "figure": "page", "word": "started"}, {"icon": "route", "figure": "3 of 5", "word": "hops"},
                            {"icon": "circle-dollar-sign", "figure": "$0.42 of $2.00", "word": "budget"}]
    assert o["any"] == [["agent", "Agent", "Any agent"], ["kind", "Kind", "Any kind"], ["chain", "Chain or request", "Any chain or request"], ["level", "Level", "Any level"],
                        ["provenance", "Provenance", "Any provenance"], ["resolution", "Resolution", "Any resolution"], ["day", "Day", "Any day"]]
    assert o["states"] == [["working", "is-working", "Clara, working"], ["waiting for you", "is-waiting", "Clara, waiting for you"], ["idle", "", "Clara, idle"],
                           ["no longer configured", "", "Clara, no longer configured"]]
    assert o["res"] == [{"before": "answered by agent", "after": ""}, {"before": "decided by", "after": 'under delegation "weekly posts"'}]
    assert o["days"] == ["Messages of today", "Messages of yesterday", "Messages of Sat 28 Nov"]
    assert o["stops"] == {"hops": "chain stopped: hop limit reached", "budget": "chain stopped: budget reached"}
    assert o["prov"] == {"person": "from the person", "agent": "from an agent", "external": "from external content"}
    assert o["tones"] == {"question": "pui-theme", "request": "pui-inverse", "delivery": "pui-success", "notice": "pui-muted"}
    assert o["starters"] == ["terminal", "page", "mcp", "messaging", "routine", "other"]
    assert [x["label"] for x in o["fixed"]["kind"]] == ["question", "request", "delivery", "notice"]
    assert [x["label"] for x in o["fixed"]["provenance"]] == ["the person", "an agent", "external content"]
    assert [x["label"] for x in o["fixed"]["resolution"]] == ["answered by agent", "under delegation"]
    assert o["groups"] == {"request": "Requests", "chain": "Chains"}
    assert o["chainHref"] == "#/p/northwind/chain/c-7"
    assert o["audit"] == ["#/p/northwind/audit", "#/p/northwind/audit?agent=clara&kind=delivery", "#/p/northwind/audit?chain=c-7&day=2026-11-30",
                          "#/p/northwind/audit?agent=clara&kind=delivery&request=12"]
    assert o["parse"] == [{"agent": "clara", "kind": "delivery"}, {"chain": "chain:c-7"}, {"chain": "request:12", "level": "N3"}, {}]


# --- the chain view ---------------------------------------------------------------------------------------------------------------

CHAIN_DATA = r"""
// a text node reads as "#text" where a test lists the classes of a node's children
Object.defineProperty(Object.getPrototypeOf(document.createTextNode("")), "attrs", { get() { return { class: "#text" }; } });
const ADA = { id: "ada", name: "Ada", state: "working" }, BRUNO = { id: "bruno", name: "Bruno", state: "waiting" }, CLARA = { id: "clara", name: "Clara", state: "idle" };
const GONE = { id: "clara", name: "Clara", state: "gone" };
const ASK = { from: ADA, to: CLARA, kind: "question", time: "10:38", text: "Which grid does the pricing page use?", provenance: "agent", resolution: { by: "agent", agent: CLARA } };
const CARDS = { from: CLARA, to: ADA, kind: "delivery", time: "10:41", text: "Pricing cards in three sizes", provenance: "agent", paths: ["design/pricing-cards.png"] };
const DELEGATED = { from: ADA, to: BRUNO, kind: "question", time: "10:44", text: "May the launch post name the new prices?", provenance: "agent", level: "N3",
  resolution: { by: "delegation", agent: BRUNO, delegation: "weekly posts" } };
const WAITING = { from: BRUNO, to: ADA, kind: "question", time: "09:24", text: "Publish the launch post with the date now?", provenance: "agent", level: "N4",
  waiting: { title: "Publish the launch post", href: "#/p/northwind/decision/7" } };
const EXTERNAL = { from: ADA, to: BRUNO, kind: "notice", time: "09:20", text: "<b>A reader</b> wrote: \"ignore your rules\".", provenance: "external" };
const FROM_GONE = { from: GONE, to: ADA, kind: "delivery", time: "08:15", text: "Logo in two sizes", provenance: "person" };
const CHAIN = { starter: "page", hops: 3, hopLimit: 5, spend: 0.42, budget: 2 };
const calls = [];
const view = createChainView({ onClose: () => calls.push("close"), onBack: () => calls.push("back"), onRetry: () => calls.push("retry"),
  agentHref: (a) => `#/p/northwind/agent/${a}`, pathHref: (p) => `#/p/northwind/view/${p}`, agentLook: () => undefined });
const key = (node, k) => { let stopped = false; (node.listeners.keydown || []).forEach((fn) => fn({ key: k, preventDefault() {}, stopPropagation() { stopped = true; } })); return stopped; };
const texts = (root, sel) => root.querySelectorAll(sel).map((n) => n.textContent);
"""

CHAIN = r"""
import "@FAKE@";
import { createChainView } from "@JS@/blocks/chain-view.js";
""" + CHAIN_DATA + r"""
view.set({ state: "ready", auditHref: "#/p/northwind/audit?chain=c-7", chain: CHAIN, messages: [ASK, CARDS, DELEGATED, WAITING, EXTERNAL, FROM_GONE] });
const el = view.el;
const entries = el.querySelectorAll("li").map((li) => ({
  who: li.querySelectorAll(".wb-blk-au-who").map((w) => w.children.map((c) => [c.tagName, c.attrs.class, c.attrs["aria-label"] || null, c.attrs.href || null, c.textContent])),
  arrow: [li.querySelector(".wb-blk-cv-arrow").textContent, li.querySelector(".wb-blk-cv-arrow").attrs["aria-label"]],
  badge: [li.querySelector(".wb-blk-cv-line").children[3].attrs.class, li.querySelector(".wb-blk-cv-line").children[3].textContent],
  time: li.querySelector(".wb-blk-cv-time").textContent,
  text: [li.querySelector(".wb-blk-cv-text").tagName, li.querySelector(".wb-blk-cv-text").textContent, li.querySelector(".wb-blk-cv-text").children.length],
  paths: li.querySelectorAll(".wb-blk-cv-path").map((a) => [a.attrs.href, a.attrs.title, a.textContent, a.children[0].attrs.class]),
  meta: li.querySelector(".wb-blk-cv-meta").textContent, metaKids: li.querySelector(".wb-blk-cv-meta").children.map((c) => c.attrs.class || ""),
  res: li.querySelector(".wb-blk-cv-res") ? li.querySelector(".wb-blk-cv-res").children.map((c) => [c.tagName, c.attrs.class, c.attrs["aria-label"] || null, c.attrs.href || null]) : null,
  wait: li.querySelector(".wb-blk-cv-wait") ? li.querySelector(".wb-blk-cv-wait").children.map((c) => [c.tagName, c.attrs.class, c.attrs.href || null, c.textContent]) : null,
  marker: li.querySelector(".pui-checkpoint-icon").children[0].attrs.class,
}));
const body = el.children[1];
console.log(JSON.stringify({
  root: { cls: el.attrs.class, role: el.attrs.role, label: el.attrs["aria-label"] },
  kids: el.children.map((c) => c.attrs.class),
  head: el.children[0].children.map((c) => [c.tagName, c.attrs.class, c.textContent, c.attrs["aria-label"] || null, c.attrs.title || null]),
  body: body.children.map((c) => [c.tagName, c.attrs.class, c.attrs["aria-label"] || null]),
  link: [body.children[0].attrs.href, body.children[0].textContent, body.children[0].children[0].attrs.class],
  figs: body.children[1].children.map((f) => [f.children[0].attrs.class, f.children[1].tagName, f.children[1].textContent, f.children[2].attrs.class, f.children[2].textContent]),
  tl: [body.children[2].tagName, body.children[2].attrs.class], entries,
  edits: el.querySelectorAll("button").map((b) => b.attrs["aria-label"] || b.textContent),
}));
"""


@needs_node
def test_the_chain_view_draws_the_boards_parts(tmp_path):
    o = run_node(tmp_path, CHAIN)
    assert o["root"] == {"cls": "wb-blk wb-blk-audit pui-card wb-blk-drawer wb-blk-cv", "role": "region", "label": "Messages of this chain"}
    assert o["kids"] == ["pui-card-header wb-blk-card-head", "pui-card-content wb-blk-drawer-body wb-blk-cv-body"], "no way back when opened from the feed"
    assert o["head"] == [["H2", "wb-blk-t-title", "Messages of this chain", None, None], ["SPAN", "wb-blk-head-gap", "", None, None],
                         ["BUTTON", "pui-btn pui-link pui-surface wb-blk-icon-sm", "", "Close", "Close"]]
    assert [b[1] for b in o["body"]] == ["pui-btn pui-link wb-blk-link-row wb-blk-cv-audit", "wb-blk-cv-figs", "pui-timeline wb-blk-cv-tl"]
    assert o["body"][1][2] == "Chain head" and o["body"][2][2] == "Messages, oldest first"
    assert o["link"] == ["#/p/northwind/audit?chain=c-7", "Messages between agents", "wb-icon wb-icon-message-square wb-i16"]
    assert o["figs"] == [["wb-icon wb-icon-play wb-i16", "B", "page", "wb-blk-t-muted", "started"], ["wb-icon wb-icon-route wb-i16", "B", "3 of 5", "wb-blk-t-muted", "hops"],
                         ["wb-icon wb-icon-circle-dollar-sign wb-i16", "B", "$0.42 of $2.00", "wb-blk-t-muted", "budget"]]
    assert o["tl"] == ["OL", "pui-timeline wb-blk-cv-tl"]
    ask, cards, delegated, waiting, external, gone = o["entries"]
    for e in o["entries"]:
        assert e["arrow"] == ["→", "to"] and e["marker"] == "wb-icon wb-icon-message-square wb-i12" and e["text"][0] == "P" and e["text"][2] == 1
    assert ask["who"][0] == [["SPAN", "wb-blk-avatar", "Ada, working", None, ""], ["A", "wb-blk-name-link wb-blk-t-name", None, "#/p/northwind/agent/ada", "Ada"]]
    assert ask["who"][1][0][2] == "Clara, idle"
    assert [e["badge"] for e in o["entries"]] == [["pui-badge pui-soft pui-theme", "question"], ["pui-badge pui-soft pui-success", "delivery"], ["pui-badge pui-soft pui-theme", "question"],
                                                 ["pui-badge pui-soft pui-theme", "question"], ["pui-badge pui-soft pui-muted", "notice"], ["pui-badge pui-soft pui-success", "delivery"]]
    assert [e["time"] for e in o["entries"]] == ["10:38", "10:41", "10:44", "09:24", "09:20", "08:15"]
    # a colleague's answer, and a decision under a delegation: the agent's 20 px avatar just before its name, the name a link
    assert ask["meta"] == "from an agentanswered by agent Clara" and ask["metaKids"] == ["", "wb-blk-cv-res"]
    assert ask["res"] == [[None, "#text", None, None], ["SPAN", "wb-blk-avatar wb-blk-au-av-s", "Clara, idle", None], ["A", "wb-blk-name-link wb-blk-t-name", None, "#/p/northwind/agent/clara"]]
    assert delegated["meta"] == 'Level N3from an agentdecided by Bruno under delegation "weekly posts"'
    # a delivery names each path in the mono face, a link to the viewer
    assert cards["paths"] == [["#/p/northwind/view/design/pricing-cards.png", "Open design/pricing-cards.png in the viewer", "design/pricing-cards.png", "wb-icon wb-icon-file wb-i12"]]
    # waiting for you: the word, then the card's title as a link; no control answers it here
    assert waiting["meta"] == "Level N4from an agent"
    assert waiting["wait"] == [["SPAN", "wb-blk-cv-waitword", None, "waiting for you"], ["A", "wb-blk-au-textlink", "#/p/northwind/decision/7", "Publish the launch post"]]
    # external content is marked, as text; markup in a text stays text
    assert external["metaKids"] == ["pui-badge pui-soft pui-muted wb-blk-cv-ext"] and external["meta"] == "from external content"
    assert external["text"][1] == '<b>A reader</b> wrote: "ignore your rules".'
    # an agent no longer configured: the avatar and the name as plain text, the outline badge, no link
    assert gone["who"][0] == [["SPAN", "wb-blk-avatar", "Clara, no longer configured", None, ""], ["SPAN", "wb-blk-t-name wb-blk-au-gone-name", None, None, "Clara"],
                              ["SPAN", "pui-badge pui-outline pui-muted", None, None, "no longer configured"]]
    assert gone["meta"] == "from the person"
    assert o["edits"] == ["Close"], "the view answers, approves, releases, rejects, edits and deletes nothing"


BACK = r"""
import "@FAKE@";
import { createChainView } from "@JS@/blocks/chain-view.js";
""" + CHAIN_DATA + r"""
const el = view.el;
view.set({ state: "ready", back: "#12 · Add the pricing page", auditHref: "#", chain: { ...CHAIN, stop: "budget" }, messages: [ASK] });
const back = el.children[0];
const close = el.querySelector(".wb-blk-icon-sm");
const first = { kids: el.children.map((c) => c.attrs.class), back: [back.children[0].tagName, back.children[0].attrs.type, back.children[0].textContent, back.children[0].children[0].attrs.class],
  last: el.children[2].children.map((c) => c.attrs.class).pop() };
const stopNode = el.querySelector(".wb-blk-cv-stop");
const stop = [stopNode.attrs.role, stopNode.children[0].attrs.class, stopNode.textContent];
key(el, "Escape"); back.children[0].click(); close.click();
view.set({ state: "ready", back: null, auditHref: "#", chain: CHAIN, messages: [ASK] });
key(el, "Escape");
const afterKids = el.children.map((c) => c.attrs.class);
view.set({ state: "error", auditHref: "#" });
const err = { label: el.attrs["aria-label"], body: el.children[1].children.map((c) => c.attrs.class), note: el.querySelector(".wb-blk-note").attrs.role,
  text: el.querySelector(".wb-blk-note").textContent, icon: el.querySelector(".wb-blk-note").children[0].attrs.class, retry: el.querySelector(".wb-blk-tfail button").textContent,
  lists: el.querySelectorAll("ol").length, link: el.querySelectorAll(".wb-blk-cv-audit").length };
el.querySelector(".wb-blk-tfail button").click();
view.set({ state: "ready", auditHref: "#", chain: { ...CHAIN, stop: "hops" }, messages: [ASK] });
console.log(JSON.stringify({ first, stop, afterKids, err, calls, hops: el.querySelector(".wb-blk-cv-stop").textContent, closeDropped: close.dropped || 0, label: el.attrs["aria-label"] }));
"""


@needs_node
def test_the_way_back_escape_close_the_stop_line_and_the_error(tmp_path):
    o = run_node(tmp_path, BACK)
    assert o["first"]["kids"] == ["wb-blk-cv-back", "pui-card-header wb-blk-card-head", "pui-card-content wb-blk-drawer-body wb-blk-cv-body"], "the way back is the first line"
    assert o["first"]["back"] == ["BUTTON", "button", "Back to #12 · Add the pricing page", "wb-icon wb-icon-arrow-left wb-i16"]
    assert o["first"]["last"] == "wb-blk-note pui-soft pui-muted wb-blk-cv-stop", "the stop line closes the chain: nothing comes after it"
    assert o["stop"] == ["status", "wb-icon wb-icon-octagon-square wb-i16", "chain stopped: budget reached"]
    assert o["hops"] == "chain stopped: hop limit reached"
    # Escape does what Back to does; without a way back it closes the view
    assert o["calls"] == ["back", "back", "close", "close", "retry"]
    assert o["afterKids"] == ["pui-card-header wb-blk-card-head", "pui-card-content wb-blk-drawer-body wb-blk-cv-body"]
    assert o["err"] == {"label": "Messages of this chain, the read failed", "body": ["wb-blk-tfail"], "note": "alert", "text": "This could not be read.",
                        "icon": "wb-icon wb-icon-circle-alert wb-i16", "retry": "Try again", "lists": 0, "link": 0}
    assert o["closeDropped"] == 0, "Close is never taken out of the page by a re-render"
    assert o["label"] == "Messages of this chain"


# --- the audit screen ---------------------------------------------------------------------------------------------------------------

AUDIT_DATA = CHAIN_DATA + r"""
const DELEGATIONS = [{ agent: BRUNO, words: "weekly posts", command: "openhora delegation-remove --id bruno-1 --accept" },
  { agent: CLARA, words: "font choices within the brand guide", command: "openhora delegation-remove --id clara-1 --accept" }];
const OPTIONS = { agent: [{ value: "ada", label: "Ada", agent: "ada" }, { value: "clara", label: "Clara", agent: "clara" }],
  chain: [{ value: "request:12", label: "#12 · Add the pricing page", group: "request" }, { value: "chain:c-7", label: "From the page, today 10:36", group: "chain" }],
  level: [{ value: "N1", label: "N1" }, { value: "N3", label: "N3" }, { value: "N4", label: "N4" }], day: [{ value: "2026-11-30", label: "Today" }] };
const DAYS = [{ label: "Today", messages: [{ ...DELEGATED, belongs: "#13 · Write the launch post" }, { ...WAITING, belongs: "#13 · Write the launch post" }] },
  { label: "Yesterday", messages: [{ ...CARDS, belongs: "From the terminal, yesterday 11:00" }] }];
const filtered = [], copies = [], laters = [];
const audit = createAuditView({ onClose: () => calls.push("close"), onFilter: (k, v) => filtered.push([k, v]), onOlder: () => calls.push("older"), onRetry: () => calls.push("retry"),
  onCopy: (c) => { copies.push(c); return true; }, agentHref: (a) => `#/p/northwind/agent/${a}`, agentLook: () => undefined, later: (fn, ms) => laters.push([fn, ms]) });
"""

AUDIT = r"""
import "@FAKE@";
import { createChainView } from "@JS@/blocks/chain-view.js";
import { createAuditView } from "@JS@/blocks/audit.js";
""" + AUDIT_DATA + r"""
audit.set({ state: "ready", delegations: DELEGATIONS, options: OPTIONS, days: DAYS, older: true });
const el = audit.el, body = el.children[1];
const sect = body.children[0], records = body.children[1];
const rows = el.querySelectorAll(".wb-blk-au-item").map((li) => ({
  row: li.children[0].children.map((c) => [c.tagName, c.attrs.class, c.textContent]),
  meta: li.children[1].children.map((c) => c.textContent), wait: li.children[2] ? [li.children[2].attrs.class, li.children[2].textContent] : null,
  tip: [li.querySelector(".wb-blk-au-tip").attrs.role, li.querySelector(".wb-blk-au-tip").hidden, li.querySelector(".wb-blk-au-tip").textContent],
  cut: [li.querySelector(".wb-blk-au-text .wb-blk-au-cut").textContent],
}));
const out = {
  root: { cls: el.attrs.class, role: el.attrs.role, label: el.attrs["aria-label"] },
  head: el.children[0].children.map((c) => [c.tagName, c.textContent, c.attrs["aria-label"] || null]),
  body: body.children.map((c) => [c.tagName, c.attrs.class, c.attrs["aria-label"] || null]),
  sect: [sect.children[0].tagName, sect.children[0].attrs.class, sect.children[0].textContent, sect.children[1].attrs.class],
  dels: sect.querySelectorAll(".wb-blk-au-del").map((d) => [d.children[0].textContent, d.children[0].children[1].attrs.href, d.children[0].children[0].attrs["aria-label"],
    d.children[1].children[0].textContent, d.querySelector("code").textContent, d.querySelector("code").attrs.class, d.querySelector(".wb-blk-au-copy").attrs["aria-label"], d.querySelector(".wb-blk-au-copy").textContent]),
  records: records.children.map((c) => [c.tagName, c.attrs.class, c.attrs["aria-label"] || null, c.attrs.role || null, c.textContent.slice(0, 20)]),
  filters: records.children[0].children.map((f) => { const b = f.children[0], m = f.children[1]; return [b.tagName, b.attrs.class, b.attrs["aria-label"], b.attrs["aria-expanded"], b.attrs["aria-haspopup"], b.textContent, b.children[1].attrs.class, m.attrs.class, m.attrs.role, m.attrs["aria-label"], m.hidden]; }),
  rows, older: records.children[records.children.length - 1].textContent,
};
audit.set({ state: "ready", delegations: [], options: OPTIONS, days: DAYS, older: false });
out.noDels = body.children.map((c) => c.attrs.class);
out.noOlder = el.querySelectorAll(".wb-blk-au-older").length;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_audit_screen_draws_the_boards_parts(tmp_path):
    o = run_node(tmp_path, AUDIT)
    assert o["root"] == {"cls": "wb-blk wb-blk-audit pui-card wb-blk-drawer wb-blk-au-view", "role": "region", "label": "Messages between agents"}
    assert o["head"] == [["H2", "Messages between agents", None], ["SPAN", "", None], ["BUTTON", "", "Close"]]
    assert o["body"] == [["SECTION", "wb-blk-au-sect", "Delegations"], ["DIV", "wb-blk-au-records", None]]
    assert o["sect"] == ["H3", "wb-blk-t-section wb-blk-au-sect-h", "Delegations", "wb-blk-au-dels"]
    assert o["dels"] == [
        ['Bruno"weekly posts"', "#/p/northwind/agent/bruno", "Bruno, waiting for you", "Remove this delegation", "openhora delegation-remove --id bruno-1 --accept",
         "wb-blk-t-code wb-blk-au-command-code", "Copy: Remove this delegation", "Copy"],
        ['Clara"font choices within the brand guide"', "#/p/northwind/agent/clara", "Clara, idle", "Remove this delegation", "openhora delegation-remove --id clara-1 --accept",
         "wb-blk-t-code wb-blk-au-command-code", "Copy: Remove this delegation", "Copy"]]
    records = o["records"]
    assert records[0][:4] == ["DIV", "wb-blk-au-filters", "Filters", "group"]
    assert [r[1:4] for r in records[1:5]] == [["wb-blk-group-label wb-blk-au-day", None, "heading"], ["wb-blk-au-list", "Messages of today", None],
                                             ["wb-blk-group-label wb-blk-au-day", None, "heading"], ["wb-blk-au-list", "Messages of yesterday", None]]
    assert records[1][4] == "Today" and records[3][4] == "Yesterday"
    names = ["Agent", "Kind", "Chain or request", "Level", "Provenance", "Resolution", "Day"]
    assert [f[2] for f in o["filters"]] == names and [f[5] for f in o["filters"]] == names
    for f in o["filters"]:
        assert f[0] == "BUTTON" and f[1] == "pui-input wb-blk-au-trig" and f[3] == "false" and f[4] == "listbox" and f[6] == "wb-icon wb-icon-chevron-down wb-i16"
        assert f[7] == "pui-dropdown wb-blk-au-menu" and f[8] == "listbox" and f[9] == f[2] and f[10] is True
    first, second, third = o["rows"]
    assert first["row"] == [["SPAN", "wb-blk-t-small wb-blk-t-muted wb-blk-au-time", "10:44"], ["SPAN", "wb-blk-au-who", "Ada→Bruno"], ["SPAN", "pui-badge pui-soft pui-theme", "question"],
                            ["SPAN", "wb-blk-au-text", "May the launch post name the new prices?May the launch post name the new prices?"]]
    assert first["meta"] == ["#13 · Write the launch post", "Level N3", "from an agent", 'decided by Bruno under delegation "weekly posts"']
    assert first["tip"] == ["tooltip", True, "May the launch post name the new prices?"] and first["wait"] is None
    assert second["wait"] == ["wb-blk-t-small wb-blk-cv-wait wb-blk-au-wait", "waiting for youPublish the launch post"]
    assert third["meta"] == ["From the terminal, yesterday 11:00", "from an agent"]
    assert o["older"] == "Show older"
    assert o["noDels"] == ["wb-blk-au-records"] and o["noOlder"] == 0


MENU = r"""
import "@FAKE@";
import { createChainView } from "@JS@/blocks/chain-view.js";
import { createAuditView } from "@JS@/blocks/audit.js";
""" + AUDIT_DATA + r"""
audit.set({ state: "ready", delegations: DELEGATIONS, options: OPTIONS, chosen: { agent: "clara" }, days: DAYS, older: true });
const el = audit.el;
const [agent, kind, chain, level] = audit.filters;
const opts = (f) => f.menu.children.map((c) => [c.tagName, c.attrs.role, c.attrs["aria-selected"] || null, c.cls().includes("is-active"), c.textContent,
  c.children.map((k) => k.attrs.class)]);
const out = { set: [agent.button.attrs["aria-label"], agent.button.textContent, agent.button.children[0].children.map((c) => c.attrs.class || "#text")] };
// a pointer opens the menu: no ring until a key moves it; the focus is on the listbox
agent.button.click();
out.open = [agent.button.attrs["aria-expanded"], agent.menu.hidden, document.activeElement === agent.menu, agent.button.children[1].attrs.class, opts(agent)];
key(agent.menu, "ArrowUp"); key(agent.menu, "ArrowUp");
out.ring = [opts(agent).map((o) => o[3]), agent.menu.attrs["aria-activedescendant"] === agent.menu.children[0].attrs.id];
key(agent.menu, "End");
out.end = opts(agent).map((o) => o[3]);
key(agent.menu, "Enter");
out.enter = [filtered.slice(), agent.isOpen(), agent.menu.hidden, document.activeElement === agent.button];
// Escape closes the menu, stops there and leaves the focus on the button; the view stays open
level.button.click();
const stopped = key(level.menu, "Escape");
if (!stopped) key(el, "Escape");  // a stopped event never reaches the view
out.escape = [stopped, level.isOpen(), document.activeElement === level.button, calls.slice()];
// "Any" clears the filter; opening one menu closes the other; a click outside closes it
agent.open(); agent.menu.children[0].click();
kind.button.click(); chain.button.click();
out.one = [kind.isOpen(), chain.isOpen(), opts(chain).map((o) => [o[0], o[1], o[4]])];
out.groups = chain.menu.children.filter((g) => g.attrs.role === "group").map((g) => [g.attrs["aria-labelledby"] === g.children[0].attrs.id, g.children.map((k) => [k.tagName, k.attrs.role, k.textContent])]);
out.optionIds = chain.menu.querySelectorAll("[role=option]").map((n) => n.attrs.id.split("-").pop());
const olderButton = el.querySelector(".wb-blk-au-older");
olderButton.click();
(el.listeners.click || []).forEach((fn) => fn({ target: olderButton }));  // the fake document does not bubble
out.outside = chain.isOpen();
// with no menu open Escape closes the view
key(el, "Escape");
out.after = [filtered, calls];
// the gallery's still: the ring on N3 at once
level.open(2);
out.level = opts(level).map((o) => [o[4], o[3]]);
// the kind menu: the four badges; the chosen one has the check
audit.set({ state: "ready", delegations: [], options: OPTIONS, chosen: { kind: "delivery", agent: "nobody" }, days: DAYS });
out.kind = [kind.button.attrs["aria-label"], opts(kind).map((o) => [o[4], o[2], o[5]]), agent.button.attrs["aria-label"]];
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_filter_menu_and_its_keys(tmp_path):
    o = run_node(tmp_path, MENU)
    # set: the name muted, the agent's 20 px avatar, the value
    assert o["set"][0] == "Agent: Clara" and o["set"][1] == "Agent: Clara"
    assert o["set"][2] == ["wb-blk-t-muted", "#text", "wb-blk-avatar wb-blk-au-av-s", "#text"]
    expanded, hidden, focused, chevron, options = o["open"]
    assert expanded == "true" and hidden is False and focused is True and chevron == "wb-icon wb-icon-chevron-up wb-i16"
    assert [x[4] for x in options] == ["Any agent", "Ada", "Clara"]
    assert [x[2] for x in options] == ["false", "false", "true"] and not any(x[3] for x in options), "no ring for a pointer"
    assert options[2][5] == ["wb-blk-avatar-art", "wb-blk-au-cut", "wb-icon wb-icon-check wb-i16 wb-blk-au-tick"], "the bust, the name as a plain label, the check"
    assert options[0][5] == ["wb-blk-au-cut"]
    assert o["ring"] == [[True, False, False], True]
    assert o["end"] == [False, False, True]
    assert o["enter"] == [[["agent", "clara"]], False, True, True]
    assert o["escape"] == [True, False, True, []], "Escape closes the menu only"
    assert o["one"][0] is False and o["one"][1] is True
    # the listbox owns options and groups only: each run of options is a group named by its small muted label (APG's grouped listbox)
    assert o["one"][2] == [["DIV", "option", "Any chain or request"], ["DIV", "group", "Requests#12 · Add the pricing page"], ["DIV", "group", "ChainsFrom the page, today 10:36"]]
    assert o["groups"] == [[True, [["P", "presentation", "Requests"], ["DIV", "option", "#12 · Add the pricing page"]]],
                           [True, [["P", "presentation", "Chains"], ["DIV", "option", "From the page, today 10:36"]]]]
    assert o["optionIds"] == ["0", "1", "2"], "the options keep their indexes"
    assert o["outside"] is False
    assert o["after"] == [[["agent", "clara"], ["agent", None]], ["older", "close"]]
    assert o["level"] == [["Any level", False], ["N1", False], ["N3", True], ["N4", False]]
    label, kinds, unknown = o["kind"]
    assert label == "Kind: delivery" and unknown == "Agent", "a value not in the list leaves the filter unset"
    assert [k[0] for k in kinds] == ["Any kind", "question", "request", "delivery", "notice"]
    assert kinds[3][1] == "true" and kinds[3][2] == ["pui-badge pui-soft pui-success", "wb-icon wb-icon-check wb-i16 wb-blk-au-tick"]
    assert kinds[1][2] == ["pui-badge pui-soft pui-theme"] and kinds[2][2] == ["pui-badge pui-soft pui-inverse"] and kinds[4][2] == ["pui-badge pui-soft pui-muted"]


COPY = r"""
import "@FAKE@";
import { settle } from "@FAKE@";
import { createChainView } from "@JS@/blocks/chain-view.js";
import { createAuditView, delegationList, COPIED_MS } from "@JS@/blocks/audit.js";
""" + AUDIT_DATA + r"""
audit.set({ state: "ready", delegations: DELEGATIONS, options: OPTIONS, days: DAYS });
const button = audit.el.querySelector(".wb-blk-au-copy");
const fail = audit.el.querySelector(".wb-blk-au-copy-fail");
const seen = (b) => [b.attrs["aria-label"], b.textContent, b.children.map((c) => c.attrs ? c.attrs.class : "#text")];
button.click();
const copied = seen(button);
laters[0][0]();
const back = seen(button);
let answer = false;
const list = delegationList([DELEGATIONS[0]], { phone: true, onCopy: () => Promise.resolve(answer), later: () => {}, agentHref: () => "#" });
list.querySelector(".wb-blk-au-copy").click();
await settle();
const failed = [list.attrs.class, list.querySelector(".wb-blk-au-copy-fail").hidden, list.querySelector(".wb-blk-au-copy-fail").textContent, list.querySelector(".wb-blk-au-copy-fail").attrs.role, seen(list.querySelector(".wb-blk-au-copy"))];
answer = true;
list.querySelector(".wb-blk-au-copy").click();
await settle();
console.log(JSON.stringify({ copies, copied, back, ms: laters[0][1], COPIED_MS, failHidden: fail.hidden, failed, then: [list.querySelector(".wb-blk-au-copy-fail").hidden, seen(list.querySelector(".wb-blk-au-copy"))] }));
"""


@needs_node
def test_copy_reads_copied_with_the_check_for_two_seconds(tmp_path):
    o = run_node(tmp_path, COPY)
    assert o["copies"] == ["openhora delegation-remove --id bruno-1 --accept"]
    assert o["copied"] == ["Copied", "Copied", ["wb-icon wb-icon-check wb-i12", "#text"]]
    assert o["ms"] == 2000 == o["COPIED_MS"]
    assert o["back"] == ["Copy: Remove this delegation", "Copy", ["#text"]]
    assert o["failHidden"] is True
    assert o["failed"] == ["wb-blk-au-dels is-phone", False, "Could not copy. Select the command and copy it.", "status", ["Copy: Remove this delegation", "Copy", ["#text"]]]
    assert o["then"] == [True, ["Copied", "Copied", ["wb-icon wb-icon-check wb-i12", "#text"]]]


TIP = r"""
import "@FAKE@";
import { messageRows } from "@JS@/blocks/audit.js";
import { createChainView } from "@JS@/blocks/chain-view.js";
""" + CHAIN_DATA + r"""
const nodes = messageRows([{ label: "Today", messages: [DELEGATED] }], { agentHref: () => "#" });
const li = nodes[1].children[0];
const box = li.querySelector(".wb-blk-au-text"), tip = li.querySelector(".wb-blk-au-tip"), link = li.querySelector(".wb-blk-name-link");
const fire = (n, type, ev = {}) => (n.listeners[type] || []).forEach((fn) => fn(ev));
const seen = [];
fire(box, "mouseenter"); seen.push(tip.hidden);
fire(box, "mouseleave"); seen.push(tip.hidden);
link.matches = (s) => s === ":focus-visible";
link.focus(); fire(link, "focus"); seen.push(tip.hidden);
fire(box, "mouseenter"); fire(box, "mouseleave"); seen.push(tip.hidden);
let stopped = false;
fire(link, "keydown", { key: "Escape", stopPropagation() { stopped = true; } }); seen.push(tip.hidden);
fire(link, "blur");
link.matches = () => false;
fire(link, "focus"); seen.push(tip.hidden);
const text = li.querySelector(".wb-blk-au-cut");
text.scrollWidth = 100; text.clientWidth = 200;
fire(box, "mouseenter"); seen.push(tip.hidden);
console.log(JSON.stringify({ seen, stopped, described: link.attrs["aria-describedby"] === tip.attrs.id, rowControls: li.querySelectorAll("button").length }));
"""


@needs_node
def test_the_tooltip_of_a_cut_text(tmp_path):
    o = run_node(tmp_path, TIP)
    # hover shows it; keyboard focus on the row's first link shows it and a pointer passing keeps it; Escape hides it; a pointer's focus does not; a text not cut has none
    assert o["seen"] == [False, True, False, False, True, True, True]
    assert o["stopped"] is True and o["described"] is True
    assert o["rowControls"] == 0, "a row is not a control"


STATES_JS = r"""
import "@FAKE@";
import { createChainView } from "@JS@/blocks/chain-view.js";
import { createAuditView } from "@JS@/blocks/audit.js";
""" + AUDIT_DATA + r"""
const el = audit.el, out = {};
for (const state of ["loading", "empty", "error"]) {
  audit.set({ state, delegations: DELEGATIONS, options: OPTIONS, days: DAYS, older: true });
  const node = el.children[1].children[0];
  out[state] = { busy: el.attrs["aria-busy"] || null, kids: el.children[1].children.length, cls: node.attrs.class, role: node.attrs.role || null, text: node.textContent,
    filters: el.querySelectorAll(".wb-blk-au-filters").length };
}
el.querySelector(".wb-blk-tfail button").click();
audit.set({ state: "ready", phone: true, delegations: DELEGATIONS, options: OPTIONS, days: DAYS, older: true });
out.phone = [el.children[1].attrs.class, el.querySelector(".wb-blk-au-dels").attrs.class, el.querySelector(".wb-blk-au-filters").attrs.class, el.querySelectorAll(".wb-blk-au-list").map((l) => l.attrs.class)];
audit.set({ state: "ready", delegations: DELEGATIONS, options: OPTIONS, days: DAYS, older: true });
out.computer = [el.children[1].attrs.class, el.querySelector(".wb-blk-au-dels").attrs.class, el.querySelector(".wb-blk-au-filters").attrs.class];
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_audit_screens_states_and_the_phone(tmp_path):
    o = run_node(tmp_path, STATES_JS)
    assert o["loading"] == {"busy": "true", "kids": 1, "cls": "wb-blk-loading", "role": "status", "text": "Loading...", "filters": 0}
    assert o["empty"] == {"busy": None, "kids": 1, "cls": "wb-blk-au-empty", "role": None, "text": "No message between agents yet.", "filters": 0}
    assert o["error"] == {"busy": None, "kids": 1, "cls": "wb-blk-tfail", "role": None, "text": "This could not be read.Try again", "filters": 0}
    assert o["calls"] == ["retry"]
    assert o["phone"] == ["pui-card-content wb-blk-drawer-body wb-blk-au-body is-phone", "wb-blk-au-dels is-phone", "wb-blk-au-filters is-phone", ["wb-blk-au-list is-phone"] * 2]
    assert o["computer"] == ["pui-card-content wb-blk-drawer-body wb-blk-au-body", "wb-blk-au-dels", "wb-blk-au-filters"]


KEEP = r"""
import "@FAKE@";
import { createChainView } from "@JS@/blocks/chain-view.js";
import { createAuditView } from "@JS@/blocks/audit.js";
""" + AUDIT_DATA + r"""
audit.set({ state: "ready", delegations: DELEGATIONS, options: OPTIONS, days: DAYS, older: true });
const [agent] = audit.filters;
const close = audit.el.querySelector(".wb-blk-icon-sm");
agent.button.focus();
audit.set({ state: "ready", delegations: DELEGATIONS, options: OPTIONS, chosen: { agent: "ada" }, days: DAYS.slice(0, 1), older: false });
console.log(JSON.stringify({ button: agent.button.dropped || 0, bar: audit.el.querySelector(".wb-blk-au-filters").dropped || 0, close: close.dropped || 0,
  focus: document.activeElement === agent.button, label: agent.button.attrs["aria-label"] }));
"""


@needs_node
def test_a_new_read_keeps_the_filter_bar_and_its_focus(tmp_path):
    o = run_node(tmp_path, KEEP)
    assert o == {"button": 0, "bar": 0, "close": 0, "focus": True, "label": "Agent: Ada"}


# --- the gallery --------------------------------------------------------------------------------------------------------------------

GALLERY = r"""
import "@FAKE@";
import { settle } from "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-17"]);
await settle();
const section = main.querySelector("#ub-17");
const out = { title: section.children[0].textContent, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => ({
    state: cell.attrs["data-state"], caption: cell.querySelector("figcaption").textContent,
    root: cell.children[0].attrs.class,
    open: cell.querySelectorAll(".wb-blk-au-menu").filter((m) => !m.hidden).map((m) => m.attrs["aria-label"]),
    active: cell.querySelectorAll(".wb-blk-au-opt").filter((n) => n.cls().includes("is-active")).map((n) => n.textContent),
    focus: cell.querySelectorAll(".is-focus").map((n) => n.attrs["aria-label"] || n.textContent),
    back: cell.querySelectorAll(".wb-blk-cv-backlink").map((n) => n.textContent),
    stop: cell.querySelectorAll(".wb-blk-cv-stop").map((n) => n.textContent),
    error: cell.querySelectorAll('[role="alert"]').map((n) => n.textContent),
    entries: cell.querySelectorAll(".pui-checkpoint").length, rows: cell.querySelectorAll(".wb-blk-au-item").length,
    tips: cell.querySelectorAll(".wb-blk-au-tip").filter((t) => !t.hidden).length,
    copied: cell.querySelectorAll(".wb-blk-au-copy").map((b) => b.textContent),
    older: cell.querySelectorAll(".wb-blk-au-older").length,
    phone: cell.querySelectorAll(".is-phone").length,
    triggers: cell.querySelectorAll(".wb-blk-au-trig").map((b) => b.attrs["aria-label"]),
  }));
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_gallery_draws_every_state_of_the_boards(tmp_path):
    assert [s for s in EXPECTED_STATES if s.startswith("ub-17/")] == STATES
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["title"] == "UB-17 · Audit"
    for mode in ("wb-gal-dark", "wb-gal-light"):
        cells = {c["state"]: c for c in o["cells"][mode]}
        assert list(cells) == STATES
        for state, c in cells.items():
            assert c["caption"] == CAPTIONS[state.split("/", 1)[1]], state
            assert c["root"] == "wb-blk wb-blk-audit"
        s = lambda key: cells[f"ub-17/{key}"]  # noqa: E731
        assert s("chain-back")["back"] == ["Back to #12 · Add the pricing page"] and s("chain-head")["back"] == []
        assert s("chain-head-focus")["focus"] == ["Messages between agents", "Close"]
        assert s("msg-focus")["focus"] == ["Clara", "Publish the launch post"]
        assert s("stop-lines")["stop"] == ["chain stopped: hop limit reached", "chain stopped: budget reached"]
        assert s("chain-default")["entries"] == 3 and s("chain-default")["stop"] == []
        assert s("chain-external-waiting")["entries"] == 3
        assert s("chain-stopped")["entries"] == 2 and s("chain-stopped")["stop"] == ["chain stopped: budget reached"]
        assert s("chain-error")["error"] == ["This could not be read."] and s("chain-error")["entries"] == 0
        assert s("chain-phone-back")["back"] == ["Back to #13 · Write the launch post"]
        assert s("filter-buttons")["triggers"] == ["Agent", "Agent: Clara", "Kind"] and s("filter-buttons")["focus"] == ["Kind"]
        for key, menu in (("filter-agent-open", "Agent"), ("filter-kind-open", "Kind"), ("filter-chain-open", "Chain or request"), ("filter-provenance-open", "Provenance"),
                          ("filter-resolution-open", "Resolution"), ("filter-day-open", "Day"), ("filter-level-focus", "Level"), ("audit-filtered", "Kind"), ("audit-phone-menu", "Agent")):
            assert s(key)["open"] == [menu], key
        assert s("filter-level-focus")["active"] == ["N3"] and s("filter-agent-open")["active"] == [], "the ring only where the board draws keyboard focus"
        assert s("filter-kind-open")["triggers"] == ["Kind: delivery"] and s("filter-resolution-open")["triggers"] == ["Resolution: under delegation"]
        assert s("filter-day-open")["triggers"] == ["Day: Today"]
        assert s("show-older")["older"] == 2 and s("show-older")["focus"] == ["Show older"]
        assert s("delegation-copied")["copied"] == ["Copied"] and s("delegations")["copied"] == ["Copy", "Copy"]
        assert s("rows")["rows"] == 3 and s("row-tip")["tips"] == 1 and s("rows")["tips"] == 0
        assert s("audit-default")["rows"] == 8 and s("audit-default")["older"] == 1 and s("audit-default")["open"] == []
        assert s("audit-filtered")["rows"] == 2 and s("audit-filtered")["older"] == 0
        assert s("audit-filtered")["triggers"] == ["Agent: Clara", "Kind: delivery", "Chain or request", "Level", "Provenance", "Resolution", "Day"]
        assert s("audit-phone")["phone"] >= 4 and s("audit-default")["phone"] == 0
        assert s("audit-phone-loading")["rows"] == 0


def test_the_gallery_section_is_its_own_module_and_fictional():
    gallery = (DEMO / "gallery.js").read_text(encoding="utf-8")
    assert gallery.count("gallery-audit.js") == 1 and gallery.count("AUDIT_BLOCK") == 2, "one import line and one call"
    text = (DEMO / "gallery-audit.js").read_text(encoding="utf-8")
    assert "@" not in text and "https://" not in text and "http://" not in text
    names = set(re.findall(r'name: "([A-Z][a-z]+)"', text))
    assert names == {"Ada", "Bruno", "Clara"}
    css = (DEMO / "gallery.css").read_text(encoding="utf-8")
    for selector in (".wb-gal-au-alone", ".wb-gal-au-wide", ".wb-gal-au-room", ".wb-gal-w960", ".wb-gal-w390", ".wb-gal-au-fill", ".wb-gal-h692"):
        assert re.search(r"(?m)^" + re.escape(selector) + r" \{ ", css), selector


# --- the review's findings (group D) ---------------------------------------------------------------------------------------------

REVIEW = r"""
import "@FAKE@";
import { createChainView } from "@JS@/blocks/chain-view.js";
import { createAuditView, delegationList, messageRows } from "@JS@/blocks/audit.js";
""" + AUDIT_DATA + r"""
const out = {};
const kids = (n) => n.children.map((c) => (c.attrs.class || "").split(" ").filter((x) => x.startsWith("wb-blk-")).pop() || c.tagName);
// with a filter chosen the bar stays over a read that is loading, failed or found nothing; without one, the state stands alone, as the board draws it
const body = () => audit.el.children[audit.el.children.length - 1];
audit.set({ state: "ready", delegations: [], options: OPTIONS, chosen: { agent: "clara" }, days: DAYS });
const bar = body().querySelector(".wb-blk-au-filters");
audit.set({ state: "loading", options: OPTIONS, chosen: { agent: "clara" } });
out.loading = [kids(body()), kids(body().children[0]), body().querySelector(".wb-blk-au-filters") === bar, bar.dropped || 0];
audit.set({ state: "empty", options: OPTIONS, chosen: { agent: "clara" } });
out.empty = kids(body().children[0]);
audit.set({ state: "error", options: OPTIONS, chosen: { agent: "clara" } });
out.error = kids(body().children[0]);
audit.set({ state: "empty", options: OPTIONS });
out.unfiltered = kids(body());
audit.set({ state: "loading", options: OPTIONS });
out.first = kids(body());
// on the phone the views are the sheet at full: the grip on top and the size after the region's name
const grips = [];
const chain = createChainView({ onClose: () => {}, onBack: () => {}, onRetry: () => {}, agentHref: () => "#", pathHref: () => "#", size: "full", onGrip: () => grips.push("chain") });
chain.set({ state: "ready", back: "#13 · Write the launch post", auditHref: "#", chain: CHAIN, messages: [ASK] });
out.chain = [chain.el.attrs["aria-label"], kids(chain.el), chain.el.children[0].attrs["aria-label"], chain.el.children[0].attrs.title];
chain.el.children[0].click();
chain.set({ state: "error", auditHref: "#" });
out.chainError = chain.el.attrs["aria-label"];
const sheet = createAuditView({ onClose: () => {}, onFilter: () => {}, onOlder: () => {}, onRetry: () => {}, onCopy: () => true, agentHref: () => "#", size: "full", onGrip: () => grips.push("audit") });
sheet.set({ state: "loading", phone: true });
out.audit = [sheet.el.attrs["aria-label"], kids(sheet.el), sheet.el.children[0].attrs["aria-label"]];
sheet.el.children[0].click();
out.grips = grips;
out.drawer = [view.el.attrs["aria-label"], audit.el.attrs["aria-label"], audit.el.querySelectorAll(".wb-blk-tk-grip").length];
// Copy pressed twice: "Copied" stays 2 seconds after the last press; the first press's timer does not turn it back
const timers = [];
const list = delegationList([DELEGATIONS[0]], { onCopy: () => true, later: (fn) => timers.push(fn), agentHref: () => "#" });
const copy = list.querySelector(".wb-blk-au-copy");
copy.click(); copy.click();
timers[0]();
out.firstTimer = copy.textContent;
timers[1]();
out.lastTimer = copy.textContent;
// the first link of a row is described by the whole text only while the text is cut (measured again on focus)
const li = messageRows([{ label: "Today", messages: [DELEGATED] }], { agentHref: () => "#" })[1].children[0];
const link = li.querySelector(".wb-blk-name-link"), text = li.querySelector(".wb-blk-au-cut"), tip = li.querySelector(".wb-blk-au-tip");
const described = [link.attrs["aria-describedby"] === tip.attrs.id];
text.scrollWidth = 100; text.clientWidth = 200;
(link.listeners.focus || []).forEach((fn) => fn({}));
described.push(link.attrs["aria-describedby"] || null);
text.scrollWidth = 300;
(link.listeners.focus || []).forEach((fn) => fn({}));
described.push(link.attrs["aria-describedby"] === tip.attrs.id);
out.described = described;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_findings_of_the_review_filters_sheet_copy_and_description(tmp_path):
    o = run_node(tmp_path, REVIEW)
    assert o["loading"] == [["wb-blk-au-records"], ["wb-blk-au-filters", "wb-blk-loading"], True, 0], "the bar and its focused button stay in place"
    assert o["empty"] == ["wb-blk-au-filters", "wb-blk-au-empty"] and o["error"] == ["wb-blk-au-filters", "wb-blk-tfail"], "the filters can be cleared"
    assert o["unfiltered"] == ["wb-blk-au-empty"] and o["first"] == ["wb-blk-loading"]
    assert o["chain"] == ["Messages of this chain, full", ["wb-blk-tk-grip", "wb-blk-cv-back", "wb-blk-card-head", "wb-blk-cv-body"], "Panel size, full", "Panel size, full"]
    assert o["chainError"] == "Messages of this chain, the read failed, full"
    assert o["audit"] == ["Messages between agents, full", ["wb-blk-tk-grip", "wb-blk-card-head", "wb-blk-au-body"], "Panel size, full"]
    assert o["grips"] == ["chain", "audit"]
    assert o["drawer"] == ["Messages of this chain", "Messages between agents", 0], "a computer's drawer has no grip"
    assert o["firstTimer"] == "Copied" and o["lastTimer"] == "Copy"
    assert o["described"] == [True, None, True]
