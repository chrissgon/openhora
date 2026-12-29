"""Tests of the decision card block (UB-15, SCREEN-5): one waiting decision shown by its exact content and answered there and only there. Its rules and
icons, every kind and state the boards draw, the boards' copy, the hash bound in the markup and read back at the click, the keyboard (Esc, Ctrl or Cmd plus
Enter, the tab stops, the focus after a resolution), the tooltips of a cut title or project, the drop zone, and its section of the gallery. Offline: Node
and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_decision_card.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

# Every rule of the UB-15 section, in order: (selector, declarations). The canvas's rules each stands for: openhora-bridge.css 1253-1308 (the card),
# 256-263 (the avatar's working mark, the ring on the sunken fill), 452-454 (the command block), 517-526 (the disclosure), 558 (the check box),
# 602-604 (the text link), 625-637 (the fields), 700-715 (the table), 897-907 (the tooltip), 2068 (16 px fields on the phone), 2450-2456 (the small
# avatar), 2493-2501 (the drop zone).
RULES = [
    ('.wb-blk-dcd', 'display: flex; flex-direction: column; background-color: var(--wb-raised); color: var(--pui-text);'),
    ('.wb-blk-dcd-head', 'display: flex; flex-direction: column; align-items: stretch; gap: 4px; flex: none; padding: 10px 12px 10px 16px; background-color: transparent; color: var(--pui-text); border-bottom: 1px solid var(--pui-border);'),
    ('.wb-blk-dcd-back', 'align-self: flex-start; gap: 6px; padding: 0 4px 0 0; justify-content: flex-start;'),
    ('.wb-blk-dcd-id', 'display: flex; align-items: center; gap: 8px; min-width: 0;'),
    ('.wb-blk-dcd-kind', 'flex: none;'),
    ('.wb-blk-dcd-who', 'display: flex; align-items: center; gap: 6px; flex: 1 1 auto; min-width: 0;'),
    ('.wb-blk-dcd-who > .wb-blk-name-link', 'flex: none; font-size: 13px; font-weight: 600;'),
    ('.wb-blk-dcd-proj-host', 'position: relative; flex: 1 1 auto; min-width: 0; display: flex;'),
    ('.wb-blk-dcd-proj', 'display: block; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-dcd-age', 'flex: none; white-space: nowrap;'),
    ('.wb-blk-dcd-id > .wb-blk-icon-sm', 'flex: none;'),
    ('.wb-blk-dcd-body', 'display: flex; flex-direction: column; gap: 12px; flex: 1 1 auto; min-height: 0; padding: 14px 16px 16px; overflow-y: auto; scrollbar-width: thin; scrollbar-color: var(--pui-text-muted) transparent;'),
    ('.wb-blk-dcd-title-row', 'display: flex; align-items: center; gap: 8px; min-width: 0;'),
    ('.wb-blk-dcd-reqhost', 'position: relative; flex: none; min-width: 0; margin: -8px 0 0;'),
    ('.wb-blk-dcd-request', 'display: block; min-width: 0; margin: 0; font-size: 12px; line-height: 1.5; color: var(--pui-text-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-dcd-stops > .wb-blk-note-text > span', 'display: block;'),
    ('.wb-blk-dcd-tiphost', 'position: relative; flex: 1 1 auto; min-width: 0; display: block;'),
    ('.wb-blk-dcd-title', 'display: block; min-width: 0; margin: 0; font-size: 15px; line-height: 1.4; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-dcd-plain', 'flex: none; height: 28px; box-sizing: border-box; padding: 0 10px; font-size: 12px;'),
    ('.wb-blk-dcd-sec', 'display: flex; flex-direction: column; gap: 4px; min-width: 0;'),
    ('.wb-blk-dcd-exact', 'margin: 0; font-family: var(--wb-font-mono); font-size: 12.5px; line-height: 1.5; white-space: pre-wrap; overflow-wrap: anywhere; color: var(--pui-text);'),
    ('.wb-blk-dcd-hid', 'display: inline-block; unicode-bidi: isolate; direction: ltr; margin: 0 1px; padding: 0 3px; border: 1px solid var(--wb-ink-warn); border-radius: 4px; background-color: color-mix(in oklab, var(--pui-warn) 22%, transparent); color: var(--pui-text); font-family: var(--wb-font-mono); font-size: 10.5px; line-height: 1.4; white-space: nowrap;'),
    ('.wb-blk-dcd-hid::before', 'content: attr(data-mark);'),
    ('.wb-blk-dcd-hid > span', 'font-size: 0;'),
    ('.wb-blk-dcd-text', 'margin: 0; overflow-wrap: anywhere; white-space: pre-line;'),
    ('.wb-blk-dcd-text.is-plain', 'font-family: var(--wb-font-mono); font-size: 12.5px; white-space: pre-wrap;'),
    ('.wb-blk-dcd-md > .wb-md', 'white-space: pre-line;'),
    ('.wb-blk-dcd-rows', 'list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 2px;'),
    ('.wb-blk-dcd-rows > li', 'font-size: 13px; line-height: 1.5; white-space: pre-wrap; overflow-wrap: anywhere;'),
    ('.wb-blk-dcd-rows-foot', 'overflow-wrap: anywhere;'),
    ('.wb-blk-dcd-line', 'margin: 0; font-size: 13px; line-height: 1.5; color: var(--pui-text-muted); overflow-wrap: anywhere;'),
    ('.wb-blk-dcd-actions', 'align-items: center; flex-wrap: wrap;'),
    ('.wb-blk-dcd-actions > .pui-btn', 'gap: 6px;'),
    ('.wb-blk-dcd-working', 'margin-right: auto; font-size: 12px; color: var(--pui-text-muted);'),
    ('.wb-blk-dcd-withheld', 'margin: -4px 0 0; font-size: 12px; line-height: 1.5; color: var(--pui-text-muted); text-align: right;'),
    ('.wb-blk-dcd-resolved', 'display: flex; flex-direction: column; gap: 6px; padding: 10px 12px; border-radius: var(--pui-radius); background-color: var(--wb-sunken);'),
    ('.wb-blk-dcd-resolved-top', 'display: flex; align-items: center; gap: 8px; min-width: 0;'),
    ('.wb-blk-dcd-chip', 'flex: none;'),
    ('.wb-blk-dcd-resolved-title', 'min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--pui-text-muted);'),
    ('.wb-blk-dcd-by', 'display: block; margin: 0; font-size: 13px; line-height: 1.7; color: var(--pui-text-muted);'),
    ('.wb-blk-dcd-by > .wb-blk-avatar', 'display: inline-grid; vertical-align: middle; margin: -6px 4px -4px 2px;'),
    ('.wb-blk-dcd-by > .wb-blk-name-link', 'font-weight: 600;'),
    ('.wb-blk-dcd-resolved > .wb-blk-dcd-line', 'color: var(--pui-text);'),
    ('.wb-blk-dcd-resolved .wb-blk-avatar-mark', 'box-shadow: 0 0 0 2px var(--wb-sunken);'),
    ('.wb-blk-dcd .wb-blk-avatar-mark.is-working', 'background-color: var(--pui-success);'),
    ('.wb-blk-dcd-av-s', 'width: 20px; height: 20px;'),
    ('.wb-blk-dcd-av-s > .wb-blk-avatar-art', 'width: 20px; height: 20px;'),
    ('.wb-blk-dcd-paths', 'list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 2px;'),
    ('.wb-blk-dcd-path', 'display: flex; align-items: center; gap: 8px; min-width: 0; min-height: 28px;'),
    ('.wb-blk-dcd-path > code', 'flex: 1 1 auto; min-width: 0; white-space: pre-wrap; overflow-wrap: anywhere;'),
    ('.wb-blk-dcd-textlink', 'flex: none; font-size: 13px; color: var(--wb-link); text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 2px; text-decoration-color: var(--wb-link);'),
    ('.wb-blk-dcd-textlink:hover', 'text-decoration-thickness: 2px;'),
    ('.wb-blk-dcd-kept', 'margin-top: 4px;'),
    ('.wb-blk-dcd-chg-btn', 'align-self: flex-start; gap: 6px;'),
    ('.wb-blk-dcd-chg-code', 'overflow-wrap: anywhere;'),
    ('.wb-blk-dcd-chg-list', 'margin-top: 4px; gap: 6px;'),
    ('.wb-blk-dcd-chg-file', 'min-width: 0; overflow-wrap: anywhere;'),
    ('.wb-blk-dcd-chg-file > .wb-blk-dcd-chg-path', 'display: block;'),
    ('.wb-blk-dcd-chg-sum', 'display: flex; flex-direction: column; min-width: 0;'),
    ('.wb-blk-dcd-chg-path', 'color: var(--pui-text); font-weight: 400; overflow-wrap: anywhere;'),
    ('.wb-blk-dcd-chg-about', 'font-weight: 400; overflow-wrap: anywhere;'),
    ('.wb-blk-dcd-chg-lines', 'padding: 4px 0; font-family: var(--wb-font-mono); font-size: 12px; line-height: 1.5;'),
    ('.wb-blk-dcd-ln', 'display: flex; margin: 0; padding: 0 8px 0 0; color: var(--pui-text);'),
    ('.wb-blk-dcd-ln-s', 'flex: none; width: 20px; text-align: center; user-select: none;'),
    ('.wb-blk-dcd-ln-t', 'flex: 1 1 auto; min-width: 0; white-space: pre-wrap; overflow-wrap: anywhere;'),
    ('.wb-blk-dcd-ln.is-add', 'background-color: color-mix(in oklab, var(--pui-success) 16%, transparent);'),
    ('.wb-blk-dcd-ln.is-gone', 'background-color: color-mix(in oklab, var(--pui-error) 14%, transparent);'),
    ('.wb-blk-dcd-ln.is-place, .wb-blk-dcd-ln.is-word', 'padding: 4px 8px 2px 20px; font-family: var(--wb-font-system); color: var(--pui-text-muted);'),
    ('.wb-blk-dcd-more', 'padding: 0; border: 0; background: none; font-family: var(--wb-font-system); cursor: pointer;'),
    ('.wb-blk-dcd.is-phone .wb-blk-dcd-more', 'min-height: var(--wb-control-h);'),
    ('.wb-blk-dcd-waits', 'display: flex; flex-direction: column; gap: 6px; padding: 10px 12px; border-radius: var(--pui-radius); background-color: var(--wb-sunken);'),
    ('.wb-blk-dcd-wlist', 'list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px;'),
    ('.wb-blk-dcd-witem', 'display: flex; flex-direction: column; gap: 2px; padding-left: 0;'),
    ('.wb-blk-dcd-witem > .wb-blk-t-small', 'padding-left: 26px;'),
    ('.wb-blk-dcd-wnote', 'margin: 0;'),
    ('.wb-blk-dcd-check', 'display: flex; align-items: center; gap: 8px; font-size: 14px; line-height: 1.5;'),
    ('.wb-blk-dcd-disc', 'margin: 0;'),
    ('.wb-blk-dcd-disc > summary', 'display: flex; align-items: center; gap: 6px; min-height: 28px; cursor: pointer; list-style: none; font-size: 12px; font-weight: 600; color: var(--pui-text-muted);'),
    ('.wb-blk-dcd-disc > summary::-webkit-details-marker', 'display: none;'),
    ('.wb-blk-dcd-disc[open] > summary > .wb-icon', 'rotate: 90deg;'),
    ('.wb-blk-dcd-disc > .wb-blk-block, .wb-blk-dcd-disc > .wb-blk-actions', 'margin-top: 4px;'),
    ('.wb-blk-dcd-verdicts', 'justify-content: flex-start;'),
    ('.wb-blk-dcd-tbox', 'box-sizing: border-box; flex: none; width: 100%; max-width: 100%; container-type: inline-size; overflow-x: auto; border: 1px solid var(--pui-border); border-radius: var(--pui-radius); background-color: var(--wb-raised); scrollbar-width: thin; scrollbar-color: var(--pui-text-muted) transparent;'),
    ('.wb-blk-dcd-table', 'width: max-content; min-width: 100%; font-size: 12px; line-height: 1.5;'),
    ('.wb-blk-dcd-table th, .wb-blk-dcd-table td', 'box-sizing: border-box; padding: 7px 8px; white-space: pre-wrap; vertical-align: middle;'),
    ('.wb-blk-dcd-num', 'text-align: end; font-variant-numeric: tabular-nums;'),
    ('.wb-blk-dcd-twho', 'display: flex; align-items: center; gap: 6px; min-width: 0;'),
    ('.wb-blk-dcd-twho > .wb-blk-name-link', 'min-width: 0; max-width: 88px;'),
    ('.wb-blk-dcd-fld', 'min-width: 0;'),
    ('.wb-blk-dcd-fld > label', 'font-size: calc(var(--pui-font-size) * 0.857); line-height: 1.5;'),
    ('.wb-blk-dcd-fld > small', 'line-height: 1.5;'),
    ('.wb-blk-dcd-input', 'box-sizing: border-box; width: 100%; height: var(--wb-control-h);'),
    ('.wb-blk-dcd-textarea', 'box-sizing: border-box; width: 100%; line-height: 1.5; resize: none;'),
    ('.wb-blk-dcd-edge', '--pui-edge: var(--pui-muted);'),
    ('.wb-blk-dcd-edge[aria-invalid="true"]', '--pui-edge: var(--pui-error);'),
    ('.wb-blk-dcd.is-phone .wb-blk-dcd-input, .wb-blk-dcd.is-phone .wb-blk-dcd-textarea', 'font-size: 16px;'),
    ('.wb-blk-dcd-command', 'box-sizing: border-box; display: flex; align-items: flex-start; gap: 8px; min-width: 0; padding: 6px 6px 6px 10px; border-radius: var(--pui-radius); background-color: var(--wb-sunken);'),
    ('.wb-blk-dcd-command-code', 'flex: 1 1 auto; min-width: 0; margin: 0; padding-top: 3px; overflow-wrap: anywhere; white-space: pre-wrap;'),
    ('.wb-blk-dcd-copy', 'box-sizing: border-box; height: 28px; padding: 0 10px; font-size: 12px; flex: none;'),
    ('.wb-blk-dcd-drop', 'position: relative; box-sizing: border-box; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; width: 100%; min-height: 112px; padding: 16px; border: 2px dashed var(--pui-muted); border-radius: var(--pui-radius); background-color: var(--wb-sunken); color: var(--pui-text); text-align: center; cursor: pointer;'),
    ('.wb-blk-dcd-drop-in', 'position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0; border: 0; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap;'),
    ('.wb-blk-dcd-drop > .wb-icon', 'width: 24px; height: 24px; color: var(--pui-text-muted);'),
    ('.wb-blk-dcd-drop-t', 'min-width: 0; font-size: 14px; line-height: 1.5; font-weight: 600; overflow-wrap: anywhere;'),
    ('.wb-blk-dcd-drop-h', 'min-width: 0; overflow-wrap: anywhere;'),
    ('.wb-blk-dcd-drop.is-over', 'border-color: var(--pui-theme); background-color: color-mix(in oklab, var(--pui-theme) 14%, var(--wb-sunken));'),
    ('.wb-blk-dcd-drop.is-over > .wb-icon', 'color: var(--pui-theme);'),
    ('.wb-blk-dcd-drop.is-refused', 'border-color: var(--pui-error);'),
    ('.wb-blk-dcd-drop:has(.wb-blk-dcd-drop-in:focus-visible)', 'outline: 2px solid var(--pui-theme); outline-offset: 2px;'),
    ('.wb-blk-dcd-err', 'line-height: 1.5; color: var(--pui-error-ink, var(--wb-ink-error));'),
    ('.wb-blk-dcd-tip', 'position: absolute; position-area: none; inset: auto; margin: 0; z-index: 4; top: calc(100% + 8px); left: 0; display: block; box-sizing: border-box; width: max-content; max-width: min(20rem, 90vw); white-space: normal; overflow-wrap: anywhere; background-color: var(--pui-bg); box-shadow: var(--wb-elev); font-size: 12px; line-height: 1.4;'),
    ('.wb-blk-dcd-tip.is-end', 'left: auto; right: 0;'),
    ('.wb-blk-dcd-tip::after', 'content: ""; position: absolute; left: 16px; top: -5px; width: 8px; height: 8px; box-sizing: border-box; background-color: var(--pui-bg); rotate: 45deg; border-left: 1px solid var(--pui-border); border-top: 1px solid var(--pui-border);'),
]

# The plan's table in a narrow card: each row a block, every column drawn, its name before the values of the last three.
NARROW = [
    '@container (width <= 560px) { .wb-blk-dcd-table { display: block; width: 100%; min-width: 0; } }',
    '@container (width <= 560px) { .wb-blk-dcd-table thead { position: absolute; width: 1px; height: 1px; margin: -1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; } }',
    '@container (width <= 560px) { .wb-blk-dcd-table tbody { display: block; } }',
    '@container (width <= 560px) { .wb-blk-dcd-table tr { display: flex; flex-wrap: wrap; align-items: center; column-gap: 8px; row-gap: 2px; padding: 7px 8px; border-bottom: 1px solid var(--pui-border); } }',
    '@container (width <= 560px) { .wb-blk-dcd-table tr:last-child { border-bottom: 0; } }',
    '@container (width <= 560px) { .wb-blk-dcd-table tbody tr::after { content: ""; order: 1; flex-basis: 100%; } }',
    '@container (width <= 560px) { .wb-blk-dcd-table td { display: block; min-width: 0; padding: 0; border: 0; overflow-wrap: anywhere; } }',
    '@container (width <= 560px) { .wb-blk-dcd-table td:nth-child(2) { flex: 1 1 calc(100% - 40px); font-weight: 600; } }',
    '@container (width <= 560px) { .wb-blk-dcd-table td:nth-child(n+5) { order: 2; color: var(--pui-text-muted); } }',
    '@container (width <= 560px) { .wb-blk-dcd-table td:nth-child(5)::before { content: attr(data-label) " "; } }',
    '@container (width <= 560px) { .wb-blk-dcd-table td:nth-child(n+6)::before { content: "\\00b7  " attr(data-label) " "; } }',
]

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
# the canvas's own drawings of the four new icons (UB-15 board), as files of icons/
ICONS = {
    "arrow-left": '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/></svg>',
    "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>',
    "rotate-ccw": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/></svg>',
    "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" x2="12" y1="3" y2="15"/></svg>',
}

STATES = [
    "ub-15/head", "ub-15/head-back-agent", "ub-15/head-back-inbox", "ub-15/head-back-day", "ub-15/head-reception", "ub-15/head-long-project",
    "ub-15/exact", "ub-15/exact-focus", "ub-15/plain", "ub-15/note", "ub-15/answer-focus", "ub-15/actions-focus", "ub-15/in-flight", "ub-15/failure",
    "ub-15/withheld-part", "ub-15/resolved-part", "ub-15/resolved-delegation-part",
    "ub-15/effect", "ub-15/question", "ub-15/acceptance", "ub-15/your-document", "ub-15/plan", "ub-15/route", "ub-15/route-choose", "ub-15/review", "ub-15/delivery",
    "ub-15/error-write", "ub-15/error-elsewhere", "ub-15/drop-over", "ub-15/drop-refused", "ub-15/error-stale", "ub-15/error-config", "ub-15/resolved",
    "ub-15/resolved-last", "ub-15/resolved-colleague", "ub-15/resolved-delegation", "ub-15/resolved-peers", "ub-15/withheld", "ub-15/lan", "ub-15/reopened",
    "ub-15/reopen-refused", "ub-15/long-title", "ub-15/markup-title", "ub-15/long-exact", "ub-15/hidden",
    "ub-15/computer", "ub-15/phone", "ub-15/phone-question", "ub-15/phone-resolved",
]


def ub15_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-15 decision card --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules, the icons and the modules --------------------------------------------------------------------------------------


def test_the_decision_card_rules():
    section = strip_comments(ub15_section())
    lines = [ln for ln in section.splitlines() if ln.strip() and not ln.startswith("@container")]
    assert [ln for ln in section.splitlines() if ln.startswith("@container")] == NARROW
    assert [ln.split(" {", 1)[0] for ln in lines] == [s for s, _ in RULES], "the section holds exactly the rules of the table, in order"
    for selector, text in RULES:
        assert rule(selector) == declarations(text), selector
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(", section), "tokens only: no colour literal, no address"
    # the head has no fill in either theme and a line under it; the buttons keep the control's height (the inbox's rule); the exact content never scrolls
    assert rule(".wb-blk-dcd-head")["background-color"] == "transparent" and rule(".wb-blk-dcd-head")["border-bottom"] == "1px solid var(--pui-border)"
    assert rule(".wb-blk-actions > .pui-btn")["height"] == "var(--wb-control-h)"
    assert "overflow" not in rule(".wb-blk-dcd-exact") and rule(".wb-blk-dcd-exact")["white-space"] == "pre-wrap"


def test_the_four_new_icons_are_files_and_names():
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name, shape in ICONS.items():
        assert (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8") == WRAPPER + shape + "\n", name
    for name in (*ICONS, "x", "circle-alert", "chevron-right"):
        assert f'"{name}"' in listed
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base


def test_the_modules_draw_with_icon_files_and_reach_nothing():
    card = (BLOCKS / "decision-card.js").read_text(encoding="utf-8")
    model = (BLOCKS / "decision-card-model.js").read_text(encoding="utf-8")
    assert "<svg" not in card and "innerHTML" not in card and "innerHTML" not in model
    assert re.findall(r"""from\s+["']([^"']+)["']""", card) == ["../dom.js", "../frame/icons.js", "./spinner.js", "./bust.js", "./children.js", "./scroll-in.js", "./inbox-model.js", "./hidden-text.js", "./decision-card-model.js"]
    assert re.findall(r"""from\s+["']([^"']+)["']""", model) == ["../format.js"]
    assert not re.search(r"\bdocument\.[a-z]", model) and "../dom.js" not in model, "the model is pure"
    assert "location" not in card and "fetch" not in card


# --- the model -----------------------------------------------------------------------------------------------------------------

MODEL = r"""
import "@FAKE@";
import * as m from "@JS@/blocks/decision-card-model.js";
const b = (...a) => m.buttonsFor(...a).map((x) => [x.word, x.label, x.busy, x.solid]);
console.log(JSON.stringify({
  effect: b("effect", ["approved", "rejected"]),
  review: b("review", ["released", "answered"]),
  question: b("question", ["answered"]),
  unknown: b("effect", ["approved", "rejected", "archive"]), kind: b("memo", ["approved"]), none: b("plan", []),
  withheld: b("effect", ["approved", "rejected"], { withheld: ["approved"] }), lan: b("effect", ["approved", "rejected"], { lanDelivery: true }),
  lines: [m.withheldLine(["approved"]), m.withheldLine(["approved", "rejected"]), m.withheldLine(["accepted", "approved"]), m.withheldLine([])],
  jobs: [m.isJob("effect", "approved"), m.isJob("effect", "rejected"), m.isJob("question", "route"), m.isJob("question", "answered"), m.isJob("review", "released")],
  results: [m.resultText("effect", "approved"), m.resultText("question", "answered"), m.resultText("review", "released"), m.resultText("question", "routed"), m.resultText("question", "cancelled")],
  next: [m.nextLabel(1), m.nextLabel(4)], reopened: [m.reopenedLine("question"), m.reopenedLine("review")],
  names: [m.cardName("effect", "Bruno", "Northwind site"), m.cardName("your_document", "Clara", "Northwind site")],
  avatar: [m.avatarName({ key: "bruno", name: "Bruno", state: "waiting" }), m.avatarName({ key: "ada", name: "Ada", state: "working" }), m.avatarName({ key: "clara", name: "Clara", state: "idle" })],
  drop: [m.dropHint(31, "26.2 MB"), m.dropRefusal("26.2 MB")], go: [m.goAheadLabel("Check the links"), m.waitsFor("Build the pricing page")],
}));
"""


@needs_node
def test_the_buttons_and_the_words_of_the_model(tmp_path):
    o = run_node(tmp_path, MODEL)
    # REQ-21, REQ-55: one button per known word, every other word first, the first word last (solid, at the right end); the approve button's label
    assert o["effect"] == [["rejected", "Reject", "Rejecting...", False], ["approved", "Approve this content", "Approving...", True]]
    assert o["review"] == [["answered", "Send back with a comment", "Sending...", False], ["released", "Release (stays a draft)", "Releasing...", True]]
    assert o["question"] == [["answered", "Send answer", "Sending...", True]]
    assert o["unknown"] == o["effect"] and o["kind"] == [] and o["none"] == []
    assert o["withheld"] == [["rejected", "Reject", "Rejecting...", False]] and o["lan"] == o["withheld"]
    assert o["lines"] == ["The project's settings do not allow this on the page: approve.", "The project's settings do not allow this on the page: approve, reject.",
                          "The project's settings do not allow this on the page: approve.", ""]
    assert o["jobs"] == [True, False, True, False, True]
    assert o["results"] == ["Effect approved", "Question answered", "Review released", "Request routed", "Request cancelled"]
    assert o["next"] == ["Next decision (1 left)", "Next decision (4 left)"]
    assert o["reopened"] == ["Reopened by you. A new question waits for you.", "Reopened by you. A new review waits for you."]
    assert o["names"] == ["Effect from Bruno, Northwind site", "Your document from Clara, Northwind site"]
    assert o["avatar"] == ["Bruno, waiting for you", "Ada, working", "Clara, idle"]
    assert o["drop"] == ["To task #31. At most 26.2 MB.", "This file is larger than 26.2 MB."]
    assert o["go"] == ["Go ahead on Check the links", "waits for Build the pricing page"]


# --- the card ------------------------------------------------------------------------------------------------------------------

# The shared models of the Node tests: the boards' fictional data.
MODELS = r"""
const BRUNO = { key: "bruno", name: "Bruno", state: "waiting" }, CLARA = { key: "clara", name: "Clara", state: "idle" }, ADA = { key: "ada", name: "Ada", state: "working" };
const RECEPTION = { key: "reception", name: "Reception", state: "idle" };
const PUBLISH = "Telegram · Northwind channel\nThe pricing page is live: three plans, one clear price list. northwind.example/pricing";
const effect = (c = {}) => ({ id: 42, kind: "effect", title: "Post the pricing launch on Telegram", hash: "h-42", agent: BRUNO, projectName: "Northwind site", age: "1 h",
  actions: ["approved", "rejected"], effect: { variant: "publish", text: PUBLISH }, ...c });
const question = (c = {}) => ({ id: 44, kind: "question", title: "Which layout goes on the pricing page?", hash: "h-44", agent: CLARA, projectName: "Northwind site", age: "3 min",
  actions: ["answered"], text: "Two drafts are ready: the plans as three cards, or as one comparison table. Which one should the page use?", ...c });
const plan = (c = {}) => ({ id: 47, kind: "plan", title: "Add the pricing page", hash: "h-47", agent: RECEPTION, projectName: "Northwind site", age: "25 min", actions: ["approved", "rejected"],
  plan: { rows: [{ n: "1", title: "Write the plan copy", skill: "write-post", agent: BRUNO, after: "-", milestone: "no", web: "no" },
                 { n: "3", title: "Check the links", skill: "check-links", agent: ADA, after: "2", milestone: "no", web: "yes" }],
          waits: [{ key: "check-links", task: "Check the links", waitsFor: "Build the pricing page" }],
          limits: "Up to 2 tasks at a time; each run at most 900 s, retried at most 2 times. At least 3 runs.", text: "1. Write the plan copy" }, ...c });
const review = (c = {}) => ({ id: 49, kind: "review", title: "Review the pricing page draft", hash: "h-49", agent: ADA, projectName: "Northwind site", age: "2 h", actions: ["released", "answered"],
  text: "The page has three plans.", review: { returned: ["site/pricing.html", "site/plans.css"], kept: ["notes/pricing-draft.md"], ending: "Done", taskId: 31, limit: "26.2 MB", maxBytes: 100 }, ...c });
const route = (choosing) => ({ id: 48, kind: "question", title: "No flow was named for request #14", hash: "h-48", agent: RECEPTION, projectName: "Northwind site", age: "2 min", actions: [],
  text: "The reception’s reply named no flow for this request.", route: { reply: "Request #14 asks for a page.", choosing, flows: ["launch-post", "site-page"], flow: "launch-post" } });
const calls = [];
const handlers = {
  onClose: () => calls.push(["close"]), onBack: () => calls.push(["back"]), onAnswer: (id, word, payload) => calls.push(["answer", id, word, payload]),
  onStale: (id) => calls.push(["stale", id]), agentHref: (a) => `#/p/northwind-site/agent/${a}`, onPlain: (on) => calls.push(["plain", on]), onCopy: (t) => calls.push(["copy", t]),
  onOpenPath: (p) => calls.push(["open", p]), onChooseFlow: (id) => calls.push(["choose", id]), onHandFile: (id, f) => calls.push(["file", id, f.name]),
  onVerdict: (id, w) => calls.push(["verdict", id, w]), onNext: () => calls.push(["next"]), onReopen: (id) => calls.push(["reopen", id]),
};
const q = (root, s) => root.querySelector(s), qa = (root, s) => root.querySelectorAll(s);
const btns = (root) => qa(root, ".wb-blk-dcd-actions button").map((b) => ({ text: b.textContent, cls: b.attrs.class, word: b.attrs["data-word"] || null, disabled: b.disabled, busy: b.attrs["aria-busy"] || null }));
const key = (el, k, extra = {}) => { let stopped = false; (el.listeners.keydown || []).forEach((fn) => fn({ key: k, preventDefault() {}, stopPropagation() { stopped = true; }, ...extra })); return stopped; };
"""

KINDS = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
@MODELS@
const draw = (model) => { const c = createDecisionCard(handlers); c.set(model); return c.el; };
const headOf = (el) => {
  const head = q(el, ".wb-blk-dcd-head");
  const id = q(head, ".wb-blk-dcd-id");
  return { cls: head.attrs.class, back: q(head, ".wb-blk-dcd-back") ? q(head, ".wb-blk-dcd-back").textContent : null,
    row: id.children.map((c) => c.attrs.class), kind: q(id, ".pui-badge").textContent, avatar: q(id, ".wb-blk-avatar").attrs["aria-label"],
    mark: q(id, ".wb-blk-avatar-mark").attrs.class, link: [q(id, ".wb-blk-name-link").textContent, q(id, ".wb-blk-name-link").attrs.href],
    proj: q(id, ".wb-blk-dcd-proj").textContent, projTitle: q(id, ".wb-blk-dcd-proj").attrs.title, age: q(id, ".wb-blk-dcd-age").textContent,
    close: [q(id, ".wb-blk-icon-sm").attrs["aria-label"], q(id, ".wb-blk-icon-sm").attrs.title] };
};
const out = {};
for (const [name, model] of Object.entries({
  effect: effect(), deliver: effect({ effect: { variant: "deliver", text: "video: launch-teaser.mp4" } }), question: question(),
  acceptance: { ...question({ kind: "acceptance", actions: ["accepted", "rejected"], agent: RECEPTION }) }, document: question({ kind: "your_document", actions: [] }),
  plan: plan(), route: route(false), choose: route(true), review: review(), back: effect({ back: "Bruno" }),
})) {
  const el = draw(model);
  const body = q(el, ".wb-blk-dcd-body");
  out[name] = {
    root: { cls: el.attrs.class, role: el.attrs.role, label: el.attrs["aria-label"], hash: el.attrs["data-hash"] }, head: headOf(el),
    parts: body.children.map((c) => c.attrs.class || c.tagName), text: el.textContent, buttons: btns(el),
    title: [q(body, ".wb-blk-dcd-title").tagName, q(body, ".wb-blk-dcd-title").attrs.title], plain: q(body, ".wb-blk-dcd-plain") ? [q(body, ".wb-blk-dcd-plain").textContent, q(body, ".wb-blk-dcd-plain").attrs["aria-pressed"]] : null,
    exact: qa(body, "pre").map((p) => [p.attrs.tabindex || null, p.attrs["aria-label"] || null, p.textContent]),
    labels: qa(body, "label").map((l) => [l.textContent, l.attrs.for || null]), fields: qa(body, ".pui-input").map((i) => [i.tagName, i.attrs.id, i.attrs.rows || null, i.attrs["aria-keyshortcuts"] || null]),
    small: qa(body, "small").map((s) => s.textContent), lines: qa(body, ".wb-blk-dcd-line").map((p) => p.textContent), summaries: qa(body, "summary").map((s) => s.textContent),
    tabstops: [...el.walk()].filter((n) => n.attrs && n.attrs.tabindex === "0").map((n) => n.attrs["aria-label"] || n.attrs.class),
  };
}
const p = draw(plan());
out.table = { box: [q(p, ".wb-blk-dcd-tbox").attrs.tabindex, q(p, ".wb-blk-dcd-tbox").attrs.role, q(p, ".wb-blk-dcd-tbox").attrs["aria-label"]],
  heads: qa(p, "th").map((t) => [t.textContent, t.attrs.scope]), cells: qa(p, "tbody tr").map((tr) => tr.children.map((td) => td.textContent)),
  agent: q(p, "tbody .wb-blk-name-link").attrs.title, waits: q(p, ".wb-blk-dcd-waits").textContent, check: q(p, ".pui-checkbox").attrs.type };
const r = draw(review());
out.paths = qa(r, ".wb-blk-dcd-path").map((li) => [q(li, "code").textContent, q(li, "a") ? [q(li, "a").textContent, q(li, "a").attrs["aria-label"]] : null]);
out.verdicts = qa(r, ".wb-blk-dcd-verdicts button").map((b) => b.textContent);
out.drop = { input: [q(r, ".wb-blk-dcd-drop-in").attrs.type, q(r, ".wb-blk-dcd-drop-in").attrs["aria-label"]], text: q(r, ".wb-blk-dcd-drop").textContent, icon: q(r, ".wb-blk-dcd-drop .wb-icon").attrs.class };
const ch = draw(route(true));
out.flows = qa(ch, "option").map((o) => [o.textContent, "selected" in o.attrs]);
console.log(JSON.stringify(out));
"""


@needs_node
def test_every_kind_draws_one_anatomy_with_the_boards_copy(tmp_path):
    o = run_node(tmp_path, KINDS.replace("@MODELS@", MODELS))
    e = o["effect"]
    assert e["root"] == {"cls": "wb-blk pui-card wb-blk-drawer wb-blk-dcd", "role": "region", "label": "Effect from Bruno, Northwind site", "hash": "h-42"}
    assert "h-42" not in e["text"], "the hash is bound in the markup and never shown (REQ-20)"
    assert e["head"] == {"cls": "pui-card-header wb-blk-dcd-head", "back": None, "row": ["pui-badge pui-soft pui-warn wb-blk-dcd-kind", "wb-blk-dcd-who", "wb-blk-t-small wb-blk-t-muted wb-blk-dcd-age", "pui-btn pui-link pui-surface wb-blk-icon-sm"],
                         "kind": "effect", "avatar": "Bruno, waiting for you", "mark": "wb-blk-avatar-mark is-waiting", "link": ["Bruno", "#/p/northwind-site/agent/bruno"],
                         "proj": "· Northwind site", "projTitle": "Northwind site", "age": "1 h", "close": ["Close", "Close"]}
    assert e["parts"] == ["wb-blk-dcd-title-row", "wb-blk-dcd-sec", "wb-blk-dcd-line", "pui-field-group wb-blk-dcd-fld", "wb-blk-actions wb-blk-dcd-actions"]
    assert e["title"] == ["H3", "Post the pricing launch on Telegram"] and e["plain"] is None
    assert e["exact"] == [["0", "Exact content of the publish", "Telegram · Northwind channel\nThe pricing page is live: three plans, one clear price list. northwind.example/pricing"]]
    assert "Exact content of the publish (what will be sent):" in e["text"] and e["lines"] == ["Nothing is sent before you approve this content."]
    assert e["labels"] == [["Note (optional, used when you reject)", e["fields"][0][1]]] and e["fields"][0][0] == "INPUT"
    assert [(b["text"], b["cls"]) for b in e["buttons"]] == [("Reject", "pui-btn pui-outline pui-surface"), ("Approve this content", "pui-btn pui-solid pui-theme")]
    assert e["tabstops"] == ["Exact content of the publish"], "the exact content is the one tab stop beside the controls (REQ-28), before the buttons"
    d = o["deliver"]
    assert d["exact"] == [["0", "The delivery document", "video: launch-teaser.mp4"]] and "The delivery: what your approval covers" in d["text"]
    assert d["lines"] == ["Nothing is marked downloadable before you approve this content."]
    qn = o["question"]
    assert qn["head"]["kind"] == "question" and qn["head"]["avatar"] == "Clara, idle" and qn["head"]["mark"] == "wb-blk-avatar-mark"
    assert qn["plain"] == ["Plain text", "false"] and qn["parts"] == ["wb-blk-dcd-title-row", "wb-blk-dcd-text", "pui-field-group wb-blk-dcd-fld", "wb-blk-actions wb-blk-dcd-actions"]
    assert qn["fields"][0][0] == "TEXTAREA" and qn["fields"][0][2] == "3" and qn["fields"][0][3] == "Control+Enter Meta+Enter"
    assert qn["labels"][0][0] == "Your answer" and qn["small"] == ["Ctrl or Cmd plus Enter sends."]
    assert [b["text"] for b in qn["buttons"]] == ["Send answer"]
    a = o["acceptance"]
    assert a["plain"] == ["Plain text", "false"] and [b["text"] for b in a["buttons"]] == ["Reject", "Accept"] and a["root"]["label"] == "Acceptance from Reception, Northwind site"
    doc = o["document"]
    assert doc["head"]["kind"] == "your document" and doc["buttons"] == [] and doc["lines"] == ["Delivering a document is not available on this page yet."] and doc["plain"] is None
    pl = o["plan"]
    assert [b["text"] for b in pl["buttons"]] == ["Reject", "Approve this plan"] and pl["summaries"] == ["Plan as text"]
    assert pl["lines"] == ["Up to 2 tasks at a time; each run at most 900 s, retried at most 2 times. At least 3 runs."]
    assert pl["tabstops"] == ["Plan tasks"], "the plan is a named tab stop and no hash is one (REQ-28)"
    assert o["table"]["box"] == ["0", "region", "Plan tasks"]
    assert o["table"]["heads"] == [[w, "col"] for w in ["#", "Task", "Skill", "Agent", "After", "Milestone", "Web"]]
    assert o["table"]["cells"] == [["1", "Write the plan copy", "write-post", "Bruno", "-", "no", "no"], ["3", "Check the links", "check-links", "Ada", "2", "no", "yes"]]
    assert o["table"]["agent"] == "Bruno" and o["table"]["check"] == "checkbox" and o["table"]["waits"] == (
        "Before it startsGo ahead on Check the linkswaits for Build the pricing pageTick Go ahead to start a task without waiting for what is listed; a task you leave unticked waits.")
    ro = o["route"]
    assert ro["plain"] == ["Plain text", "false"] and ro["summaries"] == ["Show the agent's reply"]
    assert [(b["text"], b["cls"]) for b in ro["buttons"]] == [("Cancel the request", "pui-btn pui-outline pui-surface"), ("Choose a flow", "pui-btn pui-outline pui-theme")]
    assert ro["exact"] == [["0", "The planning agent's reply", "Request #14 asks for a page."]]
    co = o["choose"]
    assert [b["text"] for b in co["buttons"]] == ["Cancel the request", "Choose a flow", "Route with this flow"] and co["buttons"][2]["cls"] == "pui-btn pui-solid pui-theme"
    assert co["labels"][0][0] == "Flow" and co["small"] == ["The request is planned from this flow."] and o["flows"] == [["launch-post", True], ["site-page", False]]
    rv = o["review"]
    assert rv["plain"] == ["Plain text", "false"] and rv["summaries"] == ["Record a verdict"] and rv["lines"] == ["Ending: Done"]
    assert [b["text"] for b in rv["buttons"]] == ["Send back with a comment", "Release (stays a draft)"]
    assert [lb[0] for lb in rv["labels"]] == ["Comment", "Drop a file here or click to chooseTo task #31. At most 26.2 MB."]
    assert "Returned" in rv["text"] and "Kept" in rv["text"] and "Hand a file over" in rv["text"]
    assert o["paths"] == [["site/pricing.html", ["Open", "Open site/pricing.html"]], ["site/plans.css", ["Open", "Open site/plans.css"]], ["notes/pricing-draft.md", None]]
    assert o["verdicts"] == ["worked", "corrected", "failed"]
    assert o["drop"] == {"input": ["file", "Hand a file over"], "text": "Drop a file here or click to chooseTo task #31. At most 26.2 MB.", "icon": "wb-icon wb-icon-upload wb-i18"}
    assert o["back"]["head"]["back"] == "Back to Bruno"


STATES_JS = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
@MODELS@
const draw = (model) => { const c = createDecisionCard(handlers); c.set(model); return c.el; };
const notes = (el) => qa(el, ".wb-blk-note").map((n) => [n.attrs.role, n.textContent]);
const order = (el) => q(el, ".wb-blk-dcd-body").children.map((c) => c.attrs.class || c.tagName);
const out = {};
let el = draw(effect({ busy: "approved" }));
out.flight = { buttons: btns(el), working: q(el, ".wb-blk-dcd-working") ? [q(el, ".wb-blk-dcd-working").textContent, q(el, ".wb-blk-dcd-working").attrs.role] : null,
  spin: q(el, "[aria-busy] .wb-blk-spin").attrs.class, note: q(el, "input").disabled };
el = draw(effect({ busy: "rejected" }));
out.reject = { buttons: btns(el), working: Boolean(q(el, ".wb-blk-dcd-working")) };
el = draw(effect({ failure: { text: "Something went wrong and the result is not known. Load the page again to see whether it was taken." } }));
out.failure = { notes: notes(el), order: order(el), buttons: btns(el), icon: q(el, ".wb-blk-note .wb-icon").attrs.class };
el = draw(effect({ failure: { text: "Not sent: this project's settings changed and wait to be accepted.", command: "openhora accept-config --project northwind-site" } }));
q(el, ".wb-blk-dcd-copy").click();
out.config = { notes: notes(el), order: order(el), code: q(el, ".wb-blk-dcd-command code").textContent, copy: [q(el, ".wb-blk-dcd-copy").textContent, q(el, ".wb-blk-dcd-copy").attrs["aria-label"]] };
el = draw(effect({ withheld: ["approved"] }));
out.withheld = { buttons: btns(el).map((b) => b.text), line: [q(el, ".wb-blk-dcd-withheld").textContent, q(el, ".wb-blk-dcd-withheld").attrs.role], order: order(el) };
el = draw(effect({ lan: true, effect: { variant: "deliver", text: "video: launch-teaser.mp4" } }));
out.lan = { buttons: btns(el).map((b) => b.text), lines: qa(el, ".wb-blk-dcd-line").map((p) => p.textContent), withheld: Boolean(q(el, ".wb-blk-dcd-withheld")) };
el = draw(effect({ lan: true }));
out.lanPublish = btns(el).map((b) => b.text);
el = draw(effect({ resolved: { outcome: "approved", left: 1 } }));
out.resolved = { order: order(el), box: [q(el, ".wb-blk-dcd-resolved").attrs.role, q(el, ".wb-blk-dcd-chip").textContent, q(el, ".wb-blk-dcd-chip").attrs.class, q(el, ".wb-blk-dcd-resolved-title").textContent],
  buttons: btns(el), icon: q(el, ".wb-blk-dcd-actions .wb-icon").attrs.class, fields: qa(el, "input").length, exact: qa(el, "pre").length };
q(el, ".wb-blk-dcd-actions button").click();
el = draw(question({ resolved: { outcome: "answered", left: 0 } }));
out.last = { buttons: btns(el), actions: Boolean(q(el, ".wb-blk-dcd-actions")) };
el = draw(question({ resolved: { outcome: "answered", by: { how: "agent", agent: ADA }, left: 0 } }));
out.colleague = { by: q(el, ".wb-blk-dcd-by").textContent, avatar: [q(el, ".wb-blk-dcd-by .wb-blk-avatar").attrs.class, q(el, ".wb-blk-dcd-by .wb-blk-avatar").attrs["aria-label"]], buttons: btns(el) };
const delegated = (c = {}) => question({ id: 50, actions: ["reopen"], agent: BRUNO, resolved: { outcome: "answered", by: { how: "delegation", agent: BRUNO, delegation: "weekly posts" }, left: 0 }, ...c });
el = draw(delegated());
q(el, ".wb-blk-dcd-actions button").click();
out.delegation = { by: q(el, ".wb-blk-dcd-by").textContent, link: q(el, ".wb-blk-dcd-by .wb-blk-name-link").attrs.href, buttons: btns(el), icon: q(el, ".wb-blk-dcd-actions .wb-icon").attrs.class };
el = draw(delegated({ resolved: { outcome: "answered", by: { how: "delegation", agent: BRUNO, delegation: "weekly posts" }, reopened: true, left: 1 } }));
out.reopened = { lines: qa(el, ".wb-blk-dcd-resolved .wb-blk-dcd-line").map((p) => p.textContent), buttons: btns(el).map((b) => b.text) };
el = draw(delegated({ failure: { text: "Task 31 is running: reopen this decision after the run ends." } }));
out.refused = { order: order(el), notes: notes(el) };
el = draw(review({ actions: ["reopen"], resolved: { outcome: "released", by: { how: "peers" }, left: 0 } }));
out.peers = { by: q(el, ".wb-blk-dcd-by").textContent, chip: q(el, ".wb-blk-dcd-chip").textContent, buttons: btns(el).map((b) => b.text) };
el = draw(route(false));
el = draw({ ...route(false), resolved: { outcome: "routed", left: 0 } });
out.routed = q(el, ".wb-blk-dcd-chip").textContent;
el = draw(effect({ title: "<img src=x onerror=alert(1)>" }));
out.markup = { title: q(el, ".wb-blk-dcd-title").textContent, kids: q(el, ".wb-blk-dcd-title").children.map((c) => c.isText ? "text" : c.tagName) };
el = draw(question({ plain: true }));
q(el, ".wb-blk-dcd-plain").click();
out.plain = { cls: q(el, ".wb-blk-dcd-plain").attrs.class, pressed: q(el, ".wb-blk-dcd-plain").attrs["aria-pressed"], text: q(el, ".wb-blk-dcd-text").attrs.class };
el = draw(effect({ phone: true }));
out.phone = el.attrs.class;
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_every_state_of_the_boards(tmp_path):
    o = run_node(tmp_path, STATES_JS.replace("@MODELS@", MODELS))
    # in flight: the pressed button reads its "-ing" word with the 12 px spinner, every button and field is disabled, "Working..." for a job only
    f = o["flight"]
    assert [(b["text"], b["disabled"], b["busy"]) for b in f["buttons"]] == [("Reject", True, None), ("Approving...", True, "true")]
    assert f["working"] == ["Working...", "status"] and f["spin"] == "wb-blk-spin wb-blk-spin-12" and f["note"] is True
    assert [b["text"] for b in o["reject"]["buttons"]] == ["Rejecting...", "Approve this content"] and o["reject"]["working"] is False
    # the failure line above the buttons, which are enabled again (REQ-25); the configuration's refusal with its command and Copy (REQ-56)
    assert o["failure"]["notes"] == [["alert", "Something went wrong and the result is not known. Load the page again to see whether it was taken."]]
    assert o["failure"]["order"][-2:] == ["wb-blk-note pui-soft pui-error", "wb-blk-actions wb-blk-dcd-actions"] and not any(b["disabled"] for b in o["failure"]["buttons"])
    assert o["failure"]["icon"] == "wb-icon wb-icon-circle-alert wb-i16"
    c = o["config"]
    assert c["notes"] == [["alert", "Not sent: this project's settings changed and wait to be accepted."]]
    assert c["order"][-3:] == ["wb-blk-note pui-soft pui-error", "wb-blk-dcd-command", "wb-blk-actions wb-blk-dcd-actions"]
    assert c["code"] == "openhora accept-config --project northwind-site" and c["copy"] == ["Copy", "Copy: Accept the configuration"]
    # the policy line under the remaining controls (REQ-23); the LAN page's sentence in the content's flow, with Reject left (only for a delivery)
    assert o["withheld"]["buttons"] == ["Reject"] and o["withheld"]["line"] == ["The project's settings do not allow this on the page: approve.", "note"]
    assert o["withheld"]["order"][-2:] == ["wb-blk-actions wb-blk-dcd-actions", "wb-blk-dcd-withheld"]
    assert o["lan"] == {"buttons": ["Reject"], "lines": ["A video is approved only on the page opened where the platform runs, never from another device."], "withheld": False}
    assert o["lanPublish"] == ["Reject", "Approve this content"]
    # resolved: the sunken line, the success chip, the muted title, then "Next decision (n left)" with the arrow-right icon (REQ-26, REQ-57)
    r = o["resolved"]
    assert r["order"] == ["wb-blk-dcd-resolved", "wb-blk-actions wb-blk-dcd-actions"]
    assert r["box"] == ["status", "Effect approved", "pui-chip pui-success pui-soft wb-blk-dcd-chip", "Post the pricing launch on Telegram"]
    assert [(b["text"], b["cls"], b["disabled"]) for b in r["buttons"]] == [("Next decision (1 left)", "pui-btn pui-outline pui-surface", False)]
    assert r["icon"] == "wb-icon wb-icon-arrow-right wb-i16" and r["fields"] == 0 and r["exact"] == 0
    assert o["last"] == {"buttons": [], "actions": False}
    # resolved by another agent: never as the person's answer (REQ-27); Reopen only from the word reopen (REQ-46, EDGE-32)
    assert o["colleague"]["by"] == "answered by agent Ada" and o["colleague"]["avatar"] == ["wb-blk-avatar wb-blk-dcd-av-s", "Ada, working"] and o["colleague"]["buttons"] == []
    d = o["delegation"]
    assert d["by"] == 'decided by Bruno under delegation "weekly posts"' and d["link"] == "#/p/northwind-site/agent/bruno"
    assert [b["text"] for b in d["buttons"]] == ["Reopen"] and d["icon"] == "wb-icon wb-icon-rotate-ccw wb-i16"
    assert o["reopened"] == {"lines": ["Reopened by you. A new question waits for you."], "buttons": ["Next decision (1 left)"]}
    assert o["refused"]["order"] == ["wb-blk-dcd-resolved", "wb-blk-actions wb-blk-dcd-actions", "wb-blk-note pui-soft pui-error"], "the refusal stands under Reopen (the board)"
    assert o["refused"]["notes"] == [["alert", "Task 31 is running: reopen this decision after the run ends."]]
    assert o["peers"] == {"by": "reviewed by peers", "chip": "Review released", "buttons": ["Reopen"]}
    assert o["routed"] == "Request routed"
    # a title holding markup is text; Plain text is a toggle
    assert o["markup"] == {"title": "<img src=x onerror=alert(1)>", "kids": ["text"]}
    assert o["plain"] == {"cls": "pui-btn pui-soft pui-theme wb-blk-dcd-plain", "pressed": "true", "text": "wb-blk-dcd-text is-plain"}
    assert o["phone"] == "wb-blk pui-card wb-blk-drawer wb-blk-dcd is-phone"
    assert o["calls"] == [["copy", "openhora accept-config --project northwind-site"], ["next"], ["reopen", 50], ["plain", False]]


SEND = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
@MODELS@
const out = {};
// an approval reads the hash back from the card's markup; the note goes with Reject only
let c = createDecisionCard(handlers);
c.set(effect());
const note = q(c.el, "input");
note.value = "Too early"; (note.listeners.input || []).forEach((fn) => fn({}));
qa(c.el, ".wb-blk-dcd-actions button")[1].click();
qa(c.el, ".wb-blk-dcd-actions button")[0].click();
// the card's bound hash changed after it was drawn: nothing is sent, the card says it is out of date and asks to be read again
c.el.setAttribute("data-hash", "h-other");
qa(c.el, ".wb-blk-dcd-actions button")[1].click();
out.stale = [q(c.el, ".wb-blk-note").textContent, q(c.el, ".wb-blk-note").attrs.role, q(c.el, "input").value];
// the exact content changed after it was drawn: the same
c = createDecisionCard(handlers);
c.set(effect({ id: 43 }));
q(c.el, ".wb-blk-dcd-exact").textContent = "Something else";
qa(c.el, ".wb-blk-dcd-actions button")[1].click();
// in flight, and once resolved, a press sends nothing
c.set(effect({ id: 43, busy: "approved" }));
qa(c.el, ".wb-blk-dcd-actions button")[0].click();
// a question: Ctrl or Cmd plus Enter sends the typed answer; a failure keeps it; the same decision read again keeps it, another one starts empty
c = createDecisionCard(handlers);
c.set(question());
let area = q(c.el, "textarea");
area.value = "Use the table"; (area.listeners.input || []).forEach((fn) => fn({}));
const keys = (el, k, extra) => (el.listeners.keydown || []).forEach((fn) => fn({ key: k, preventDefault() {}, stopPropagation() {}, ...extra }));
keys(area, "Enter", {});
keys(area, "Enter", { ctrlKey: true });
keys(q(c.el, "textarea"), "Enter", { metaKey: true });
c.set(question({ failure: { text: "Something went wrong and the result is not known. Load the page again to see whether it was taken." } }));
out.kept = q(c.el, "textarea").value;
c.set(question({ id: 45 }));
out.fresh = q(c.el, "textarea").value;
c.set(question({ id: 45, withheld: ["answered"] }));
keys(q(c.el, "textarea"), "Enter", { ctrlKey: true });
// a plan: the ticked "Go ahead" boxes go with its approval
c = createDecisionCard(handlers);
c.set(plan());
const box = q(c.el, ".pui-checkbox");
box.checked = true; (box.listeners.change || []).forEach((fn) => fn({}));
qa(c.el, ".wb-blk-dcd-actions button")[1].click();
// a review: the comment goes with "Send back with a comment"; a verdict; Open
c = createDecisionCard(handlers);
c.set(review());
area = q(c.el, "textarea");
area.value = "Fix the two links"; (area.listeners.input || []).forEach((fn) => fn({}));
qa(c.el, ".wb-blk-dcd-actions button")[0].click();
q(c.el, ".wb-blk-dcd-verdicts button").click();
q(c.el, ".wb-blk-dcd-textlink").click();
// the unrecognised route: Choose a flow asks the screen for the flows; Route sends the chosen flow
c = createDecisionCard(handlers);
c.set(route(false));
qa(c.el, ".wb-blk-dcd-actions button")[1].click();
c.set(route(true));
const select = q(c.el, "select");
select.value = "site-page"; (select.listeners.change || []).forEach((fn) => fn({}));
qa(c.el, ".wb-blk-dcd-actions button")[2].click();
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_press_sends_its_word_with_the_hash_read_from_the_markup(tmp_path):
    o = run_node(tmp_path, SEND.replace("@MODELS@", MODELS))
    assert o["stale"] == ["This card is out of date. Nothing was sent; it was loaded again.", "alert", "Too early"]
    assert o["kept"] == "Use the table" and o["fresh"] == ""
    assert o["calls"] == [
        ["answer", 42, "approved", {"hash": "h-42"}],
        ["answer", 42, "rejected", {"hash": "h-42", "note": "Too early"}],
        ["stale", 42],
        ["stale", 43],
        ["answer", 44, "answered", {"hash": "h-44", "answer": "Use the table"}],
        ["answer", 44, "answered", {"hash": "h-44", "answer": "Use the table"}],
        ["answer", 47, "approved", {"hash": "h-47", "goAhead": ["check-links"]}],
        ["answer", 49, "answered", {"hash": "h-49", "comment": "Fix the two links"}],
        ["verdict", 49, "worked"],
        ["open", "site/pricing.html"],
        ["choose", 48],
        ["answer", 48, "route", {"hash": "h-48", "flow": "site-page"}],
    ]


KEYBOARD = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
@MODELS@
const out = {};
let c = createDecisionCard(handlers);
c.set(effect({ back: "Bruno" }));
q(c.el, ".wb-blk-dcd-back").click();
out.backEsc = key(c.el, "Escape");
c.set(effect());
out.closeEsc = key(c.el, "Escape");
q(c.el, ".wb-blk-icon-sm").click();
out.other = key(c.el, "Enter");
// a cut title takes the focus and its tooltip; Escape hides the tooltip first and goes no further
c = createDecisionCard(handlers);
c.set(effect({ title: "Post the pricing launch on Telegram with the three plans and a link to the comparison table", projectName: "Northwind site" }));
const title = q(c.el, ".wb-blk-dcd-title");
out.whole = { tab: title.attrs.tabindex || null, title: title.attrs.title || null, described: title.attrs["aria-describedby"] || null };
c.measure((node) => node.cls().includes("wb-blk-dcd-title"));
const tip = q(c.el, ".wb-blk-dcd-tiphost .wb-blk-dcd-tip");
out.cut = { tab: title.attrs.tabindex, title: title.attrs.title || null, described: title.attrs["aria-describedby"] === tip.attrs.id, tip: [tip.attrs.role, tip.textContent, tip.hidden, tip.attrs.class] };
(title.listeners.focus || []).forEach((fn) => fn({}));
out.focused = tip.hidden;
out.tipEsc = [key(c.el, "Escape"), tip.hidden];
(title.listeners.mouseenter || []).forEach((fn) => fn({})); out.hover = tip.hidden;
(title.listeners.mouseleave || []).forEach((fn) => fn({})); out.left = tip.hidden;
const proj = q(c.el, ".wb-blk-dcd-proj");
(proj.listeners.mouseenter || []).forEach((fn) => fn({}));
out.wholeProject = { tip: q(c.el, ".wb-blk-dcd-proj-host .wb-blk-dcd-tip").hidden, title: proj.attrs.title, cls: q(c.el, ".wb-blk-dcd-proj-host .wb-blk-dcd-tip").attrs.class };
c.showTip("title", true); out.shown = tip.hidden;
// the focus inside the card when it turns resolved goes to the first button under the resolved line
c = createDecisionCard(handlers);
c.set(effect());
qa(c.el, ".wb-blk-dcd-actions button")[1].focus();
c.set(effect({ resolved: { outcome: "approved", left: 2 } }));
out.after = document.activeElement.textContent;
c.set(effect({ id: 51 }));
document.activeElement = null;
c.set(effect({ id: 51, resolved: { outcome: "approved", left: 2 } }));
out.notInside = document.activeElement;
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_keyboard_escape_the_tooltips_and_the_focus_after_a_resolution(tmp_path):
    o = run_node(tmp_path, KEYBOARD.replace("@MODELS@", MODELS))
    # REQ-29: Esc on a card opened over another panel goes back to it; without an opener it closes the drawer
    assert o["backEsc"] is False and o["closeEsc"] is False and o["other"] is False
    assert o["calls"] == [["back"], ["back"], ["close"], ["close"]]
    assert o["whole"] == {"tab": None, "title": "Post the pricing launch on Telegram with the three plans and a link to the comparison table", "described": None}
    assert o["cut"] == {"tab": "0", "title": None, "described": True, "tip": ["tooltip", "Post the pricing launch on Telegram with the three plans and a link to the comparison table", True, "pui-tooltip wb-blk-dcd-tip"]}
    assert o["focused"] is False, "keyboard focus on a cut title shows its tooltip"
    assert o["tipEsc"] == [True, True], "Escape hides the tooltip and stops there"
    assert o["hover"] is False and o["left"] is True
    assert o["wholeProject"] == {"tip": True, "title": "Northwind site", "cls": "pui-tooltip wb-blk-dcd-tip is-end"}, "a whole project shows no tooltip"
    assert o["shown"] is False
    assert o["after"] == "Next decision (2 left)" and o["notInside"] is None


DROP = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
@MODELS@
const c = createDecisionCard(handlers);
c.set(review());
const zone = () => q(c.el, ".wb-blk-dcd-drop");
const fire = (n, type, ev = {}) => (n.listeners[type] || []).forEach((fn) => fn({ preventDefault() {}, ...ev }));
const look = () => ({ cls: zone().attrs.class, text: q(zone(), ".wb-blk-dcd-drop-t").textContent, invalid: q(c.el, ".wb-blk-dcd-drop-in").attrs["aria-invalid"] || null,
  err: q(c.el, ".wb-blk-dcd-err") ? [q(c.el, ".wb-blk-dcd-err").textContent, q(c.el, ".wb-blk-dcd-err").attrs.role, q(c.el, ".wb-blk-dcd-err").attrs.id === q(c.el, ".wb-blk-dcd-drop-in").attrs["aria-describedby"]] : null });
const out = { idle: look() };
fire(zone(), "dragenter"); out.over = look();
fire(zone(), "dragleave"); out.left = look();
fire(zone(), "drop", { dataTransfer: { files: [{ name: "big.mov", size: 101 }] } }); out.refused = look();
const input = q(c.el, ".wb-blk-dcd-drop-in");
input.files = [{ name: "colours.pdf", size: 100 }];
fire(input, "change"); out.taken = look();
c.set(review({ review: { ...review().review, drop: "over" } })); out.still = look();
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_drop_zone_hands_a_file_over_or_refuses_it(tmp_path):
    o = run_node(tmp_path, DROP.replace("@MODELS@", MODELS))
    assert o["idle"] == {"cls": "wb-blk-dcd-drop", "text": "Drop a file here or click to choose", "invalid": None, "err": None}
    assert o["over"]["cls"] == "wb-blk-dcd-drop is-over" and o["over"]["text"] == "Drop to add"
    assert o["left"] == o["idle"]
    assert o["refused"] == {"cls": "wb-blk-dcd-drop is-refused", "text": "Drop a file here or click to choose", "invalid": "true", "err": ["This file is larger than 26.2 MB.", "alert", True]}
    assert o["taken"] == o["idle"] and o["calls"] == [["file", 49, "colours.pdf"]], "nothing over the limit is kept; a file within it goes to the screen"
    assert o["still"]["cls"] == "wb-blk-dcd-drop is-over"


HANDED = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
@MODELS@
const c = createDecisionCard(handlers);
const statuses = () => qa(c.el, ".wb-blk-dcd-fld").filter((g) => q(g, ".wb-blk-dcd-drop")).flatMap((g) => qa(g, "small")).filter((s) => s.attrs.role === "status").map((s) => s.textContent);
c.set(review({ review: { ...review().review, handed: "Handed over as a.pdf." } }));
const out = { with: statuses() };
c.set(review());
out.without = statuses();
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_drop_zone_draws_the_handed_line_as_a_status(tmp_path):
    o = run_node(tmp_path, HANDED.replace("@MODELS@", MODELS))
    assert o == {"with": ["Handed over as a.pdf."], "without": []}, o


# --- the gallery ---------------------------------------------------------------------------------------------------------------

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-15"]);
const section = main.querySelector("#ub-15");
const out = { title: section.children[0].textContent, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => ({
    state: cell.attrs["data-state"], caption: cell.querySelector("figcaption").textContent,
    cards: cell.querySelectorAll(".wb-blk-dcd").length, alone: Boolean(cell.querySelector(".wb-gal-dcd-alone")),
    focus: cell.querySelectorAll(".is-focus").map((n) => n.attrs.class.split(" ")[0]), tip: cell.querySelectorAll(".wb-blk-dcd-tip").filter((t) => !t.hidden).map((t) => t.textContent),
    text: cell.querySelector(".wb-blk").textContent, href: cell.querySelectorAll("a").map((a) => a.attrs.href),
  }));
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_gallery_draws_every_state_of_the_boards(tmp_path):
    assert [s for s in EXPECTED_STATES if s.startswith("ub-15/")] == STATES
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["title"] == "UB-15 · Decision card"
    for mode in ("wb-gal-dark", "wb-gal-light"):
        cells = {c["state"]: c for c in o["cells"][mode]}
        assert list(cells) == STATES
        for state in STATES[:17] + ["ub-15/drop-over", "ub-15/drop-refused"]:
            assert cells[state]["alone"] and cells[state]["cards"] == 0, state
        for state in [s for s in STATES[17:] if s not in ("ub-15/drop-over", "ub-15/drop-refused")]:
            assert cells[state]["cards"] == 1, state
        assert all(h.startswith("#") for c in cells.values() for h in c["href"])
        assert "Approve this content" in cells["ub-15/effect"]["text"] and "Approve this plan" in cells["ub-15/plan"]["text"]
        assert cells["ub-15/head-long-project"]["tip"] == ["Northwind regional marketing site for the spring launch"]
        assert cells["ub-15/long-title"]["tip"] == ["Post the pricing launch on Telegram with the three plans and a link to the comparison table"]
        assert cells["ub-15/exact-focus"]["focus"] == ["wb-blk-block"] and cells["ub-15/answer-focus"]["focus"] == ["pui-input"]
        assert cells["ub-15/actions-focus"]["focus"] == ["pui-btn"] and cells["ub-15/resolved-part"]["focus"] == ["pui-btn"]
        assert "Approving..." in cells["ub-15/in-flight"]["text"] and "Working..." in cells["ub-15/in-flight"]["text"]
        assert "Drop to add" in cells["ub-15/drop-over"]["text"] and "This file is larger than 26.2 MB." in cells["ub-15/drop-refused"]["text"]
        assert "This card is out of date. Nothing was sent; it was loaded again." in cells["ub-15/error-stale"]["text"]
        assert "Reopened by you. A new question waits for you." in cells["ub-15/reopened"]["text"]
        assert "fictional-hash" not in "".join(c["text"] for c in cells.values()), "no hash is drawn"


# --- the review's findings (group D) -------------------------------------------------------------------------------------------

REVIEW = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
@MODELS@
const out = {};
const press = (c, i) => qa(c.el, ".wb-blk-dcd-actions button")[i].click();
// the same decision read again with another hash and another exact content: the drawn content and its hash stay, and the next click is refused
let c = createDecisionCard(handlers);
c.set(effect());
c.set(effect({ hash: "h-42b", effect: { variant: "publish", text: "Telegram · Northwind channel\nThe launch moved to Friday." } }));
out.held = [c.el.attrs["data-hash"], q(c.el, ".wb-blk-dcd-exact").textContent.includes("three plans")];
press(c, 1);
out.refused = [c.el.attrs["data-hash"], q(c.el, ".wb-blk-dcd-exact").textContent.includes("Friday"), q(c.el, ".wb-blk-note").textContent];
// the screen reads it again (as onStale asks): the line stays with the content read again; the next click sends the hash now drawn
c.set(effect({ hash: "h-42b", effect: { variant: "publish", text: "Telegram · Northwind channel\nThe launch moved to Friday." } }));
out.reread = q(c.el, ".wb-blk-note") ? q(c.el, ".wb-blk-note").textContent : null;
press(c, 1);
// only the hash changed, the same: refused
c = createDecisionCard(handlers);
c.set(question());
c.set(question({ hash: "h-44b" }));
press(c, 0);
out.question = c.el.attrs["data-hash"];
// another decision is drawn at once
c.set(question({ id: 46, hash: "h-46" }));
out.other = c.el.attrs["data-hash"];
// an opened disclosure stays open through a redraw; another decision starts closed
c = createDecisionCard(handlers);
c.set(route(false));
let disc = q(c.el, "details");
disc.open = true; (disc.listeners.toggle || []).forEach((fn) => fn({}));
c.set(route(false));
out.open = q(c.el, "details") !== disc && q(c.el, "details").open;
c.set({ ...route(false), id: 52 });
out.closed = q(c.el, "details").open;
// a failure drawn again by a redraw is not announced again; a new one is
c = createDecisionCard(handlers);
const fail = { text: "Something went wrong and the result is not known. Load the page again to see whether it was taken." };
c.set(question({ failure: fail }));
const roles = [q(c.el, ".wb-blk-note").attrs.role || null];
c.set(question({ failure: fail }));
roles.push(q(c.el, ".wb-blk-note").attrs.role || null);
c.set(question({ failure: { text: "Not sent: the decision is no longer waiting." } }));
roles.push(q(c.el, ".wb-blk-note").attrs.role || null);
c.set(question());
c.set(question({ failure: fail }));
roles.push(q(c.el, ".wb-blk-note").attrs.role || null);
out.roles = roles;
// dragging onto the drop zone's own icon or words keeps "Drop to add"; leaving the zone resets it
c = createDecisionCard(handlers);
c.set(review());
const zone = q(c.el, ".wb-blk-dcd-drop");
const fire = (type, ev = {}) => (zone.listeners[type] || []).forEach((fn) => fn({ preventDefault() {}, ...ev }));
fire("dragenter");
fire("dragleave", { relatedTarget: q(zone, ".wb-blk-dcd-drop-t") });
out.child = [zone.attrs.class, q(zone, ".wb-blk-dcd-drop-t").textContent];
fire("dragleave", { relatedTarget: null });
out.left = zone.attrs.class;
// the unrecognised route: a failure of "Cancel the request" stands above Cancel's row; one of "Route with this flow" above the Route row
const routeFail = { text: "Not sent: the request is no longer waiting." };
const order = (el) => q(el, ".wb-blk-dcd-body").children.map((n) => (n.attrs.class || "").split(" ")[0]);
c = createDecisionCard(handlers);
c.set(route(true));
press(c, 0);
c.set({ ...route(true), failure: routeFail });
out.cancelFail = order(c.el);
c.set({ ...route(true), failure: { ...routeFail, word: "route" } });
out.routeFail = order(c.el);
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_findings_of_the_review_out_of_date_disclosures_alerts_drop_and_failures(tmp_path):
    o = run_node(tmp_path, REVIEW.replace("@MODELS@", MODELS))
    # the card is never redrawn under the person with other content: the click checks the drawn hash against the later read and refuses
    assert o["held"] == ["h-42", True]
    assert o["refused"] == ["h-42b", True, "This card is out of date. Nothing was sent; it was loaded again."]
    assert o["reread"] == "This card is out of date. Nothing was sent; it was loaded again.", "the line stays over the card read again"
    assert o["question"] == "h-44b" and o["other"] == "h-46"
    assert o["calls"] == [["stale", 42], ["answer", 42, "approved", {"hash": "h-42b"}], ["stale", 44], ["answer", 48, "cancel-request", {"hash": "h-48"}]], \
        "no click sent a hash the card no longer matched"
    assert o["open"] is True and o["closed"] is False, "an opened disclosure stays open through a redraw of the same decision"
    assert o["roles"] == ["alert", None, "alert", "alert"], "the same failure drawn again is not announced again"
    assert o["child"] == ["wb-blk-dcd-drop is-over", "Drop to add"] and o["left"] == "wb-blk-dcd-drop"
    assert o["cancelFail"] == ["wb-blk-dcd-title-row", "wb-blk-dcd-text", "wb-blk-dcd-disc", "wb-blk-note", "wb-blk-actions", "pui-field-group", "wb-blk-actions"]
    assert o["routeFail"] == ["wb-blk-dcd-title-row", "wb-blk-dcd-text", "wb-blk-dcd-disc", "wb-blk-actions", "pui-field-group", "wb-blk-note", "wb-blk-actions"]


# --- what a delivery shows on this computer's own page, the bodies as Markdown, and Escape over a typed field (review SEC-2, DEL-1, DEL-2, B2) ------------

LOCAL = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
@MODELS@
const DOC = "Platform: instagram\n1 pictures need a credit; the credit text is on this computer's page\nDelivery document sha256 " + "c".repeat(64);
const deliver = (c = {}) => effect({ title: "Deliver the video", effect: { variant: "deliver", text: DOC,
  credits: ["Media provided by shelf (https://shelf.example/terms)", '"A shop" by Bram Hollow, CC BY 4.0', "Source page: https://pages.example/g/1"],
  sounds: ["Music: calm-loop, own, licence: mine, sha256 aaaaaaaaaaaa"], soundsSha256: "e".repeat(64),
  scan: ['Text read by the computer, not checked: "<b>Pharmacy</b>" at 0:03', "QR code with a link to kiosk.example, at 0:03"] }, ...c });
const lists = (el) => qa(el, "ul.wb-blk-dcd-rows").map((u) => [u.attrs["aria-label"], qa(u, "li").map((n) => n.textContent)]);
const out = {};
let c = createDecisionCard(handlers);
c.set(deliver());
out.home = { lists: lists(c.el), foot: q(c.el, ".wb-blk-dcd-rows-foot").textContent, bold: qa(c.el, "b").length, exact: q(c.el, ".wb-blk-dcd-exact").textContent,
  labels: qa(c.el, ".wb-blk-dcd-sec").map((n) => n.children[0].textContent) };
// the approval still covers the delivery document alone, with the hash bound in the markup
qa(c.el, ".wb-blk-dcd-actions button")[1].click();
c = createDecisionCard(handlers);
c.set(deliver({ lan: true }));
out.lan = { lists: lists(c.el).length, text: c.el.textContent.includes("Pharmacy") };
c = createDecisionCard(handlers);
c.set(effect({ effect: { variant: "publish", text: PUBLISH, credits: ["x"], scan: ["y"] } }));
out.publish = lists(c.el).length;
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_delivery_draws_the_credits_the_sounds_and_the_scan_as_text_on_this_computers_page_only(tmp_path):
    o = run_node(tmp_path, LOCAL.replace("@MODELS@", MODELS))
    assert o["home"]["lists"] == [
        ["The credits of the pictures", ["Media provided by shelf (https://shelf.example/terms)", '"A shop" by Bram Hollow, CC BY 4.0', "Source page: https://pages.example/g/1"]],
        ["The sounds and their licences", ["Music: calm-loop, own, licence: mine, sha256 aaaaaaaaaaaa"]],
        ["What the computer read in the finished video", ['Text read by the computer, not checked: "<b>Pharmacy</b>" at 0:03', "QR code with a link to kiosk.example, at 0:03"]],
    ]
    assert o["home"]["foot"] == "sha256 of these rows: " + "e" * 64
    assert o["home"]["bold"] == 0, "a line read from a library or the finished video is text, never markup"
    assert o["home"]["labels"] == ["The delivery: what your approval covers", "Credit to put in the caption (text from the library, not checked by the platform)",
                                   "The sounds in the video and their licences, as you stated them", "Read by the computer in the finished video, not checked"]
    assert o["home"]["exact"].startswith("Platform: instagram") and "Bram Hollow" not in o["home"]["exact"], "the delivery document's own block holds none of the lines"
    assert o["calls"] == [["answer", 42, "approved", {"hash": "h-42"}]], "the lines change nothing of what the approval sends"
    assert o["lan"] == {"lists": 0, "text": False}, "over the local network none of them is drawn"
    assert o["publish"] == 0, "a publish has no such lines"


MARKDOWN = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
import { renderMarkdown } from "@JS@/markdown.js";
@MODELS@
const md = { ...handlers, markdown: renderMarkdown };
const BODY = "Which audience?\n\nIntro **bold**\n\n1. Teachers\n2. Parents\n\n<img src=x onerror=alert(1)> [x](javascript:alert(1))";
const acceptance = (c = {}) => question({ id: 45, kind: "acceptance", actions: ["accepted", "rejected"], ...c });
const bad = (el) => [...el.walk()].filter((n) => ["IMG", "SCRIPT", "IFRAME"].includes(n.tagName) || n.tagName === "A" && /javascript/.test(n.attrs.href || "")).length;
const shape = (el) => ({ strong: qa(el, ".wb-blk-dcd-md strong").map((n) => n.textContent), items: qa(el, ".wb-blk-dcd-md li").map((n) => n.textContent), bad: bad(el),
  raw: el.textContent.includes("<img src=x onerror=alert(1)>"), title: q(el, "h3").textContent });
const out = {};
for (const [name, make] of [["question", question], ["acceptance", acceptance], ["review", review]]) {
  const c = createDecisionCard(md);
  c.set(make({ text: BODY, title: "**Title** stays text" }));
  out[name] = shape(c.el);
}
let c = createDecisionCard(md);
c.set(question({ text: BODY, plain: true }));
out.plain = { text: q(c.el, ".wb-blk-dcd-text.is-plain").textContent, strong: qa(c.el, "strong").length, pressed: q(c.el, ".wb-blk-dcd-plain").attrs["aria-pressed"] };
c = createDecisionCard(handlers);
c.set(question({ text: BODY }));
out.bare = { text: q(c.el, "p.wb-blk-dcd-text").textContent, strong: qa(c.el, "strong").length };
c = createDecisionCard(md);
c.set(effect({ effect: { variant: "publish", text: "Publish **this** exactly.\n- not a list" } }));
out.effect = { strong: qa(c.el, "strong").length, items: qa(c.el, "li").length, exact: q(c.el, ".wb-blk-dcd-exact").textContent };
c = createDecisionCard(md);
c.set({ ...route(false), route: { ...route(false).route, reply: "Request #14 asks for **a page**." } });
out.route = { strong: qa(c.el, ".wb-blk-dcd-disc strong").map((n) => n.textContent), label: q(c.el, ".wb-blk-dcd-disc .wb-md").attrs["aria-label"], toggle: qa(c.el, ".wb-blk-dcd-plain").length };
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_question_an_acceptance_and_a_review_body_render_as_markdown_and_the_exact_content_stays_plain(tmp_path):
    o = run_node(tmp_path, MARKDOWN.replace("@MODELS@", MODELS))
    for kind in ("question", "acceptance", "review"):
        assert o[kind] == {"strong": ["bold"], "items": ["Teachers", "Parents"], "bad": 0, "raw": True, "title": "**Title** stays text"}, kind
    body = "Which audience?\n\nIntro **bold**\n\n1. Teachers\n2. Parents\n\n<img src=x onerror=alert(1)> [x](javascript:alert(1))"
    assert o["plain"] == {"text": body, "strong": 0, "pressed": "true"}, "Plain text shows the body exactly as it came"
    assert o["bare"] == {"text": body, "strong": 0}, "with no renderer the body is its text, line breaks and all"
    assert o["effect"] == {"strong": 0, "items": 0, "exact": "Publish **this** exactly.\n- not a list"}, "what will be sent is never rendered"
    assert o["route"] == {"strong": ["a page"], "label": "The planning agent's reply", "toggle": 1}, "the planning agent's reply is rendered too"


ESCAPE_TYPED = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
@MODELS@
const typeIn = (node, value) => { node.value = value; (node.listeners.input || []).forEach((fn) => fn({ target: node })); };
const esc = (c, target) => { let prevented = false; (c.el.listeners.keydown || []).forEach((fn) => fn({ key: "Escape", target, preventDefault() { prevented = true; }, stopPropagation() {} })); return prevented; };
const out = {};
let c = createDecisionCard(handlers);
c.set(question());
const area = q(c.el, "textarea");
typeIn(area, "Use the table");
out.answer = [esc(c, area), calls.length, area.value];
typeIn(area, "");
out.emptied = [esc(c, area), calls.slice()];
calls.length = 0;
c = createDecisionCard(handlers);
c.set(effect({ back: "Bruno" }));
const note = q(c.el, "input");
typeIn(note, "Too early");
out.note = [esc(c, note), calls.length];
out.outside = [esc(c, q(c.el, ".wb-blk-dcd-back")), calls.slice()];
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_field_of_the_card_that_holds_typed_text_keeps_escape(tmp_path):
    o = run_node(tmp_path, ESCAPE_TYPED.replace("@MODELS@", MODELS))
    assert o["answer"] == [False, 0, "Use the table"], "Escape in a typed answer neither closes the card nor takes the press: the draft stays"
    assert o["emptied"] == [True, [["close"]]], "an empty field lets Escape through: the card closes and takes the press"
    assert o["note"] == [False, 0], "a typed note keeps Escape too"
    assert o["outside"] == [True, [["back"]]], "Escape anywhere else goes back to the opener"


# --- a plan that will stop, the card's place, a new refusal, the narrow table (LIVE-FIX, issue 1298) ---------------------------------------------

STOPS = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
@MODELS@
const withMissing = (c = {}) => plan({ plan: { ...plan().plan, missing: [{ task: "Write the caption", file: "profile.md" }], cycles: false, ...c } });
const draw = (model) => { const c = createDecisionCard(handlers); c.set(model); return c.el; };
const seen = (el) => {
  const order = [...el.walk()];
  const note = q(el, ".wb-blk-dcd-stops");
  return note ? { role: note.attrs.role, cls: note.attrs.class, text: note.textContent, before: order.indexOf(note) < order.indexOf(q(el, "[data-word]")),
    afterTable: order.indexOf(note) > order.indexOf(q(el, ".wb-blk-dcd-tbox")), approve: q(el, '[data-word="approved"]').disabled,
    above: q(el, ".wb-blk-dcd-body").children.map((n) => n.attrs.class).indexOf(note.attrs.class) === q(el, ".wb-blk-dcd-body").children.map((n) => n.attrs.class).indexOf("pui-field-group wb-blk-dcd-fld") - 1 } : null;
};
console.log(JSON.stringify({ stops: seen(draw(withMissing())), cycles: seen(draw(plan({ plan: { ...plan().plan, missing: [], cycles: true } }))),
  ordinary: seen(draw(plan({ plan: { ...plan().plan, missing: [], cycles: false } }))),
  hidden: draw(withMissing({ missing: [{ task: "Write\u200b it", file: "a.md" }] })).textContent.includes("cannot be seen"),
  request: (() => { const el = draw(plan({ request: "For request #8: A caption for a rainy day" })); const line = q(el, ".wb-blk-dcd-request"); return [line.textContent, line.attrs.title, el.attrs["aria-label"]]; })(),
  noRequest: Boolean(q(draw(plan()), ".wb-blk-dcd-request")) }));
"""


@needs_node
def test_a_plan_that_will_stop_says_so_above_the_buttons(tmp_path):
    o = run_node(tmp_path, STOPS.replace("@MODELS@", MODELS))
    assert o["stops"] == {"role": "note", "cls": "wb-blk-note pui-soft pui-warn wb-blk-dcd-stops",
                          "text": "If you approve this plan as it is, it stops before the end. A file it needs does not exist yet:Write the caption: profile.md",
                          "before": True, "afterTable": True, "approve": False, "above": True}
    assert o["cycles"]["text"] == "Some tasks wait for each other, so their order was left open."
    assert o["ordinary"] is None
    assert o["hidden"] is True, "a task's title in the note takes the sentence of the characters nobody can see"
    assert o["request"] == ["For request #8: A caption for a rainy day", "For request #8: A caption for a rainy day", "Plan from Reception, Northwind site"]
    assert o["noRequest"] is False


PLACE = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
@MODELS@
const out = {};
const c = createDecisionCard(handlers);
c.set(plan());
const body = () => q(c.el, ".wb-blk-dcd-body");
const first = body();
first.scrollTop = 155;
c.set(plan({ age: "26 min" }));
out.same = [body() === first, body().scrollTop, q(c.el, ".wb-blk-dcd-age").textContent];
c.set(plan({ id: 52 }));
out.other = [body() === first, body().scrollTop];
out.hash = [c.el.attrs["data-hash"], (() => { q(c.el, '[data-word="approved"]').click(); return calls.at(-1)[3].hash; })()];
c.set(plan({ id: 52, hash: "h-52" }));
out.later = c.el.attrs["data-hash"];
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_redraw_of_the_same_decision_keeps_its_place_and_another_starts_at_the_top(tmp_path):
    o = run_node(tmp_path, PLACE.replace("@MODELS@", MODELS))
    assert o["same"] == [True, 155, "26 min"], "the scrolling element stays, and so does where the person is in it"
    assert o["other"] == [True, 0]


@needs_node
def test_the_hash_in_the_markup_is_still_the_drawn_one_after_a_redraw(tmp_path):
    o = run_node(tmp_path, PLACE.replace("@MODELS@", MODELS))
    assert o["hash"] == ["h-47", "h-47"] and o["later"] == "h-47", "a changed decision read again is not drawn over what is being read, nor its hash (REQ-20)"


VIEW = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
@MODELS@
const cls = (n) => (n.attrs && n.attrs.class) || "";
globalThis.getComputedStyle = (n) => ({ overflowY: cls(n).includes("wb-blk-dcd-body") ? "auto" : "visible" });
Object.assign(FakeNode.prototype, {
  getBoundingClientRect() { return cls(this).includes("pui-error") ? { left: 0, top: 920, bottom: 960 } : { left: 0, top: 100, bottom: 900 }; },
});
const c = createDecisionCard(handlers);
c.set(plan());
const body = q(c.el, ".wb-blk-dcd-body");
body.scrollHeight = 1400; body.clientHeight = 800; body.scrollTop = 0;
const refused = { text: "the plan changed: nothing was approved", word: "approved" };
c.set(plan({ failure: refused }));
const first = body.scrollTop;
body.scrollTop = 0;
c.set(plan({ failure: refused, age: "26 min" }));
const again = body.scrollTop;
c.set(plan({ busy: "approved" }));
c.set(plan({ failure: refused }));
console.log(JSON.stringify({ first, again, anew: body.scrollTop }));
"""


@needs_node
def test_a_new_refusal_is_brought_into_view_once(tmp_path):
    o = run_node(tmp_path, VIEW.replace("@MODELS@", MODELS).replace('import "@FAKE@";', 'import { FakeNode } from "@FAKE@";'))
    assert o == {"first": 68, "again": 0, "anew": 68}


def test_the_plans_table_stacks_in_a_narrow_card_and_hides_no_column():
    section = strip_comments(ub15_section())
    assert rule(".wb-blk-dcd-tbox")["container-type"] == "inline-size"
    narrow = [ln for ln in section.splitlines() if ln.startswith("@container (width <= 560px)")]
    assert any(".wb-blk-dcd-table tr { display: flex;" in ln for ln in narrow), "each row is a block in a narrow card"
    assert any("content: attr(data-label)" in ln for ln in narrow), "with the column's name before its value"
    assert not any("display: none" in ln for ln in narrow), "no column is hidden"
    assert rule(".wb-blk-dcd-tbox")["flex"] == "none", "the card's body scrolls, never a short box of rows inside it"


@needs_node
def test_the_plans_cells_carry_their_column_and_the_table_keeps_its_roles(tmp_path):
    o = run_node(tmp_path, KINDS_TABLE.replace("@MODELS@", MODELS))
    from_columns = ["#", "Task", "Skill", "Agent", "After", "Milestone", "Web"]
    assert o["labels"] == [from_columns, from_columns]
    assert o["roles"] == ["table", ["rowgroup", "rowgroup"], ["row", "row", "row"], ["columnheader"] * 7, ["cell"] * 14]


KINDS_TABLE = r"""
import "@FAKE@";
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
@MODELS@
const c = createDecisionCard(handlers); c.set(plan());
const t = q(c.el, ".wb-blk-dcd-table");
console.log(JSON.stringify({ labels: qa(t, "tbody tr").map((tr) => tr.children.map((td) => td.attrs["data-label"])),
  roles: [t.attrs.role, [q(t, "thead"), q(t, "tbody")].map((n) => n.attrs.role), qa(t, "tr").map((n) => n.attrs.role), qa(t, "th").map((n) => n.attrs.role), qa(t, "td").map((n) => n.attrs.role)] }));
"""
