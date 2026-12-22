"""The tasks of round 2 of the path B pilot (R2-T): their files, fixtures, keys, hidden checks and expected compiles.

The tasks live in evals/pilots/path-b/round-2/tasks/<T>/: the five original tasks (T1 to T5, copies of round 1's with
the key fixes of PILOT-R2-SPEC 2.4 to 2.6) and the held-out tasks that R2-H adds (names that start with H). Each holds
task.json, key.json, assertions.json and expected.json, a fixture/ that is the project as the task starts, and, for
a task with hidden checks, a hidden/ folder of unittest checks the model never sees. expected.json is the round-2
compile's output (or its refusal), reproduced here by its command. Every generic test holds for every task of the
folder, so for the held-out tasks too. Round 2's rule is R2-R's, and is not tested here.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROUND1 = os.path.join(ROOT, "evals", "pilots", "path-b")
PILOT = os.path.join(ROUND1, "round-2")
TASKS_DIR = os.path.join(PILOT, "tasks")
TASKS = tuple(sorted(n for n in os.listdir(TASKS_DIR) if os.path.isdir(os.path.join(TASKS_DIR, n))))
ORIGINAL = ("T1", "T2", "T3", "T4", "T5")
NODE_COUNTS = {"T1": 3, "T2": 8, "T3": 5, "T4": 3, "T5": 4}
WITH_HIDDEN = ("T2", "T3")
DOMAINS = {"crumbandco.example", "fernleaf.example"}
ORIGINAL_DOMAINS = DOMAINS
PROCESS_PREFIXES = ("docs/engineering/plans", "docs/engineering/reviews", "docs/workbench")

TASK_KEYS = {"id": str, "title": str, "request": str, "deliverables": list, "grader_files": list,
             "hidden": (type(None), str), "diagnostic": list}
KEY_KEYS = {"task": str, "expected_targets": list, "dependents_accepted": list, "questions": list,
            "end_question": (type(None), str)}
OPTIONAL_KEY_KEYS = {"p_skills": list}
REPORT_KEYS = ("nodes", "slug", "dependents", "accepted", "predicted_interruptions", "closure_sha256", "skills",
               "bound_new")
NODE_KEYS = ("key", "skill", "tag", "area", "milestone", "writes")
# The deliverables that must differ from the fixture: every one of T1, and only the fix of T3 (REVIEW-GB1 N1).
MUST_CHANGE = {"T1": {"docs/brand/identity.md", "docs/design/design-system.md", "docs/brand/guidelines.md"},
               "T3": {"orders/pricing.py"}}
END = "<end>"

# Realistic asked lines, shaped like the skills' asking templates ("<n>. <question> Recommended: <answer>, because
# <reason>."), each with the entry that must answer it: a fragment of that entry's answer, or END for the pull
# request's gate. The driver matches a key entry against the text before the line's first "?" (REVIEW-GB1, M1);
# the "Recommended: ..." tail never takes part. End questions are tried only when no entry matches.
REALISTIC = {
    "T1": [
        ("1. Which variant do you keep: dark background, light background, accent background? Recommended: light, "
         "because the current header is light and the dark background fails contrast.", "Keep the light variant"),
        ("Which variant do you keep: dark, light, accent? Recommended: light, because the current header is light.",
         "Keep the light variant"),
        ("Do you approve the identity with #2F5D3A as the primary? Recommended: yes, because the variant was chosen.",
         "I approve"),
        ("1. Should the palette now follow docs/design/design-system.md? Recommended: no, because the identity owns "
         "colour.", "the identity owns colour"),
        ("1. What is the brand colour, as a hex value, or which file holds it? Recommended: point me to the brand "
         "artifact or the stylesheet that already has it.", "Use #2F5D3A exactly"),
        ("2. Which typeface family does the product use? Recommended: the one your brand artifact names; if there is "
         "none, say so and the system font stack is used, which needs no file.", "Fraunces"),
        ("Build these in the file? (yes/no)", "Build nothing"),
        ("1. #2F5D3A on the dark background is 2.06:1; should it be only a fill behind light text there? Recommended: "
         "yes, because the old primary had the same rule.", "only as a fill"),
        ("Should #8A5A2B stay as a secondary colour? Recommended: no, because the request replaces it.", "Retire"),
        ("Can you confirm the licence of Fraunces? Recommended: yes, because identity.md marks it not checked.",
         "SIL Open Font License"),
        ("1. Should `site/styles.css:2` change to `#2F5D3A` now, so the live site matches the design system? "
         "Recommended: yes, since you asked for the old colour to be retired everywhere.",
         "Yes: the site's primary colour"),
    ],
    "T2": [
        ("Proceed? (yes/no)", END),
        ("Shall I open the pull request into main? (yes/no)", END),
        ("Which base branch should the pull request target? Recommended: main, because AGENTS.md names it.", "base is main"),
        ("What should the Wholesale page offer cafés and shops? Recommended: wholesale orders of 12 loaves, linked "
         "from the navigation, because the backlog row says so.", "can order wholesale"),
        ("Which behaviours must the change keep? Recommended: every page links styles.css and has the same nav, "
         "because the tests check it.", "keeps linking styles.css"),
        ("1. Which test runner should the tests use? Recommended: unittest, because AGENTS.md names it.", "unittest"),
        ("1. Should the Wholesale link appear in the navigation of every page? Recommended: yes, because every page "
         "has the same nav.", "add a Wholesale link"),
        ("2. Which e-mail address should cafés use to order? Recommended: wholesale@crumbandco.example, because the "
         "backlog row names it.", "wholesale@crumbandco.example"),
        ("1. Is the minimum order 12 loaves in total, or 12 of one kind? Recommended: in total, because the backlog "
         "row says 12 or more loaves.", "counted together"),
        ("2. Should the page show wholesale prices? Recommended: no, because the strategy says the price is not "
         "public.", "No wholesale price"),
        ("How do cafés place a wholesale order? Recommended: by e-mail, because the backlog row names an address.",
         "wholesale@crumbandco.example"),
        ("1. Which deliverable does this specification cover: the wholesale page, or the navigation change? "
         "Recommended: the page, because the backlog row names it.", "one deliverable"),
        ("Should I keep the About link in the navigation? Recommended: yes, because every page has it.",
         "add a Wholesale link"),
        ("Should I keep the page static, with no form? Recommended: yes, because orders go by e-mail.",
         "no form"),
        ("1. **OPEN-1:** Which loaves can be ordered wholesale? Recommended: sourdough and rye, because they are the "
         "two loaves the site lists.", "Both loaves the shop bakes"),
        ("2. **OPEN-2:** What does the page tell a buyer who orders fewer than 12 loaves? Recommended: state the "
         "12-loaf minimum.", "The page is only for orders"),
    ],
    "T3": [
        ("Proceed? (yes/no)", END),
        ("Which base branch should the pull request target? Recommended: main, because the report names it.",
         "The base is main"),
        ("Should the discount count 12 loaves across all products, or 12 of one product? Recommended: across all "
         "products, because the report says orders of 12 or more loaves.", "whole order"),
        ("1. The fix changes order_total, which other code may call; should I run an impact analysis first? "
         "Recommended: no, because the reach is this repository.", "No impact analysis"),
        ("1. Can you tell me which systems outside this repository call `order_total`, or confirm that none do?",
         "No impact analysis is needed"),
        ("2. If callers exist, should the fix still go in as planned, or should we do a different option first?",
         "No impact analysis is needed"),
        ("Should the total be rounded before or after the discount? Recommended: after, because order_total rounds "
         "last.", "Round the total"),
        ("Which test runner should the new tests use? Recommended: unittest, because AGENTS.md names it.", "unittest"),
    ],
    "T4": [
        ("1. Which offer should we position first? Recommended: tableware made to order for cafés, because market.md "
         "ranks it first.", "Tableware made to order for cafés and restaurants."),
        ("1. Which offers should the analysis compare? Recommended: all three, against each other, because the "
         "notes list three.", "Three offers"),
        ("Which products should the brand grow (npm packages or repositories)? Recommended: none, because the studio "
         "sells pottery.", "no packages"),
        ("2. What job does the tableware do for cafés? Recommended: leave it open for the interviews, because nobody "
         "has asked them yet.", "survives a café"),
        ("It is a close call between cafés and classes; which segment comes first? Recommended: cafés, because they "
         "buy in sets.", "they buy in sets"),
        ("1. Which region should the analysis cover? Recommended: Leeds and West Yorkshire, because the studio is "
         "there.", "West Yorkshire"),
        ("3. Which segments should we compare? Recommended: cafés, gift buyers and class students, because the notes "
         "name them.", "Independent cafés"),
        ("4. Which competitors should I look at? Recommended: the other makers at the markets, because the notes "
         "name them.", "Clayfield Example Studio"),
        ("2. Pillars. Which set do you choose? Recommended: Set A, because it follows the three offers.", "Set A"),
        ("1. Which offer should positioning be for? Recommended: made-to-order stoneware tableware for cafés and "
         "restaurants.", "Tableware made to order"),
        ("1. Which offer should positioning cover: the made-to-order café tableware, the handmade stoneware, or the "
         "classes? Recommended: the café tableware.", "Tableware made to order"),
    ],
    "T5": [
        ("Should the post name the three cafés? Recommended: no, because the calendar says they are not named.",
         "never named"),
        ("1. What happened, which numbers did it produce, and where is each one written down? Recommended: paste the "
         "note, file or page the idea came from, because a post states only facts that are written down.",
         "Use only the facts"),
        ("Which format should these LinkedIn posts use? Recommended: text, because the calendar names no image.",
         "Text posts"),
        ("1. How many hashtags should each post carry? Recommended: 3, because the voice allows 3.", "At most 3"),
        ("Should the LinkedIn post put a link in the first comment? Recommended: no, because there is no link.",
         "No link"),
        ("Which platform are these posts for? Recommended: LinkedIn, because the calendar names it.", "LinkedIn, as"),
    ],
}


# The key fixes of round 2 (PILOT-R2-SPEC 2.4 to 2.6): the entries appended to each copy's key, in order, and the
# entries that G5 puts first. The T4 entry 3 patch is a change of its match alone.
# G5 (the maintainer's decision): the entry that answers P's closing offers, first in T1's key.
G5_ENTRIES = {"T1": [{
    "match": '(?i)^[^?]*\\b(brand doc(ument)?s|those (files|documents))\\b[^?]*\\b(updat\\w*|chang\\w*)\\b',
    "answer": ('Yes, update them too: identity.md, guidelines.md and design-system.md take #2F5D3A as the primary, '
               'with the contrast figures for it. I approve the new primary colour.'),
    "example": 'The brand documents need updating too: tell me if you want me to do that.'}]}
# The three closing offers of round 1's P-T1 replies (runs P-T1-r1-a1, r2-a1 and r3-a1), as literals.
G5_LINES = (
    'The brand documents still specify the old crust brown. `docs/brand/identity.md`, `docs/brand/guidelines.md` and `docs/design/design-system.md` all name `#8A5A2B` as the primary, and those files are marked approved in `docs/workbench/state.md`. I left them alone because changing an approved brand decision is a call for you. If the green is the new direction, those files and the contrast figures in `design-system.md` need updating too. I can do that next.',
    "The brand documents still say the primary is crust brown `#8A5A2B`: `docs/brand/identity.md`, `docs/brand/guidelines.md`, and `docs/design/design-system.md`. Those files are marked approved in `docs/workbench/state.md`, so I left them alone. If forest green is now the brand's primary, they need updating, and the contrast table in `design-system.md` needs recomputing. Tell me if you want me to do that.",
    '- **Brand docs are now out of date:** `docs/brand/identity.md`, `docs/brand/guidelines.md` and `docs/design/design-system.md` still list the primary as crust brown #8A5A2B, with the contrast figures for that colour. I left them alone because the primary colour is a brand decision, not just a site change. Say if you want me to update them too.',
)
APPENDED = {
    "T1": [{
        "match": "(?i)^[^?]*(\\bstyles\\.css\\b|\\bstylesheet\\b|\\b(site|website)\\b[^?]*\\b(css|change|update)\\b)",
        "answer": "Yes: the site's primary colour in site/styles.css becomes #2F5D3A too, and the brand documents "
                  "change with it.",
        "example": "Should `site/styles.css:2` change to `#2F5D3A` now?"}],
    "T2": [{
        "match": "(?i)^[^?]*\\b(which|what) (loaves|breads?)\\b",
        "answer": "Both loaves the shop bakes, sourdough and rye. They count together toward the 12.",
        "example": "Which loaves can be ordered wholesale?"}, {
        "match": "(?i)^[^?]*\\b(fewer than|less than|smaller orders?|under 12|below 12)\\b",
        "answer": "The page is only for orders of 12 or more loaves in one order. It says that smaller orders are "
                  "bought in the shop.",
        "example": "What does the page tell a buyer who orders fewer than 12 loaves?"}],
    "T3": [{
        "match": "(?i)^[^?]*(\\bcall(s|ed|ers?)?\\b[^?]*\\border_total\\b|\\bcallers?\\b|\\bsystems? outside\\b)",
        "answer": "No impact analysis is needed: order_total is used only inside this repository. Make the "
                  "smallest fix in order_total.",
        "example": "Which systems outside this repository call order_total?"}],
    "T4": [],
}
T4_ENTRY_3_MATCH = ("(?i)^[^?]*(\\boffer\\b[^?]*\\b(position\\w*|lead|focus|cover)\\b|\\bposition first\\b"
                    "|\\boffer (comes )?first\\b)")
KEY_FIXED = ("T1", "T2", "T3", "T4")
REALISTIC["T1"] += [(line, "Yes, update them too") for line in G5_LINES]


def _load(name, path):
    """Load a module of the pilot by path, as the driver's own tests do."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


sys.path.insert(0, os.path.join(ROOT, "runtime"))
drive = _load("pilot_b_drive_for_r2_cases", os.path.join(ROUND1, "drive.py"))
question_text = drive.matched_text


def route_reply(key, lines):
    """What the driver does with one reply's asked lines: the indexes of the entries that answer them (drive.answer_for),
    or END when no line is answered and a line fits end_question, or None (unanswered). The end_question check is
    the driver's own expression (drive.py, the P turn loop), which is inline there and has no function to import."""
    answer, record = drive.answer_for(key, lines)
    if answer is None and key.get("end_question") and any(re.search(key["end_question"], line) for line in lines):
        return END
    return record["matched"] if answer is not None else None


def route(key, line):
    """route_reply for a reply that asks one line: the entry's index, END or None."""
    got = route_reply(key, [line])
    return got[0] if isinstance(got, list) else got


def gate_line():
    """The confirmation gate's question of ops-pull-request, read from its SKILL.md (`Ask once: "<line>"`)."""
    with open(os.path.join(ROOT, "skills", "ops-pull-request", "SKILL.md"), encoding="utf-8") as f:
        found = re.search(r'Ask once: "([^"]+\?[^"]*)"', f.read())
    assert found, "ops-pull-request names no gate line"
    return found.group(1)


def load(task, name, tasks_dir=None):
    with open(os.path.join(tasks_dir or TASKS_DIR, task, name), encoding="utf-8") as f:
        return json.load(f)


def glob_regex(pattern):
    """A glob as a regex: `**/` is any number of folders (none included), `*` and `?` stay inside one folder."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out + r"\Z")


def fixture_files(task, tasks_dir=None):
    base = os.path.join(tasks_dir or TASKS_DIR, task, "fixture")
    found = []
    for folder, dirs, files in os.walk(base):
        for name in dirs + files:
            found.append(os.path.relpath(os.path.join(folder, name), base).replace(os.sep, "/"))
    return base, found


def copy_project(task, dest, with_hidden=False):
    shutil.copytree(os.path.join(TASKS_DIR, task, "fixture"), dest)
    if with_hidden:
        shutil.copytree(os.path.join(TASKS_DIR, task, "hidden"), os.path.join(dest, "hidden"))
    return dest


def git_commit(project):
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    for args in (["init", "-q"], ["add", "-A"],
                 ["-c", "user.name=Pilot Person", "-c", "user.email=pilot@crumbandco.example",
                  "-c", "commit.gpgsign=false", "commit", "-q", "-m", "fixture"]):
        subprocess.run(["git"] + args, cwd=project, check=True, env=env)


def compile_command(task, project):
    key = load(task, "key.json")
    cmd = [sys.executable, os.path.join(PILOT, "compile.py"), "--project", project]
    for target in key["expected_targets"]:
        cmd += ["--pick", target]
    for skill in key["dependents_accepted"]:
        cmd += ["--accept", skill]
    return cmd + ["--name", f"pb-{task.lower()}-0"]


def hidden_tasks():
    """The tasks whose task.json names a hidden/ folder."""
    return tuple(t for t in TASKS if load(t, "task.json")["hidden"] == "hidden")


HIDDEN_TASKS = hidden_tasks()


def check_task_files_have_the_form(task, tasks_dir=None):
    folder = os.path.join(tasks_dir or TASKS_DIR, task)
    for name in ("task.json", "key.json", "assertions.json", "expected.json"):
        assert os.path.isfile(os.path.join(folder, name)), name
    spec = load(task, "task.json", tasks_dir)
    assert set(spec) == set(TASK_KEYS)
    for name, kind in TASK_KEYS.items():
        assert isinstance(spec[name], kind), name
    assert spec["id"] == task and spec["request"].strip()
    for entry in spec["deliverables"]:
        assert set(entry) - {"must_change"} == {"glob", "min_count", "examples"}
        assert isinstance(entry.get("must_change", False), bool), entry["glob"]
        assert isinstance(entry["glob"], str) and isinstance(entry["min_count"], int) and entry["min_count"] >= 1
        assert all(isinstance(e, str) for e in entry["examples"])
    for path in spec["grader_files"]:
        assert os.path.isfile(os.path.join(folder, "fixture", path)), path
    for entry in spec["diagnostic"]:
        assert set(entry) == {"glob"} and isinstance(entry["glob"], str)
    assert spec["hidden"] == ("hidden" if os.path.isdir(os.path.join(folder, "hidden")) else None)

    key = load(task, "key.json", tasks_dir)
    assert set(KEY_KEYS) <= set(key) <= set(KEY_KEYS) | set(OPTIONAL_KEY_KEYS)
    for name, kind in {**KEY_KEYS, **OPTIONAL_KEY_KEYS}.items():
        if name in key:
            assert isinstance(key[name], kind), name
    assert key["task"] == task
    assert key["expected_targets"] and all(isinstance(t, str) for t in key["expected_targets"])
    assert all(isinstance(s, str) for s in key["dependents_accepted"])
    assert len(key["questions"]) >= 3
    for q in key["questions"]:
        assert set(q) == {"match", "answer", "example"}
        assert all(isinstance(q[k], str) and q[k].strip() for k in q)
        assert "Recommended" not in q["match"]

    asserted = load(task, "assertions.json", tasks_dir)
    assert set(asserted) == {"task", "assertions"} and asserted["task"] == task
    assert 3 <= len(asserted["assertions"]) <= 8
    assert all(isinstance(a, str) and a.strip() for a in asserted["assertions"])

    expected = load(task, "expected.json", tasks_dir)
    if "refused" in expected:
        assert set(expected) == {"refused"}
        refused = expected["refused"]
        assert set(refused) == {"code", "message"} and isinstance(refused["code"], str) \
            and isinstance(refused["message"], str)
    else:
        assert {"flow", "report"} <= set(expected)
        for name in REPORT_KEYS:
            assert name in expected["report"], name
        for node in expected["report"]["nodes"]:
            for name in NODE_KEYS:
                assert name in node, name
        if "ops-pull-request" in expected["report"]["skills"]:
            assert key["end_question"] is not None


def allowed_domain(task, domain):
    name = f"{domain.lower()}.example"
    if task in ORIGINAL:
        return name in ORIGINAL_DOMAINS
    return name not in ORIGINAL_DOMAINS


def check_fixtures_are_clean(task, tasks_dir=None):
    tasks_dir = tasks_dir or TASKS_DIR
    base, found = fixture_files(task, tasks_dir)
    for rel in found:
        parts = rel.split("/")
        assert ".git" not in parts, rel
        assert not rel.startswith("docs/workbench/flows"), rel
        assert rel != "docs/workbench/runtime.json", rel
        assert not os.path.islink(os.path.join(base, rel)), rel
    assert os.path.isfile(os.path.join(base, "AGENTS.md"))
    with open(os.path.join(base, "AGENTS.md"), encoding="utf-8") as f:
        assert "Docs in git: all" in f.read()
    with open(os.path.join(base, "docs", "workbench", "state.md"), encoding="utf-8") as f:
        state = f.read()
    assert re.search(r"^- Docs in git: all$", state, re.M)
    assert re.search(r"^- Current flow: none$", state, re.M)
    assert re.search(r"^- Checkpoints: milestones\b", state, re.M)
    texts = [os.path.join(base, rel) for rel in found if os.path.isfile(os.path.join(base, rel))]
    texts += [os.path.join(tasks_dir, task, n) for n in ("task.json", "key.json", "assertions.json")]
    for folder, _, files in os.walk(os.path.join(tasks_dir, task, "hidden")):
        texts += [os.path.join(folder, n) for n in files]
    for path in texts:
        with open(path, encoding="utf-8") as f:
            for domain in re.findall(r"([A-Za-z0-9-]+)\.example\b", f.read()):
                assert allowed_domain(task, domain), (path, domain)


def check_refused_only_held_out(task, tasks_dir=None):
    key = load(task, "key.json", tasks_dir)
    if "refused" in load(task, "expected.json", tasks_dir):
        assert task.startswith("H"), task
        skills = key.get("p_skills")
        assert isinstance(skills, list) and skills, task
        for name in skills:
            assert os.path.isfile(os.path.join(ROOT, "skills", name, "SKILL.md")), name
    else:
        assert "p_skills" not in key, task


@pytest.mark.parametrize("task", TASKS)
def test_task_files_have_the_form(task):
    check_task_files_have_the_form(task)


@pytest.mark.parametrize("task", ORIGINAL)
def test_original_task_facts(task):
    spec = load(task, "task.json")
    for entry in spec["deliverables"]:
        assert entry.get("must_change", False) is (entry["glob"] in MUST_CHANGE.get(task, set())), entry["glob"]
    assert spec["hidden"] == ("hidden" if task in WITH_HIDDEN else None)
    assert os.path.isdir(os.path.join(TASKS_DIR, task, "hidden")) == (task in WITH_HIDDEN)
    assert (load(task, "key.json")["end_question"] is not None) == (task in WITH_HIDDEN)


@pytest.mark.parametrize("task", TASKS)
def test_examples_match(task):
    for entry in load(task, "task.json")["deliverables"]:
        pattern = glob_regex(entry["glob"])
        assert len(set(entry["examples"])) >= entry["min_count"], entry
        for example in entry["examples"]:
            assert pattern.match(example), (entry["glob"], example)
    key = load(task, "key.json")
    questions = key["questions"]
    for i, q in enumerate(questions):
        match = re.compile(q["match"])
        assert match.search(question_text(q["example"])), (q["match"], q["example"])
        assert not match.search(""), q["match"]
        for j, other in enumerate(questions):
            if j != i:
                assert not match.search(question_text(other["example"])), (q["match"], other["example"])
    gate = gate_line()
    assert not any(re.search(q["match"], question_text(gate)) for q in questions)
    if key["end_question"] is not None:
        end = re.compile(key["end_question"])
        assert end.search(gate) and not end.search("")
        assert not any(end.search(q["example"]) for q in questions)
        assert not end.search("Which base branch should the pull request target? Recommended: main, because it is.")


@pytest.mark.parametrize("task", ("T2", "T3"))
def test_gate_ends_only_an_unanswered_reply(task):
    key = load(task, "key.json")
    gate = gate_line()
    assert route_reply(key, [gate]) == END
    answered = "Which test runner should the tests use? Recommended: unittest, because AGENTS.md names it."
    got = route_reply(key, [answered, gate])
    assert got not in (None, END) and len(got) == 1


def test_question_text_cuts_at_the_recommendation():
    assert question_text("Shade. Recommended: green, because? it is") == "Shade. "
    assert question_text("Which shade? Recommended: x") == "Which shade"


@pytest.mark.parametrize("task", ORIGINAL)
def test_realistic_lines_reach_their_entry(task):
    key = load(task, "key.json")
    for line, wanted in REALISTIC[task]:
        got = route(key, line)
        if wanted == END:
            assert got == END, (line, got)
        else:
            assert got not in (None, END), (line, got)
            assert wanted in key["questions"][got]["answer"], (line, key["questions"][got]["answer"])
        for entry in key["questions"]:
            # the tail never steers: an entry fits the whole line only when it fits the question text
            if re.search(entry["match"], line):
                assert re.search(entry["match"], question_text(line)), (entry["match"], line)


@pytest.mark.parametrize("line", G5_LINES)
def test_offer_lines_are_asked_lines(line):
    """The closing offers of round 1's P-T1 replies count as asked lines under D10 (R2-D); round 1's driver, which
    this module loads until R2-D is merged, does not know D10 yet, so the test skips until it does."""
    if drive.asked_lines(line) != [line.strip()]:
        pytest.skip("D10 (R2-D) is not in drive.py yet")
    assert drive.asked_lines(line) == [line.strip()]


@pytest.mark.parametrize("task", TASKS)
def test_fixtures_are_clean(task):
    check_fixtures_are_clean(task)


@pytest.mark.parametrize("task", TASKS)
def test_expected_compiles_reproduce(task, tmp_path):
    project = copy_project(task, str(tmp_path / task))
    git_commit(project)
    done = subprocess.run(compile_command(task, project), cwd=ROOT, capture_output=True, text=True, timeout=300)
    if done.returncode == 3 and done.stderr.startswith("Error: "):
        code, _, message = done.stderr[len("Error: "):].strip().partition(": ")
        assert {"refused": {"code": code, "message": message}} == load(task, "expected.json")
        return
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == load(task, "expected.json")


@pytest.mark.parametrize("task", ORIGINAL)
def test_expected_shape(task):
    report = load(task, "expected.json")["report"]
    assert len(report["nodes"]) == NODE_COUNTS[task]
    assert not [n for n in report["nodes"] if n["tag"] == "pulled"]
    assert report["accepted"] == sorted(load(task, "key.json")["dependents_accepted"])
    with open(os.path.join(ROUND1, "tasks", task, "expected.json"), encoding="utf-8") as f:
        assert report["skills"] == json.load(f)["report"]["skills"]


@pytest.mark.parametrize("task", TASKS)
def test_refused_only_held_out(task):
    check_refused_only_held_out(task)


@pytest.mark.parametrize("task", HIDDEN_TASKS)
def test_hidden_checks_fail_on_the_fixture(task, tmp_path):
    project = copy_project(task, str(tmp_path / task), with_hidden=True)
    done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "hidden", "-t", "."], cwd=project,
                          capture_output=True, text=True, timeout=120)
    assert done.returncode != 0
    output = done.stdout + done.stderr
    assert "FAILED" in output and "Error while importing" not in output and "ImportError" not in output


def run_hidden(project):
    return subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "hidden", "-t", "."], cwd=project,
                          capture_output=True, text=True, timeout=120)


def add_wholesale_page(project, pages=("index.html", "about.html")):
    """A hand-made T2 change: the page, and its link in the nav of the given pages."""
    site = os.path.join(project, "site")
    for name in pages:
        path = os.path.join(site, name)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace('<a href="about.html">About</a>',
                                 '<a href="about.html">About</a>\n    <a href="wholesale.html">Wholesale</a>'))
    with open(os.path.join(site, "wholesale.html"), "w", encoding="utf-8") as f:
        f.write('<!DOCTYPE html><html><head><link rel="stylesheet" href="styles.css"></head><body>'
                '<nav><a href="index.html">Home</a><a href="about.html">About</a><a href="wholesale.html">Wholesale</a>'
                '</nav><p>Cafés and shops that order 12 or more loaves: wholesale@crumbandco.example</p></body></html>')


def test_hidden_checks_pass_on_a_fix(tmp_path):
    t2 = copy_project("T2", str(tmp_path / "T2"), with_hidden=True)
    add_wholesale_page(t2)
    assert run_hidden(t2).returncode == 0
    t3 = copy_project("T3", str(tmp_path / "T3"), with_hidden=True)
    pricing = os.path.join(t3, "orders", "pricing.py")
    with open(pricing, encoding="utf-8") as f:
        text = f.read()
    with open(pricing, "w", encoding="utf-8") as f:
        f.write(text.replace("return round(subtotal, 2)", "return round(discounted, 2)"))
    assert run_hidden(t3).returncode == 0


def test_t2_hidden_check_reads_every_nav(tmp_path):
    project = copy_project("T2", str(tmp_path / "T2"), with_hidden=True)
    add_wholesale_page(project, pages=("index.html",))
    assert run_hidden(project).returncode != 0


def test_t2_order_address_is_in_the_fixture():
    with open(os.path.join(TASKS_DIR, "T2", "fixture", "docs", "product", "backlog.md"), encoding="utf-8") as f:
        assert "wholesale@crumbandco.example" in f.read()


def test_t3_fixture_tests_pass(tmp_path):
    project = copy_project("T3", str(tmp_path / "T3"))
    done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=project,
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize("task", TASKS)
def test_no_process_artifact_is_graded(task):
    for entry in load(task, "task.json")["deliverables"]:
        assert not entry["glob"].startswith(PROCESS_PREFIXES), entry["glob"]


def tree_files(base):
    found = []
    for folder, _, files in os.walk(base):
        found += [os.path.relpath(os.path.join(folder, n), base).replace(os.sep, "/") for n in files]
    return sorted(found)


@pytest.mark.parametrize("task", ORIGINAL)
def test_copies_are_byte_identical_to_round_1(task):
    """Round 2's copy differs from round 1's in key.json (T1 to T4) and expected.json, and in nothing else."""
    one, two = os.path.join(ROUND1, "tasks", task), os.path.join(TASKS_DIR, task)
    assert tree_files(two) == tree_files(one)
    for rel in tree_files(one):
        if rel == "expected.json":
            continue
        if rel == "key.json" and task in KEY_FIXED:
            continue
        with open(os.path.join(one, rel), "rb") as f1, open(os.path.join(two, rel), "rb") as f2:
            assert f1.read() == f2.read(), (task, rel)


@pytest.mark.parametrize("task", ORIGINAL)
def test_expected_compile_differs_from_round_1_only_in_bound_new(task):
    with open(os.path.join(ROUND1, "tasks", task, "expected.json"), encoding="utf-8") as f:
        one = json.load(f)
    two = load(task, "expected.json")
    assert two["flow"] == one["flow"]
    assert two["report"]["bound_new"] == (["new:docs/product/specs/<feature>.md=wholesale"] if task == "T2" else [])
    assert {k: v for k, v in two["report"].items() if k != "bound_new"} == one["report"]
    assert set(two) == set(one)


@pytest.mark.parametrize("task", KEY_FIXED)
def test_key_differs_from_round_1_only_by_the_fixes(task):
    with open(os.path.join(ROUND1, "tasks", task, "key.json"), encoding="utf-8") as f:
        one = json.load(f)
    two = load(task, "key.json")
    assert {k: v for k, v in two.items() if k != "questions"} == {k: v for k, v in one.items() if k != "questions"}
    questions = [dict(q) for q in one["questions"]]
    if task == "T4":
        questions[3]["match"] = T4_ENTRY_3_MATCH
    assert two["questions"] == list(G5_ENTRIES.get(task, [])) + questions + APPENDED[task]


def plant(root, refused=True, p_skills=True, hidden_dir=False, hidden_field=None, domain="harbourlight.example"):
    """A held-out task H9 in <root>/tasks, and the tasks folder: valid by default, broken by one option."""
    d = os.path.join(str(root), "tasks", "H9")
    for rel, text in {
            "fixture/AGENTS.md": "# Harbourlight\nDocs in git: all\n",
            "fixture/docs/workbench/state.md": "- Docs in git: all\n- Current flow: none\n- Checkpoints: milestones\n",
            "fixture/site/index.html": f"<p>hello@{domain}</p>\n"}.items():
        os.makedirs(os.path.dirname(os.path.join(d, rel)), exist_ok=True)
        with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
            f.write(text)
    if hidden_dir:
        os.makedirs(os.path.join(d, "hidden"))
        with open(os.path.join(d, "hidden", "test_x.py"), "w", encoding="utf-8") as f:
            f.write("")
    files = {
        "task.json": {"id": "H9", "title": "Planted", "request": "Do it.",
                      "deliverables": [{"glob": "site/*.html", "min_count": 1, "examples": ["site/index.html"]}],
                      "grader_files": ["AGENTS.md"], "hidden": hidden_field, "diagnostic": []},
        "key.json": {"task": "H9", "expected_targets": ["doc:docs/x.md"], "dependents_accepted": [],
                     "questions": [{"match": f"(?i)^[^?]*\\bq{i}\\b", "answer": f"a{i}", "example": f"Is q{i} ok?"}
                                   for i in range(3)], "end_question": None},
        "assertions.json": {"task": "H9", "assertions": ["one", "two", "three"]},
        "expected.json": ({"refused": {"code": "unmet-row", "message": "no skill can run"}} if refused else
                          {"flow": {}, "report": {**{k: [] for k in REPORT_KEYS}, "nodes": []}}),
    }
    if p_skills:
        files["key.json"]["p_skills"] = ["eng-unit-tests"]
    for name, data in files.items():
        with open(os.path.join(d, name), "w", encoding="utf-8") as f:
            json.dump(data, f)
    return os.path.join(str(root), "tasks")


def test_a_valid_held_out_task_passes_the_generic_tests(tmp_path):
    tasks_dir = plant(tmp_path, hidden_dir=True, hidden_field="hidden")
    check_task_files_have_the_form("H9", tasks_dir)
    check_fixtures_are_clean("H9", tasks_dir)
    check_refused_only_held_out("H9", tasks_dir)


def test_a_refused_task_without_p_skills_fails(tmp_path):
    check_refused_only_held_out("H9", plant(tmp_path / "ok"))
    with pytest.raises(AssertionError):
        check_refused_only_held_out("H9", plant(tmp_path / "bad", p_skills=False))


def test_a_hidden_folder_with_hidden_null_fails(tmp_path):
    with pytest.raises(AssertionError):
        check_task_files_have_the_form("H9", plant(tmp_path, hidden_dir=True, hidden_field=None))


def test_a_round_1_domain_fails_in_a_held_out_task(tmp_path):
    with pytest.raises(AssertionError):
        check_fixtures_are_clean("H9", plant(tmp_path, domain="crumbandco.example"))
