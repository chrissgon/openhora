"""The wiring of the browser tests of the website (.github/workflows/site.yml): they run when a page changes and every day, on pinned
versions, and a red one turns the job red. Offline: the workflow is read as text; the last step is run with a stand-in for `uv`."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "site.yml"
TESTS = "site/tests/website.test.mjs"
RUN = re.compile(r'^          uv run --with nodejs-wheel==24(?:\.\d+){2} node --test %s$' % re.escape(TESTS), re.M)
INSTALL = re.compile(r"^        run: uv run --with playwright==\d+(?:\.\d+){2} playwright install --with-deps --no-shell chromium$", re.M)
CONDITION = "github.event_name != 'pull_request' || !github.event.pull_request.draft"


def problems(text):
    """What could keep a red test of the site from being seen, in a text of the workflow."""
    text = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#")) + "\n"
    head, _, jobs = text.partition("\njobs:\n")
    found = []
    if not RUN.search(jobs):
        found.append("the tests do not run whole, on a pinned Node")
    if not INSTALL.search(jobs):
        found.append("the browser is not pinned")
    if re.search(r"continue-on-error|\|\|\s*(true|:)|set \+e", jobs):
        found.append("a failure can be hidden")
    if re.findall(r"^ +if: (.*)$", jobs, re.M) != [CONDITION]:
        found.append("a condition other than the one of a draft")
    if not re.search(r'^    - cron: "\d+ \d+ \* \* \*"', head, re.M):
        found.append("it does not run every day")
    if not all('      - "%s"\n' % path in head for path in ("site/**", "interface/**", "scripts/build_demo.py", ".github/workflows/site.yml")):
        found.append("a pull request that changes what the tests read does not start it")
    if "ready_for_review" not in head:
        found.append("a draft marked ready does not start it")
    if not re.search(r"^permissions:\n  contents: read$", head, re.M) or re.search(r": write\b|secrets\.", text):
        found.append("it can write or reads a secret")
    return found


def test_the_browser_tests_of_the_site_run_and_a_red_one_is_seen():
    assert problems(WORKFLOW.read_text(encoding="utf-8")) == []


def test_vacuity_a_workflow_that_would_hide_a_red_is_caught():
    text = WORKFLOW.read_text(encoding="utf-8")
    for old, new in (("nodejs-wheel==24.", "nodejs-wheel>=24."), ("playwright==", "playwright>="), ("node --test " + TESTS, "node --test " + TESTS + " || true"),
                     ("node --test", "node --test --test-name-pattern=home"), ("        shell: bash\n", "        shell: bash\n        continue-on-error: true\n"),
                     ("!github.event.pull_request.draft", "false"), ("  schedule:\n    - cron", "  x-schedule:\n    - at"), ('      - "site/**"\n', ""),
                     (", ready_for_review", ""), ("contents: read", "contents: write")):
        planted = text.replace(old, new, 1)
        assert planted != text, old
        assert problems(planted), old


def test_the_last_step_gives_the_tests_the_installed_browser_and_ends_with_their_exit_code(tmp_path):
    chrome = tmp_path / "browsers" / "chromium-1" / "chrome-linux64" / "chrome"
    chrome.parent.mkdir(parents=True)
    chrome.touch()
    uv = tmp_path / "uv"
    uv.write_text('#!/bin/sh\necho "$CHROMIUM"\nexit 7\n')
    uv.chmod(0o755)
    script = "\n".join(line[10:] for line in WORKFLOW.read_text(encoding="utf-8").split("      - name: The tests of the site\n", 1)[1].split("run: |\n", 1)[1].splitlines())
    done = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", script], capture_output=True, text=True, timeout=60,
                          env={"PATH": "%s:%s" % (tmp_path, os.environ["PATH"]), "PLAYWRIGHT_BROWSERS_PATH": str(tmp_path / "browsers")})
    assert (done.returncode, done.stdout) == (7, "%s\n" % chrome)
