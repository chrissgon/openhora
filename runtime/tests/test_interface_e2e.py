"""End-to-end tests of the page: the real `interface/` in a headless Chromium, through the real local service on a real socket, over the
real operations layer, with pretend runs behind it (the stand-in adapter of standin_tree.py and the stand-in router of test_chat.py: a
shell script answers every run). No model, no container, no network: the browser is told that every host but 127.0.0.1 does not exist.

What is walked: the person passes the entry gate with the token, opens a project, asks the planning agent for something, follows the
request, approves its plan (the request the page sends is read: it carries that plan's hash), answers the question a run asked, and
reviews and releases what the run returned; in another test the person rejects the plan. A click is a mouse press, refused while another
element covers the control; typed text is inserted into the focused field, with no key pressed. Each step is checked on the page and, where it matters, in the store and in the project's files.

A machine with no Chromium skips them (`WB_E2E_CHROMIUM` names one); in GitHub Actions, or with `WB_E2E_REQUIRED=1`, a missing browser fails.

Run: .venv/bin/python -m pytest runtime/tests/test_interface_e2e.py
"""
from __future__ import annotations

import json
import time

import pytest

import page_browser_kit as bk
import standin_tree as st
from test_chat import tree  # noqa: F401  (the stand-in project of the conversation tests, with the planning agent and a router that picks the demo flow)

ops = st.load("ops")
INTERFACE = st.REPO / "interface"      # the folder the page is served from: naming it here makes a change to a file of it select these tests

ASK = "Tell me which market to go after first."
TITLE_OF_THE_PLAN = "Plan: demo (2 tasks)"


def sign_in(page, token: str) -> None:
    """The entry gate, as a person passes it: the token is pasted into the field and Continue is pressed. The page must then keep the token
    in the tab's sessionStorage and write nothing to localStorage."""
    __tracebackhide__ = True      # the token is not printed with a failure
    page.wait_for("document.body.innerText.includes('Access token')", what="the entry gate")
    # the gate draws its field again when the token command arrives, and what was typed before is lost: type once the command is shown
    page.wait_for("document.body.innerText.includes('wb-e2e-token-')", what="the token command on the gate")      # the folder of live_service's file
    page.type_into("input", token)
    page.click_text("Continue")
    page.wait_for("!document.body.innerText.includes('Access token') && !!document.querySelector('.wb-blk-ll-project')", what="the city after the gate")
    kept = page.evaluate("sessionStorage.getItem('openhora.token')") == token
    assert kept, "the page does not keep the pasted token in sessionStorage"
    nothing_stored = page.evaluate("JSON.stringify(localStorage)") == "{}"
    assert nothing_stored, "the page wrote to localStorage at the entry gate"


@pytest.fixture
def served(tree):  # noqa: F811
    """(page, project path, tree) on the real service of the stand-in project, the dispatch loop asking every second."""
    bk.require_browser()
    path = str(tree["project"])
    with bk.live_service(ops, path, dispatch_every=1) as (url, token):
        browser = bk.Browser()
        try:
            page = browser.page()
            page.goto(url + "/")
            sign_in(page, token)
            yield page, path, tree
        finally:
            browser.close()


def open_project(page) -> None:
    """From the city to the planning agent's chat by the list of places: the project's row, then Reception's row, then the Chat tab."""
    page.click("button.wb-blk-ll-project")
    page.click_text("Reception\nidle", selector="button.wb-blk-inset-focus")
    page.wait_for("location.hash.startsWith('#/p/') && location.hash.endsWith('/agent/planning')", what="the planning agent's drawer")
    page.click_text("Chat")


def say(page, text: str) -> None:
    page.type_into("textarea[aria-label='Message to planning']", text)
    page.click("button[aria-label='Send']")


def settled(seconds: float = bk.WAIT) -> None:
    """Wait until the dispatcher has taken in every run it started: the stand-in's run ends inside the start, and an answer that makes the
    task ready before that round counts the ended run as one that could not start (held for two minutes). A person is slower than a round;
    a script is not."""
    runs = st.load("ops_runs")
    end = time.monotonic() + seconds
    while runs.SPAWNED and time.monotonic() < end:
        time.sleep(0.05)
    assert not runs.SPAWNED, "the dispatcher did not take in the run that ended"


def on_the_card(page, path: str, expression: str, what: str) -> None:
    """Wait for something on the review's card; a failure also prints the whole text of the page and the state of the request."""
    try:
        page.wait_for(expression, what=what)
    except AssertionError as error:
        seen = ops.status(path)
        state = [ops.task(path, request["id"]) for request in seen["requests"]]
        raise AssertionError(f"{error}\n--- the page's whole text:\n{page.text()}\n--- the open decisions:\n{json.dumps(seen['pending'], default=str)}"
                             f"\n--- the request:\n{json.dumps(state, default=str)}") from None


def answer_the_question_of_the_first_run(page, path: str, tree_) -> int:
    """From the city to the answer of the first run's question: the request, the plan and its approval, then the answer typed and sent.
    Returns the question's id."""
    open_project(page)
    say(page, ASK)
    page.wait_for(f"document.body.innerText.includes({json.dumps(TITLE_OF_THE_PLAN)})", what="the plan in the chat")
    assert skill_runs(tree_) == [], "a task ran before the person approved the plan"

    # approve: the card shows the plan, and the person's click approves exactly that plan
    [plan] = ops.status(path)["pending"]
    plan_hash = ops.pending(path, plan["id"])["payload"]["plan_sha256"]
    page.click_text("Answer")
    page.wait_for("[...document.querySelectorAll('.wb-blk-dcd')].some(n => ['Market', 'demo-asks', 'Profile', 'demo-writes'].every(w => n.innerText.includes(w)))",
                  what="the plan's two tasks on its card")
    page.click_text("Approve this plan")
    page.wait_for("document.body.innerText.includes('Plan approved')", what="the plan's approval on the page")
    # the service approves a plan unchecked when no hash is sent, so what the page sent is read, not only what came of it
    assert [body.get("sha256") for body in page.posted(f"/pending/{plan['id']}/approve")] == [plan_hash], "the approval did not carry the plan's hash"
    assert [p for p in ops.status(path)["pending"] if p["kind"] == "plan"] == [], "the plan is still open after its approval"

    # follow: the request goes on by itself; the first run asks a question and the page says who waits
    page.wait_for("document.body.innerText.includes('Business needs you')", 60, what="the question of the first run")
    page.click_text("Answer")
    page.wait_for("document.body.innerText.includes('Which country')", what="the question's card")
    settled()
    [question] = [p for p in ops.status(path)["pending"] if p["kind"] == "question"]
    page.type_into("textarea", "Portugal, remote.")
    page.click_text("Send answer")

    return question["id"]


REVIEW_IS_SHOWN = "[...document.querySelectorAll('.wb-blk-dcd-title')].some(n => n.innerText.trim() === 'demo-writes: done')"


def show_the_review(page) -> None:
    """The inbox keeps the decision it first opened, also once that one is answered. When the card shown is not the review, press
    "Next decision" as a person would; a missing button, or one that does nothing, fails here."""
    page.wait_for(f"{REVIEW_IS_SHOWN} || document.body.innerText.includes('Next decision (1 left)')", what="the review's card, or the way to it")
    if not page.evaluate(REVIEW_IS_SHOWN):
        page.click_text("Next decision (1 left)")
    page.wait_for(REVIEW_IS_SHOWN, what="the review's card")


def skill_runs(tree_) -> list:
    """The runs of the two demo skills the stand-in adapter logged (the router's own calls are not tasks)."""
    calls = tree_["adapter"] / "calls.txt"
    return [line for line in (calls.read_text().splitlines() if calls.is_file() else []) if line.startswith("demo-")]


def test_the_page_opens_a_project_starts_a_request_and_follows_it(served):
    page, path, _tree = served
    open_project(page)
    say(page, ASK)
    page.wait_for(f"document.body.innerText.includes({json.dumps(TITLE_OF_THE_PLAN)})", what="the planning agent's plan in the chat")
    # the follow bar names the request the person asked for, and the store holds the same request, planned and waiting for the plan's yes
    page.wait_for(f"document.querySelector('.wb-blk-follow-title') && document.querySelector('.wb-blk-follow-title').innerText.includes({json.dumps(ASK)})",
                  what="the follow bar")
    seen = ops.status(path)
    assert [r["title"] for r in seen["requests"]] == [ASK] and [p["kind"] for p in seen["pending"]] == ["plan"]
    assert [t["state"] for r in seen["requests"] for t in r["tasks"]] == []  # nothing ran, nothing is planned yet: the plan waits for the person


def test_the_whole_path_from_a_click_to_the_operations_and_back(served):
    page, path, tree_ = served
    project = tree_["project"]
    question = answer_the_question_of_the_first_run(page, path, tree_)

    # the first step: its review is released by the agent's own mode, only the last step's waits for the person
    page.wait_for("document.body.innerText.includes('1 of 2 steps done')", 60, what="the first step done")
    assert ops.pending(path, question)["answer"] == "Portugal, remote.", "the store does not hold the answer the person typed"
    # review: the delivery of the last step waits for the person, with what the run brought back, and the inbox lists it
    page.click(".wb-blk-inbox")
    page.wait_for("document.body.innerText.includes('demo-writes: done')", 60, what="the review in the inbox")
    show_the_review(page)
    on_the_card(page, path, "document.body.innerText.includes('docs/business/icp.md')", "the files the run returned, on the review card")
    on_the_card(page, path, "[...document.querySelectorAll('.wb-blk-dcd')].some(n => n.innerText.includes('Primary profile: clinics'))",
                "the text of the delivery on the card")
    waiting = [p for p in ops.status(path)["pending"] if p["kind"] == "review"]
    assert [p["title"] for p in waiting] == ["demo-writes: done"], "the review is released only by the person's click"
    page.click_text("Release (stays a draft)")
    page.wait_for("document.body.innerText.includes('Review released')", what="the release on the page")

    # and back: the store and the project hold what the page showed
    # the request is done; the dispatcher's next round opens its acceptance, so the empty list of open decisions lasts about a second
    end = time.monotonic() + bk.WAIT
    while (done := ops.status(path))["pending"] == [] and time.monotonic() < end:
        time.sleep(0.1)
    assert [r["state"] for r in done["requests"]] == ["done"] and [p["kind"] for p in done["pending"]] == ["acceptance"]
    assert (project / "docs" / "business" / "market.md").read_text().startswith("# Market analysis")
    assert (project / "docs" / "business" / "icp.md").read_text().startswith("# Ideal customer profile")
    assert skill_runs(tree_) == ["demo-asks 1", "demo-asks 2", "demo-writes 1"], skill_runs(tree_)


def test_the_inbox_opened_before_its_list_is_new_still_leads_to_the_review(served):
    page, path, tree_ = served
    answer_the_question_of_the_first_run(page, path, tree_)
    page.click(".wb-blk-inbox")      # at once: the page's list still holds the question, so the inbox opens it
    page.wait_for("document.body.innerText.includes('demo-writes: done')", 60, what="the review in the inbox")
    page.wait_for("document.body.innerText.includes('Next decision (1 left)')", what="the answered question, kept open")
    assert not page.evaluate(REVIEW_IS_SHOWN), "the inbox showed the review by itself: this case no longer walks the way it is for"
    show_the_review(page)
    on_the_card(page, path, "document.body.innerText.includes('docs/business/icp.md')", "the files the run returned, on the review card")


def test_a_plan_nobody_approved_runs_nothing(served):
    page, path, tree_ = served
    open_project(page)
    say(page, ASK)
    page.wait_for(f"document.body.innerText.includes({json.dumps(TITLE_OF_THE_PLAN)})", what="the plan in the chat")
    time.sleep(3.5)      # three rounds of the dispatcher
    assert skill_runs(tree_) == []
    assert [p["kind"] for p in ops.status(path)["pending"]] == ["plan"]
    assert "Plan approved" not in page.text()


def test_reject_on_the_plan_card_rejects_the_plan_and_runs_nothing(served):
    page, path, tree_ = served
    open_project(page)
    say(page, ASK)
    page.wait_for(f"document.body.innerText.includes({json.dumps(TITLE_OF_THE_PLAN)})", what="the plan in the chat")
    [plan] = ops.status(path)["pending"]
    request = ops.status(path)["requests"][0]["id"]
    page.click_text("Answer")
    page.click_text("Reject")
    end = time.monotonic() + bk.WAIT
    while ops.status(path)["pending"] and time.monotonic() < end:
        time.sleep(0.1)
    [row] = [row for row in ops.task(path, request)["pending"] if row["id"] == plan["id"]]
    assert (row["status"], row["resolution"]) == ("resolved", "rejected"), row
    time.sleep(3.5)      # three rounds of the dispatcher
    assert skill_runs(tree_) == [], "a run started for a plan the person rejected"


def test_a_click_is_refused_while_another_element_covers_the_control(served):
    page, _path, _tree = served
    page.evaluate("document.body.append(Object.assign(document.createElement('div'), {id: 'cover', style: 'position:fixed;inset:0;z-index:2147483647'}))")
    with pytest.raises(AssertionError, match="covered by another element"):
        page.click("button.wb-blk-ll-project", timeout=2)
    assert page.evaluate("!!document.querySelector('button.wb-blk-inset-focus:not(.wb-blk-ll-project)')") is False, "the project's row was opened through the cover"


def test_the_token_stays_in_the_tab_and_the_page_reaches_only_the_service(served):
    page, path, _tree = served
    open_project(page)
    token = page.evaluate("sessionStorage.getItem('openhora.token')")
    assert token and len(token) >= 16
    page.click_text("Chat")
    say(page, ASK)
    page.wait_for(f"document.body.innerText.includes({json.dumps(TITLE_OF_THE_PLAN)})", what="the plan in the chat")
    assert token not in page.evaluate("location.href") and token not in page.text()
    assert page.evaluate("JSON.stringify(localStorage)") == "{}" and token not in page.evaluate("document.documentElement.outerHTML")
    origin = page.evaluate("location.origin")
    seen = page.reached()
    assert seen["blocked"] == [], f"the page tried to reach {seen['blocked']}"
    assert all(name.startswith(origin + "/") for name in seen["urls"]), [n for n in seen["urls"] if not n.startswith(origin + "/")]
    assert any(name.startswith(origin + "/api/") for name in seen["urls"]), "no call to the service was seen: the check is blind"


def test_a_request_to_another_host_is_seen_by_the_recorder(served):
    """The check above must be able to fail: a page that sends something to another host is caught, as a block or as a resource."""
    page, _path, _tree = served
    page.evaluate("fetch('http://tracker.example/p?t=1').catch(() => null)")
    page.wait_for("window.__blocked.length > 0 || performance.getEntriesByType('resource').some(r => r.name.startsWith('http://tracker.example/'))",
                  what="the foreign request in the recorder")


def test_the_page_served_is_the_interface_folder(served):
    page, _path, _tree = served
    assert (INTERFACE / "index.html").is_file()
    assert bk.fetch(page.evaluate("location.origin") + "/") == (INTERFACE / "index.html").read_bytes()


def test_a_page_with_no_token_shows_the_entry_gate_and_reads_nothing(tree):  # noqa: F811
    bk.require_browser()
    with bk.live_service(ops, str(tree["project"])) as (url, _token):
        browser = bk.Browser()
        try:
            page = browser.page()
            page.goto(url + "/")
            page.wait_for("document.body.innerText.toLowerCase().includes('token')", what="the entry gate")
            assert not page.evaluate("!!document.querySelector('.wb-blk-wp-twin-btn')"), "the city was drawn with no token"
        finally:
            browser.close()
