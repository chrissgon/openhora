"""The report of round 3 of the path B pilot (evals/pilots/path-b/round-3/report.py). Offline: no model, made-up tasks.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_pilot_b_r3_report.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROUND = Path(__file__).resolve().parents[1] / "pilots" / "path-b" / "round-3"
_spec = importlib.util.spec_from_file_location("pilot_b_r3_report_under_test", ROUND / "report.py")
report = importlib.util.module_from_spec(_spec)
sys.modules["pilot_b_r3_report_under_test"] = report
_spec.loader.exec_module(report)
decide = report.decide

TASKS, PRACTICE = decide.RULES["tasks"], decide.RULES["practice"]
HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
CHECKS = [{"id": "doc-there", "kind": "missing", "critical": True},
          {"id": "price-right", "kind": "fact", "critical": True},
          {"id": "other-doc", "kind": "carried", "critical": False},
          {"id": "no-extra", "kind": "untouched", "critical": False}]


def call(call_id, model=HAIKU, tokens=1000, words=10, wall=500, skills=()):
    return {"id": call_id, "part": "work", "model": model, "wrote": True, "limit_usd": 8.0, "wall_ms": wall,
            "reply_words": words, "skills_loaded": list(skills), "reported_usd": 0.0,
            "tokens": {"input": tokens, "output": 0, "cache_read": 0, "cache_write": 0, "unknown_responses": 0},
            "requests": [{"prompt": tokens, "input": tokens, "output": 0, "cache_read": 0, "cache_write": 0}]}


def line(arm, task, run, stage=2, failed=(), outcome=None, **extra):
    checks = {c["id"]: c["id"] not in failed for c in CHECKS}
    critical = [c["id"] for c in CHECKS if c["critical"]]
    passed = sum(checks[c] for c in critical)
    checked = arm not in ("P", "B", "S")
    got = {"stage": stage, "arm": arm, "task": task, "run": run, "attempt": 1,
           "outcome": outcome or ("completed" if passed == len(critical) else "incomplete"), "cause": "ok",
           "checks": checks, "critical": {"passed": passed, "total": len(critical)},
           "steps": {"done": 2, "total": 3} if arm in ("B", "B+", "D") else None, "questions": 1, "releases": 1,
           "repair": "ran" if checked else None, "loops": 1 if checked else 0, "ended": "all-rounds" if checked else None,
           "rounds": [dict(checks), dict(checks)] if checked else [dict(checks)], "copied_share": None,
           "calls": [call(f"{task}-r{run}/{arm}")], "utilization": {"seven_day": 0.1, "five_hour": None},
           "stub": False, "graded_dir": "", "commit": "abc", "date": "2026-12-23"}
    if arm in ("B", "B+"):
        got["steps"].update(after_code_outside_code=[], dependents={"offered": [], "accepted": []})
    got.update(extra)
    return got


@pytest.fixture
def tasks(tmp_path):
    folder = tmp_path / "tasks"
    for task in TASKS + PRACTICE + ("S4",):
        home = folder / task
        (home / "fixture" / "docs").mkdir(parents=True)
        (home / "fixture" / "docs" / "old.md").write_text("old\n")
        (home / "fixture" / "docs" / "gone.md").write_text("gone\n")
        (home / "task.json").write_text(json.dumps({"id": task, "title": "t", "request": f"Request of {task}.",
                                                    "deliverables": ["docs/help/credit.md"]}))
        (home / "key.json").write_text(json.dumps({"checks": [dict(c, text="SECRET TEXT", holds_before=False)
                                                              for c in CHECKS]}))
    return folder


def stage2_lines(h_done=4, **h_extra):
    """P+ fails all, C completes the first three tasks, S none; four repetitions."""
    out = []
    for i, task in enumerate(TASKS):
        for run in range(1, 5):
            out.append(line("P+", task, run, failed=("price-right",)))
            out.append(line("C", task, run, failed=() if i < 3 and run <= h_done else ("price-right",), **h_extra))
        out += [line("S", task, run, failed=("doc-there",)) for run in (1, 2)]
    return out


def no_b_plus():
    """A line of stage 1 that says B never compiled, so that stage 2 compares H alone."""
    return [line("B", "S1", 1, stage=1, steps={"done": 0, "total": 0})]


def with_h(lines):
    """Stage 2 always has the added arm H: without lines of its own it does what P+ does, so it drops."""
    if any(x["arm"] == "H" for x in lines):
        return lines
    return lines + [dict(x, arm="H") for x in lines if x["arm"] == "P+" and x["stage"] == 2]


def text_of(lines, tasks, stage=2, **kwargs):
    kwargs.setdefault("other", "C")
    if stage == 2:
        lines = with_h(lines)
        kwargs.setdefault("raw", [{k: v for k, v in x.items() if k != "turned"} for x in lines])
    return report.render(lines, str(tasks), stage, **kwargs)


def section(text, title):
    return text.split(f"## {title}")[1].split("\n## ")[0]


# --- the two tables ----------------------------------------------------------------------------------------------------------

def test_two_tables_of_stage_2(tasks):
    text = text_of(stage2_lines(), tasks)
    assert "### On the 12 jobs every row has" in text
    assert "### Without S's limit, on the 24 jobs the other rows have" in text
    first = text.split("### On the 12 jobs")[1].split("###")[0]
    assert "| S | 0 of 12 |" in first and "| C | 6 of 12 |" in first and "| P+ | 0 of 12 |" in first
    second = text.split("### Without S's limit")[1].split("\n## ")[0]
    assert "| C | 12 of 24 |" in second and "| S |" not in second
    assert "| S (its own 12 jobs only) | 0 of 12 |" in second


def test_two_tables_of_stage_1(tasks):
    lines = [line(arm, task, run, stage=1) for arm in decide.RULES["arms"] for task in PRACTICE
             for run in range(1, decide.RULES["runs_of"].get(arm, 3) + 1)]
    text = text_of(lines, tasks, stage=1)
    assert "### On the 3 jobs every row has" in text and "### Without B, B+, on the 9 jobs those rows have" in text


def test_both_reports_say_that_path_b_was_helped_and_what_the_runtime_does_to_its_documents(tasks):
    helped = ("**Read this first:** B got four corrections before stage 1, the last one after its last trial. No other "
              "arm got one of its own (RULE.md, introduction and section 11).")
    rules = ["A pull request needs a change outside the documents. In a task whose files are all under `docs/`, B's "
             "last step is refused before any model call and counts as not done, and no file is lost.",
             "The runtime deletes no document: one that a step of B deletes stays in B's project, and in the other arms "
             "it is gone."]
    stage1 = [line(arm, task, run, stage=1) for arm in decide.RULES["arms"] for task in PRACTICE
              for run in range(1, decide.RULES["runs_of"].get(arm, 3) + 1)]
    for text in (text_of(stage1, tasks, stage=1), text_of(stage2_lines(), tasks)):
        assert helped in text.split("## Completed")[0]                     # above the first table
        for rule in rules:
            assert f"- {rule}" in section(text, "Hidden defects of the runtime")


# --- 11. the table of kinds --------------------------------------------------------------------------------------------------

def test_the_table_of_kinds(tasks):
    lines = stage2_lines()
    lines += [line("P+", t, r, failed=("price-right", "no-extra")) for t in TASKS for r in (5,)]
    del lines[-1]["checks"]["other-doc"]                                      # a missing id is a failed check
    text = text_of(lines + no_b_plus(), tasks, reviews={"C": {"arm": 18, "pp": 0, "equal": 0}})
    table = section(text, "Where the runs fail")
    assert "| arm | missing | fact | carried | constraint | code | untouched |" in table
    # P+: 30 runs, every one fails price-right; 6 fail no-extra; 1 lacks other-doc
    row = next(x for x in table.splitlines() if x.startswith("| P+ |"))
    assert "all 0/30; critical 0/30" in row and "all 30/30; critical 30/30" in row
    assert "all 1/30; critical 0/0" in row and "all 6/30; critical 0/0" in row
    assert "- P+: the kind that fails most is fact. Checks that fail most: L1:price-right" in table
    assert "SECRET TEXT" not in text and "Request of" not in text


def test_the_table_of_kinds_waits_for_the_final_answer(tasks):
    text = text_of(stage2_lines() + no_b_plus(), tasks)                                      # H waits for its review
    assert "Waits for the final answer." in section(text, "Where the runs fail")
    assert "Waits for the final answer." in section(text, "What each check brought")


# --- ended, repairs and the checks -------------------------------------------------------------------------------------------

def test_each_value_of_ended(tasks):
    values = ["empty", "same-list", "all-rounds", "cap", "check-failed", None]
    lines = [line("L", t, 1, stage=1, ended=values[0]) for t in PRACTICE]
    lines += [line("L", t, 2, stage=1, ended=values[1]) for t in PRACTICE]
    lines += [line("L", t, 3, stage=1, ended=v) for t, v in zip(PRACTICE, values[2:5])]
    lines += [line("K", PRACTICE[0], 1, stage=1, ended=None)]
    lines += [line("L", "S4", 1, stage=1, ended="empty", failed=("price-right",))]
    text = text_of(lines, tasks, stage=1, practice=PRACTICE + ("S4",))
    per_arm = section(text, "Per arm")
    assert ("L: ended: empty 4, same-list 3, all-rounds 1, cap 1, check-failed 1, null 0" in per_arm)
    assert "K: ended: empty 0, same-list 0, all-rounds 0, cap 0, check-failed 0, null 1" in per_arm
    assert "L ended with an empty check in 4 runs; 3 of them completed." in section(text, "What each check brought")


def test_what_each_check_brought(tasks):
    before = {"doc-there": True, "price-right": False, "other-doc": True, "no-extra": True}
    lines = [line("P", "S1", 1, stage=1, failed=("price-right",)),
             line("P+", "S1", 1, stage=1),
             line("L", "S1", 1, stage=1, rounds=[before, dict(before, **{"price-right": True, "doc-there": False})])]
    text = section(text_of(lines, tasks, stage=1, practice=("S1",), raw=lines), "What each check brought")
    assert "- P to P+: 1 critical check went from fail to pass, 0 from pass to fail (1 pair of runs)." in text
    assert "- L, round 1, raw checks: 1 critical check went from fail to pass, 1 from pass to fail (1 run)." in text
    assert "- P to C: no run in both." in text


def test_the_rounds_of_l_are_counted_on_the_raw_lines(tasks):
    before = {"doc-there": True, "price-right": False, "other-doc": True, "no-extra": True}
    raw = [line("L", "S1", 1, stage=1, failed=("price-right",), rounds=[before, dict(before)])]
    read = [line("L", "S1", 1, stage=1, turned=["price-right"], rounds=[before, dict(before, **{"price-right": True})])]
    said = section(text_of(read, tasks, stage=1, practice=("S1",), raw=raw), "What each check brought")
    assert "- L, round 1, raw checks: 0 critical checks went from fail to pass" in said    # the turned round is no repair
    without = section(text_of(read, tasks, stage=1, practice=("S1",)), "What each check brought")
    assert "- L's rounds are counted from the raw checks: give --raw." in without and "round 1" not in without
    with pytest.raises(decide.RuleError, match="turned"):
        text_of(read, tasks, stage=1, practice=("S1",), raw=read)
    with pytest.raises(decide.RuleError, match="same arms"):
        text_of(read, tasks, stage=1, practice=("S1",), raw=raw + [line("P", "S1", 1, stage=1)])


# --- what stands at the top of stage 2 (tasks/R3-H) --------------------------------------------------------------------------

H_SENTENCE = ("H was added after its result in stage 1 was seen, by the maintainer's decision. It needs one job more than the "
              "others for a pass (RULE.md, section 11).")
WON = {"arm": 18, "pp": 0, "equal": 0}


def passing(c, h, checks=("price-right",)):
    """Four repetitions: P+ fails all, C and H complete that many tasks, S none."""
    out = []
    for i, task in enumerate(TASKS):
        for run in range(1, 5):
            out.append(line("P+", task, run, failed=checks))
            out.append(line("C", task, run, failed=() if i < c else checks))
            out.append(line("H", task, run, failed=() if i < h else checks))
        out += [line("S", task, run, failed=("doc-there",)) for run in (1, 2)]
    return out + no_b_plus()


def above(text):
    return text.split("**Read this first:**")[0]


def test_the_top_of_the_report_of_stage_2(tasks):
    text = text_of(passing(3, 6), tasks, reviews={"C": WON, "H": WON})
    want = ["Answer: drop path B, keep H.", "Without H: drop path B, keep C.", "B+ against P+: not run in stage 2.", H_SENTENCE]
    got = above(text).split("\n\n")
    assert got[1:-1] == want, got
    assert "On the raw checks the answer is the same." in section(text, "Notes beside the answer")
    assert "C was chosen, and H was added, on 3 kinds of work only: those of S1, S2 and S3." in text
    assert H_SENTENCE not in text_of([line("P", "S1", 1, stage=1)], tasks, stage=1, practice=("S1",))


def test_the_raw_checks_that_give_another_answer_come_first(tasks):
    lines, won = passing(3, 6), {"C": WON, "H": WON}
    other = passing(6, 3)
    text = text_of(lines, tasks, reviews=won, raw=with_h(other))
    assert above(text).split("\n\n")[1] == "On the raw checks the answer would be: drop path B, keep C."
    open_raw = [dict(x, outcome="incomplete") if x["arm"] == "C" and x["run"] > 2 else x for x in lines]
    text = text_of(lines, tasks, reviews=won, raw=with_h(open_raw))
    assert above(text).split("\n\n")[1] == ("On the raw checks the round would not have ended here: C would need more "
                                             "repetitions.")


K_SENTENCE = ("Without an unfair half of one check of S3, stage 1 would have sent K instead of C (RULE.md, section 11).")
S3_SENTENCES = ("**A check of S3 was unfair.** The critical check on the reminder also asks for 18 hours for islanders, "
    "and the project contradicts itself on them. Without that half, P+ would have completed 5 of 9, B+ 2 of 3, "
    "and K would have gone on instead of C. The 2 of P to P+ and the 1 of B to B+ come from this half. The "
    "figures below are those of the frozen key (RULE.md, section 11).")


def test_the_fixed_texts_on_the_check_of_s3(tasks):
    stage1 = [line(arm, task, run, stage=1) for arm in decide.RULES["arms"] for task in PRACTICE
              for run in range(1, decide.RULES["runs_of"].get(arm, 3) + 1)]
    with_s3 = text_of(stage1, tasks, stage=1)
    assert with_s3.split("\n\n")[1] == S3_SENTENCES
    without = text_of([line("P", "S1", 1, stage=1)], tasks, stage=1, practice=("S1", "S2"))
    assert "A check of S3 was unfair" not in without
    second = text_of(passing(3, 6), tasks, reviews={"C": WON, "H": WON})
    assert "A check of S3 was unfair" not in second and f"- {K_SENTENCE}" in section(second, "Notes beside the answer")


def test_the_note_of_the_raw_checks_names_the_answer_without_h_when_only_that_differs(tasks):
    lines, won = passing(3, 6), {"C": WON, "H": WON}
    raw = [dict(x, outcome="incomplete") if x["arm"] == "C" else x for x in lines]
    text = text_of(lines, tasks, reviews=won, raw=with_h(raw))
    assert "On the raw checks" not in above(text)
    assert ("- On the raw checks the answer is the same. Without H it would be: drop path B, improve the skills."
            in section(text, "Notes beside the answer"))


def test_the_raw_lines_are_needed_for_a_final_answer_only(tasks):
    lines = passing(3, 6)
    with pytest.raises(decide.RuleError, match="--raw"):
        report.render(lines, str(tasks), 2, other="C", reviews={"C": WON, "H": WON})
    waiting = report.render(lines, str(tasks), 2, other="C")                                  # the reviews are missing
    assert "Answer:" not in waiting and "Without H" not in waiting and "B+ against P+" not in waiting
    assert H_SENTENCE in above(waiting)
    with pytest.raises(decide.RuleError, match="same arms"):
        text_of(lines, tasks, reviews={"C": WON, "H": WON}, raw=lines[1:])


# --- the rest ----------------------------------------------------------------------------------------------------------------

def test_the_parts_of_the_report(tasks):
    lines = stage2_lines()
    for x in lines:
        if x["arm"] == "C" and x["task"] == "L1" and x["run"] == 1:
            x["copied_share"] = 0.25
            x["calls"] = [call("L1-r1/brief", model=SONNET, words=900, skills=("eng-docs",)), call("L1-r1/work-h")]
    lines += [line("B+", t, r, failed=("price-right",), steps={"done": 1, "total": 3, "after_code_outside_code": ["docs"],
                                                            "dependents": {"offered": ["a", "b"], "accepted": ["a"]}})
              for t in TASKS for r in range(1, 5)]
    lines[0]["utilization"] = {"seven_day": 0.05, "five_hour": None}
    text = text_of(lines, tasks)
    assert text.startswith("# Round 3")
    assert "- B+: steps done 24 of 72; steps that saw the original code: 24 (docs); dependents offered 48, accepted 24" in text
    assert "C: copied share: mean 0.25, highest 0.25; longest reply of the strong model: 900 words" in text
    assert "above 0.10: C L1 run 1 (0.25)" in text
    assert "eng-docs (1 run)" in text
    assert "Weekly use: 0.05 at the first run, 0.10 at the last" in text
    assert "model time, calls added up" in text
    assert "Path B with a strong check was not tested." in text
    assert "C was chosen, and H was added, on 3 kinds of work only: those of S1, S2 and S3." in text
    assert "Failed attempts are counted only where a line holds them." in text
    for sentence in report.FIXTURE_RULES + report.cannot_say(PRACTICE, "C"):
        assert sentence in text
    assert "no lab evidence" in text and "moves no band" in text


def test_a_stub_report_says_so(tasks):
    lines = stage2_lines(stub=True)
    assert text_of(lines, tasks).startswith("# STUB")


# --- 9. a shared call --------------------------------------------------------------------------------------------------------

def test_a_shared_call_is_counted_once_in_the_money_and_in_full_in_each_arm(tasks):
    shared = call("L1-r1/work-h/turn-1", tokens=100_000)                       # 0.01 USD
    lines = [line(arm, "S1", 1, stage=1, calls=[shared]) for arm in ("P", "P+")]
    text = text_of(lines, tasks, stage=1, practice=("S1",))
    assert "Money really spent: 0.0100 to 0.0100 USD" in text
    assert "| P | 1 of 1 | 0.0100 to 0.0100 |" in text and "| P+ | 1 of 1 | 0.0100 to 0.0100 |" in text
    again = dict(shared, tokens=dict(shared["tokens"], input=200_000), requests=None)   # a repeated attempt
    text = text_of(lines + [line("P", "S1", 1, stage="trial", outcome="infrastructure", calls=[again])], tasks,
                   stage=1, practice=("S1",))
    assert "Money really spent: 0.0300 to 0.1100 USD" in text


# --- 10. the pairs -----------------------------------------------------------------------------------------------------------

@pytest.fixture
def graded(tmp_path, tasks):
    out = tmp_path / "out"
    lines = stage2_lines()
    for x in lines:
        home = out / "jobs" / f"{x['task']}-r{x['run']}" / {"P+": "x", "C": "y", "S": "z"}[x["arm"]]
        (home / "docs" / "help").mkdir(parents=True)
        (home / "docs" / "workbench" / "flows").mkdir(parents=True)
        (home / "docs" / "workbench" / "flows" / "pb.json").write_text("{}")
        (home / "hidden").mkdir()
        (home / "hidden" / "run.py").write_text("secret")
        (home / ".git").mkdir()
        (home / ".git" / "HEAD").write_text("x")
        (home / ".gitignore").write_text("docs/*\n")
        (home / "__pycache__").mkdir()
        (home / "__pycache__" / "a.pyc").write_text("x")
        (home / "docs" / "old.md").write_text("old\n")                          # unchanged; gone.md is deleted
        (home / "docs" / "help" / "credit.md").write_text(f"see {home}/docs and {out}/jobs\n")
        (home / "app.py").write_text("x = 1\n")
        x["graded_dir"] = str(home)
    results = out / "runs.jsonl"
    results.write_text("".join(json.dumps(x) + "\n" for x in lines))
    return results


def pairs(results, tasks, folder, seed=5):
    assert report.main(["--results", str(results), "--tasks", str(tasks), "--pairs", str(folder), "--arm", "C",
                        "--seed", str(seed)]) == 0


def files_of(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


def test_the_pairs(graded, tasks, tmp_path):
    pairs(graded, tasks, tmp_path / "one")
    pairs(graded, tasks, tmp_path / "two")
    one = files_of(tmp_path / "one")
    assert one == files_of(tmp_path / "two")                                    # the same seed, the same pairs
    review = files_of(tmp_path / "one" / "review")
    assert len({name.split("/")[0] for name in review}) == 18
    assert {n for n in review if n.startswith("pair-01/")} == {
        "pair-01/request.md", "pair-01/A/docs/help/credit.md", "pair-01/A/extra/app.py", "pair-01/A/deleted.txt",
        "pair-01/B/docs/help/credit.md", "pair-01/B/extra/app.py", "pair-01/B/deleted.txt",
        "pair-01/A/extra/.gitignore", "pair-01/B/extra/.gitignore"}       # the driver writes none: one there is a model's
    assert review["pair-01/A/deleted.txt"] == b"docs/gone.md\n"
    assert review["pair-01/A/docs/help/credit.md"] == b"see <run>/docs and <run>/jobs\n"
    assert not any(b"P+" in body or str(tmp_path).encode() in body for body in review.values())
    sides = json.loads(one["sides.json"])
    assert sides["arm"] == "C" and len(sides["pairs"]) == 18
    assert sorted({(p["task"], p["A"] != p["B"]) for p in sides["pairs"].values()}) == [(t, True) for t in TASKS]
    assert {p["A"] for p in sides["pairs"].values()} == {"C", "P+"}
    answers = {name: ("A" if p["A"] == "C" else "B") for name, p in sides["pairs"].items()}
    assert decide.load_review("C", answers, sides) == {"arm": 18, "pp": 0, "equal": 0}
    pairs(graded, tasks, tmp_path / "three", seed=6)
    assert files_of(tmp_path / "three")["sides.json"] != one["sides.json"]


def test_pairs_need_three_repetitions_and_an_empty_folder(graded, tasks, tmp_path, capsys):
    (tmp_path / "full").mkdir()
    (tmp_path / "full" / "x").write_text("x")
    args = ["--results", str(graded), "--tasks", str(tasks), "--arm", "C", "--seed", "1", "--pairs"]
    assert report.main(args + [str(tmp_path / "full")]) == 2
    lines = [x for x in map(json.loads, graded.read_text().splitlines()) if x["run"] <= 2]
    graded.write_text("".join(json.dumps(x) + "\n" for x in lines))
    assert report.main(args + [str(tmp_path / "new")]) == 2
    assert "3 repetitions" in capsys.readouterr().err


def test_the_short_calls_and_the_other_costs_are_named(tasks):
    lines = stage2_lines() + no_b_plus()
    lines += [line(arm, t, r, failed=("price-right",)) for arm in ("P+", "C") for t in TASKS for r in range(5, 9)]
    for x in lines:
        if x["arm"] == "P+":
            x["calls"][0]["requests"] = None
        if x["arm"] == "C":
            x["calls"] = [call(f"{x['task']}-r{x['run']}/H", tokens=6000)]
    of_s = [x["calls"][0] for x in lines if x["arm"] == "S"]
    of_s[0]["tokens"]["output"] = 7
    text = text_of(lines, tasks, reviews={"C": {"arm": 18, "pp": 0, "equal": 0}})
    assert "C at 4 repetitions: with the costs taken the other way" in text
    assert "1 short in output only, 0 with a missing request" in text
    of_s[0]["tokens"]["input"] = 2000
    assert "0 short in output only, 1 with a missing request" in text_of(lines, tasks)


def test_the_practice_tasks_used_are_named():
    assert report.cannot_say(("S1", "S2"))[-1].endswith("chosen on 2 kinds of work only: those of S1 and S2.")
