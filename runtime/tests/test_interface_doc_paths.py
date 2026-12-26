"""The documents that describe the page name what the page has (DEL-3 of the review, and the demo rows the MOCK package left behind): the interface
README's table of the demo mode names files that exist (the world, its words and its fixtures moved from demo/ to js/mocks/), the lists of the page's
controls that ask `can` (the header of js/permissions.js and its row in docs/architecture/platform/messaging.md) name files that exist and import that
module, and the contract of the runtime no longer describes controls of the deleted page (the request form with its `after` and its language select,
the New request form's parameter fields, "Save this plan as a flow" under a plan's resolved line) while the page has none of them. Offline: the files'
text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_doc_paths.py
"""
from __future__ import annotations

import re
from pathlib import Path

from test_interface_blocks import INTERFACE

REPO = INTERFACE.parent
JS = INTERFACE / "js"


def _resolve(tokens: list[str], base) -> list[tuple[str, list]]:
    """Each backticked name with the files it names: a name with a folder sets the folder, a bare name is in the last folder named; `<x>` is any."""
    folder, out = "", []
    for token in tokens:
        if "/" in token.rstrip("/"):
            folder = token.rstrip("/").rsplit("/", 1)[0]
            path = token
        else:
            path = f"{folder}/{token}" if folder else token
        out.append((token, list(base.glob(re.sub(r"<[^>]+>", "*", path.rstrip("/"))))))
    return out


def test_the_readmes_demo_table_names_files_that_exist():
    text = (INTERFACE / "README.md").read_text(encoding="utf-8")
    section = text.split("## The demo mode", 1)[1].split("\n## ", 1)[0]
    rows = [ln for ln in section.splitlines() if ln.startswith("| `")]
    assert len(rows) >= 8, "the demo mode's table has its rows"
    missing = []
    for row in rows:
        cell = row.split(" | ", 1)[0]
        for token, found in _resolve(re.findall(r"`([^`]+)`", cell), INTERFACE):
            if not found:
                missing.append(token)
    assert not missing, f"the README's demo table names files that are not in interface/: {missing}"
    assert "`js/mocks/world.js`" in section and "`js/mocks/fixtures/`" in section, "the world and its fixtures are named where MOCK moved them"


def test_the_lists_of_the_pages_permission_checks_name_files_that_import_permissions_js():
    header = (JS / "permissions.js").read_text(encoding="utf-8").split("export const OPS", 1)[0]
    listed = header.split("controls on the page that ask `can` first", 1)[1].split("A test ties", 1)[0]
    from_header = re.findall(r"[a-z][a-z0-9/-]*\.js", listed)
    row = next(ln for ln in (REPO / "docs" / "architecture" / "platform" / "messaging.md").read_text(encoding="utf-8").splitlines()
               if ln.startswith("| `interface/js/permissions.js`"))
    from_row = [t[len("js/"):] if t.startswith("js/") else t for t in re.findall(r"`([^`]+\.js)`", row.split("the controls of the page", 1)[1].split(" | ", 1)[0])]
    for name, tokens in (("permissions.js", from_header), ("messaging.md", from_row)):
        assert tokens, f"{name} lists the page's files that check the policy"
        for token, found in _resolve(tokens, JS):
            assert len(found) == 1, f"{name} names {token}, which is not a file of interface/js"
            assert "permissions.js\"" in found[0].read_text(encoding="utf-8"), f"{name} names {token}, which does not import permissions.js"


# what the contract said of the deleted page's controls (DEL-3); the new page draws none of them
STALE = (
    "the page's request form",
    "language select on the request form",
    "the page's New request form",
    "The page shows the control under the resolved line",
)


def test_the_runtime_contract_describes_no_control_the_page_does_not_have():
    contract = (REPO / "contracts" / "runtime.md").read_text(encoding="utf-8")
    for phrase in STALE:
        assert phrase not in contract, f"contracts/runtime.md still describes a control of the deleted page: {phrase!r}"
    app = "\n".join(p.read_text(encoding="utf-8") for p in (JS / "app").rglob("*.js"))
    # the contract says the page sends no request of its own and saves no flow: when a control comes back, the contract says so again
    assert "api.request(" not in app and ".request(p" not in app, "the page sends a request with a form again: describe it in contracts/runtime.md"
    assert "flowSave" not in app, "the page saves a plan as a flow again: describe the control in contracts/runtime.md"
    assert "The page draws no request form" in contract and "The page draws no control for it" in contract


def test_the_settings_page_does_not_say_the_page_shows_example_data():
    text = (Path(__file__).resolve().parents[2] / "docs" / "project-settings.md").read_text(encoding="utf-8")
    assert "example data" not in text
    assert "**The platform's page shows your project. For most of the settings below it can only show what is set, or nothing.**" in text
