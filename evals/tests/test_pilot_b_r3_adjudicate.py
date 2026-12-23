"""The reading of misread checks of round 3 (evals/pilots/path-b/round-3/adjudicate.py). Offline: made-up tasks, the hidden
checks run on this machine, no model.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_pilot_b_r3_adjudicate.py
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROUND = Path(__file__).resolve().parents[1] / "pilots" / "path-b" / "round-3"
_spec = importlib.util.spec_from_file_location("pilot_b_r3_adjudicate_under_test", ROUND / "adjudicate.py")
adj = importlib.util.module_from_spec(_spec)
sys.modules["pilot_b_r3_adjudicate_under_test"] = adj
_spec.loader.exec_module(adj)
drive, decide, report = adj.drive, adj.decide, adj.report

TEXT = [f"t{i}" for i in range(8)]                                  # critical checks that read a file a person writes
CHECKS = ([{"id": i, "text": f"docs/help/{i}.md says the limit is 150 euros", "kind": "fact", "critical": True, "reads": "text"}
           for i in TEXT]
          + [{"id": "code", "text": "the code runs", "kind": "code", "critical": True, "reads": "other"},
             {"id": "extra", "text": "a note", "kind": "carried", "critical": False}])
RUNNER = """import json, os
def read(p):
    return open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
got = {f"t{i}": "150 euros" in read(f"docs/help/t{i}.md") for i in range(8)}
got["code"] = os.path.isfile("shop/credit.py")
got["extra"] = True
print(json.dumps({"checks": got}))
"""
HARD = ["t0", "t1", "t2", "t3", "t4", "t5"]


def local(argv, root, *, cwd=None, network="none", timeout=None):
    done = subprocess.run([sys.executable if a == "python3" else a for a in argv], cwd=cwd or root, capture_output=True,
                          text=True, timeout=timeout)
    return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr, "timed_out": False}


def put(root, files):
    for rel, body in files.items():
        path = Path(root, rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")


def make_task(tasks, name, hard=HARD):
    home = tasks / name
    put(home / "fixture", {"docs/help/index.md": "the pages\n", "shop/credit.py": "LIMIT = 150\n", "docs/workbench/x.md": "no\n"})
    put(home / "hidden", {"run.py": RUNNER})
    put(home / "review" / "thin", {f"docs/help/{i}.md": "the limit is a hundred\n" for i in TEXT})
    put(home / "review" / "other-words", {f"docs/help/{i}.md": "the limit is 150 euros, said otherwise\n" for i in TEXT})
    put(home, {"task.json": json.dumps({"request": "Write the help pages.", "deliverables": ["docs/help/t0.md"]}),
               "key.json": json.dumps({"checks": CHECKS, "hard_wrong": hard})})


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(drive.lab, "run_command", local)
    tasks = tmp_path / "tasks"
    for name in ("T1", "T2"):
        make_task(tasks, name)
    lines = []

    def line(arm, task="T1", run=1, stage=1, failed=(), body=None, outcome=None):
        files = {"docs/help/index.md": "the pages\n", "shop/credit.py": "LIMIT = 150\n", "docs/workbench/x.md": "no\n",
                 "docs/help/t0.md": "The credit limit of a customer is one hundred and fifty euros.\nShort one.\n",
                 "docs/help/new.md": "A page of " + arm + " that is new.\n", **(body or {})}
        graded = tmp_path / "out" / "runs" / f"{task}-r{run}" / f"{arm}-{stage}"
        put(graded, files)
        checks = {c["id"]: c["id"] not in failed for c in CHECKS}
        critical = [c["id"] for c in CHECKS if c["critical"]]
        passed = sum(checks[i] for i in critical)
        got = {"stage": stage, "arm": arm, "task": task, "run": run, "attempt": 1, "cause": "ok",
               "outcome": outcome or ("completed" if passed == len(critical) else "incomplete"), "checks": checks,
               "critical": {"passed": passed, "total": len(critical)}, "rounds": [dict(checks)], "graded_dir": str(graded),
               "calls": [], "stub": True,
               "steps": {"done": 2, "total": 3, "after_code_outside_code": [], "dependents": {"offered": [], "accepted": []}}
               if arm in ("B", "B+", "D") else None, "questions": 0, "releases": 0, "repair": None, "loops": 0,
               "ended": None, "copied_share": None, "utilization": {"seven_day": None, "five_hour": None}}
        lines.append(got)
        return got

    class World:
        results = tmp_path / "out" / "runs.jsonl"
        written = tmp_path / "out" / "runs-adjudicated.jsonl"
        root = tmp_path
        packs = 0

        def save(self):
            self.results.parent.mkdir(exist_ok=True)
            self.results.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")

        def pack(self, *more, stage=1, seed=7, code=0):
            self.save()
            self.packs += 1
            out = self.root / f"pack{self.packs}"
            assert adj.main(["pack", "--results", str(self.results), "--stage", str(stage), "--tasks", str(tasks), "--out",
                             str(out), "--seed", str(seed), *more]) == code
            return out

        def apply(self, *packs, stage=1, more=()):
            return adj.main(["apply", "--results", str(self.results), "--stage", str(stage), "--tasks", str(tasks), "--packs",
                             ",".join(str(p) for p in packs), "--write", str(self.written), *more])

        def adjudicated(self):
            return {(x["arm"], x["task"], x["run"]): x for x in decide.read_jsonl(self.written)}

        def decisions(self):
            path = self.results.parent / "decisions.jsonl"
            return decide.read_jsonl(path) if path.exists() else []

    made = World()
    made.line, made.tasks, made.lines = line, tasks, lines
    return made


def cases(pack):
    return json.loads(Path(pack, "cases.json").read_text(encoding="utf-8"))["cases"]


def answer(pack, real="right", wrong=0, right_called_wrong=0, quote="one hundred and fifty euros.", file="asked/docs/help/t0.md",
           skip=None):
    """The answers of a reader: `real` for the real checks, the first `wrong` wrong controls called right."""
    got, left, denied = {}, wrong, right_called_wrong
    for name, case in sorted(cases(pack).items()):
        for neutral in sorted(case["checks"]):
            verdict = {"real": real, "wrong": "wrong", "right": "right"}[case["kind"]]
            if case["kind"] == "wrong" and left:
                verdict, left = "right", left - 1
            if case["kind"] == "right" and denied:
                verdict, denied = "wrong", denied - 1
            if (name, neutral) != skip:
                got.setdefault(name, {})[neutral] = {"verdict": verdict, "file": file, "quote": quote, "note": ""}
    Path(pack, "answers.json").write_text(json.dumps(got), encoding="utf-8")


def test_a_turned_check_completes_a_run_and_a_failed_other_check_keeps_it_open(world, capsys):
    world.line("P", failed=("t1", "t2"))
    world.line("K", run=2, failed=("t1", "code"), body={"docs/help/index.md": "the pages of two\n"})
    pack = world.pack()
    answer(pack)
    assert world.apply(pack) == 0
    got = world.adjudicated()
    p, k = got[("P", "T1", 1)], got[("K", "T1", 2)]
    assert p["outcome"] == "completed" and p["critical"]["passed"] == 9 and p["turned"] == ["t1", "t2"]
    assert p["rounds"][-1]["t1"] is True and p["checks"]["t2"] is True
    assert k["outcome"] == "incomplete" and k["checks"]["code"] is False and k["turned"] == ["t1"]
    assert "P" in capsys.readouterr().out


def test_stage_2_reads_only_runs_whose_failed_checks_are_all_text(world):
    world.line("P+", stage=2, failed=("t1", "code"))
    world.line("H", stage=2, failed=tuple(TEXT[1:6]), body={"docs/help/index.md": "other\n"})
    pack = world.pack(stage=2)
    real = [c for c in cases(pack).values() if c["kind"] == "real"]
    assert len(real) == 1 and sorted(real[0]["checks"].values()) == TEXT[1:6]


@pytest.mark.parametrize("quote, file, turned", [
    ("one hundred and fifty euros.", "asked/docs/help/t0.md", True),
    ("a passage that stands nowhere in it", "asked/docs/help/t0.md", False),
    ("one hundred and fifty euros.", "asked/docs/help/gone.md", False),
    ("fifty", "asked/docs/help/t0.md", False),
    ("Short one.", "asked/docs/help/t0.md", True),
    ("one hundred and fifty euros.", "../cases.json", False),
])
def test_right_counts_only_with_a_quote_that_is_there(world, quote, file, turned):
    world.line("P", failed=("t1",))
    pack = world.pack()
    answer(pack, quote=quote, file=file)
    assert world.apply(pack) == 0
    assert world.adjudicated()[("P", "T1", 1)]["checks"]["t1"] is turned
    assert [x["verdict"] for x in world.decisions()] == ["right" if turned else "wrong"]


def test_a_batch_is_void_at_2_of_12_and_not_at_1(world, capsys):
    world.line("P", failed=("t1",))
    world.line("P", task="T2", failed=("t1",))
    pack = world.pack()
    assert sum(len(c["checks"]) for c in cases(pack).values() if c["kind"] == "wrong") == 12
    answer(pack, wrong=1)
    assert world.apply(pack) == 0 and len(world.decisions()) == 2
    world.results.parent.joinpath("decisions.jsonl").unlink()
    answer(pack, wrong=2)
    other = world.pack(seed=8)
    answer(other, wrong=2)
    assert world.apply(other) == 1 and world.decisions() == []
    assert "void" in capsys.readouterr().out


def test_a_batch_with_few_wrong_controls_is_void_at_1_and_twice_void_leaves_the_raw_result(world, capsys):
    for name in ("T1", "T2"):
        make_task(world.tasks, name, hard=["t0", "t1"] if name == "T1" else ["t2", "t3", "t4"])
    world.line("P", failed=("t1",))
    world.line("P", task="T2", failed=("t1",))
    pack = world.pack()
    assert sum(len(c["checks"]) for c in cases(pack).values() if c["kind"] == "wrong") == 5
    answer(pack, wrong=1)
    assert world.apply(pack) == 1 and not world.written.exists()
    assert world.apply(pack) == 1 and world.decisions() == []              # the same void batch counts once
    assert "--retry" in capsys.readouterr().out
    world.pack(code=2)                                                      # without --retry
    world.pack("--retry", code=2)                                           # the same seed: the same order
    again = world.pack("--retry", seed=9)
    answer(again, wrong=1)
    assert world.apply(again) == 0 and world.decisions() == []
    assert "the raw result decides" in capsys.readouterr().out
    assert world.adjudicated()[("P", "T1", 1)]["outcome"] == "incomplete"
    out = world.pack("--retry", seed=10)
    assert not out.exists() and "No case" in capsys.readouterr().out


def test_a_second_look_packs_only_what_is_new_and_equal_projects_make_one_case(world):
    same = {"docs/help/new.md": "the same\n"}
    world.line("P", failed=("t1",), body=same)
    world.line("P+", failed=("t1",), body=same)
    pack = world.pack()
    assert [len(c["runs"]) for c in cases(pack).values() if c["kind"] == "real"] == [2]
    answer(pack)
    assert world.apply(pack) == 0
    before = world.decisions()
    world.line("K", run=2, failed=("t1", "t2"), body={"docs/help/new.md": "a third\n"})
    second = world.pack(seed=8)
    real = [c for c in cases(second).values() if c["kind"] == "real"]
    assert len(real) == 1 and real[0]["runs"] == [["K", "T1", 2]]
    answer(second, real="wrong")
    assert world.apply(second) == 0
    assert world.decisions()[:len(before)] == before
    assert world.adjudicated()[("P", "T1", 1)]["outcome"] == "completed"
    assert world.pack(seed=11).exists() is False


@pytest.mark.parametrize("break_it", ["a case", "a check", "the file"])
def test_an_unfinished_reading_is_refused(world, break_it):
    world.line("P", failed=("t1",))
    pack = world.pack()
    answer(pack)
    path = Path(pack, "answers.json")
    if break_it == "the file":
        path.unlink()
    else:
        got = json.loads(path.read_text(encoding="utf-8"))
        name = sorted(got)[0]
        if break_it == "a case":
            del got[name]
        else:
            del got[name][sorted(got[name])[0]]
        path.write_text(json.dumps(got), encoding="utf-8")
    assert world.apply(pack) == 2 and world.decisions() == [] and not world.written.exists()


def test_apply_refuses_to_write_while_a_run_still_needs_reading(world):
    world.line("P", failed=("t1",))
    pack = world.pack()
    answer(pack)
    world.line("K", failed=("t2",), body={"docs/help/new.md": "later\n"})
    world.save()
    assert world.apply(pack) == 1 and not world.written.exists()


def test_infrastructure_lines_and_the_other_stage_are_copied_as_they_are(world):
    world.line("P", failed=("t1",))
    infra = world.line("H", failed=("t1",), outcome="infrastructure")
    other = world.line("P+", stage=2, failed=("t1",))
    pack = world.pack()
    answer(pack)
    assert world.apply(pack) == 0
    got = world.adjudicated()
    assert got[("H", "T1", 1)] == infra and got[("P+", "T1", 1)] == other


def test_the_pack_names_no_arm_and_no_run_path_and_the_seed_fixes_it(world):
    world.line("P", failed=("t1",), body={"docs/help/at.md": "written at " + str(world.root / "out") + "/runs\n"})
    pack, same = world.pack(), world.pack()

    def shown(folder):
        return {p.relative_to(folder).as_posix(): p.read_text(encoding="utf-8")
                for p in Path(folder, "review").rglob("*") if p.is_file()}

    assert shown(pack) == shown(same)
    text = "\n".join(shown(pack).values()) + " ".join(shown(pack))
    assert str(world.root / "out") not in text and "T1-r1" not in text and "docs/workbench/x.md" not in text
    assert '"arm"' not in text and "<run>/runs" in text
    real = next(n for n, c in cases(pack).items() if c["kind"] == "real")
    files = {k for k in shown(pack) if k.startswith(f"review/{real}/project/")}
    assert f"review/{real}/project/asked/docs/help/t0.md" in files
    assert f"review/{real}/project/extra/docs/help/new.md" in files
    assert f"review/{real}/project/unchanged/shop/credit.py" in files
    asked = json.loads(shown(pack)[f"review/{real}/checks.json"])
    assert asked == [{"id": "c1", "text": "docs/help/t1.md says the limit is 150 euros"}]
    assert "right" in shown(pack)["review/READER.md"] and Path(pack, "cases.json").is_file()


def test_a_wrong_control_that_passes_is_an_error(world, capsys):
    put(world.tasks / "T1" / "review" / "thin", {"docs/help/t0.md": "150 euros\n"})
    world.line("P", failed=("t1",))
    world.pack(code=2)
    assert "t0" in capsys.readouterr().err


def test_per_arm_numbers_of_stage_2_wait_for_the_final_look(world, capsys):
    world.line("H", stage=2, failed=("t1",))
    pack = world.pack(stage=2)
    answer(pack)
    assert world.apply(pack, stage=2) == 0
    said = capsys.readouterr().out
    assert "wrong controls" in said and "1 checks read" in said                # counts of the batch
    assert "H " not in said and "T1" not in said and "completed" not in said
    assert world.apply(pack, stage=2, more=["--final"]) == 0
    assert "H " in capsys.readouterr().out
    world.line("K", stage=2, failed=("t2",), body={"docs/help/new.md": "later\n"})
    world.save()
    assert world.apply(pack, stage=2) == 1
    out = capsys.readouterr()
    assert "1 runs still need reading" in out.err and "K" not in out.err and "T1" not in out.out + out.err


def test_near(world, tmp_path):
    ten = [{"id": f"c{i}"} for i in range(10)]
    lines = [{"arm": "P", "outcome": "incomplete", "cause": "x", "critical": {"passed": n, "total": len(ten)}} for n in (9, 8)]
    lines.append({"arm": "H", "outcome": "infrastructure", "cause": "infra", "critical": {"passed": 0, "total": 10}})
    lines.append({"arm": "K", "outcome": "incomplete", "cause": "x", "critical": {"passed": 8, "total": 9}})
    source, out = tmp_path / "r.jsonl", tmp_path / "near.jsonl"
    source.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    assert adj.main(["near", "--results", str(source), "--write", str(out)]) == 0
    assert [x["outcome"] for x in decide.read_jsonl(out)] == ["completed", "incomplete", "infrastructure", "incomplete"]


def test_the_rules_and_the_report_run_on_the_written_file(world):
    for arm in ("P", "P+", "C", "K", "L", "H", "D", "B", "B+", "S"):
        for task in ("T1", "T2"):
            world.line(arm, task=task, failed=("t1",) if arm in ("P", "H") else ())
    pack = world.pack()
    answer(pack)
    assert world.apply(pack) == 0
    lines = decide.read_jsonl(world.written)
    result = decide.stage1(lines, runs_of={"*": 1}, practice=("T1", "T2"), stub=True)
    assert result
    assert "stage 1" in report.render(lines, str(world.tasks), 1, practice=["T1", "T2"])


def test_adjudicate_is_frozen():
    assert "adjudicate.py" in drive.FROZEN


@pytest.mark.parametrize("h_failed, said", [((), True), (("t1", "t2"), False)])
def test_stage_1_says_that_it_chose_by_cost_when_the_scores_are_close(world, h_failed, said):
    for arm in ("P", "P+", "C", "K", "L", "H", "D", "B", "B+", "S"):
        for task in ("T1", "T2"):
            world.line(arm, task=task, failed=h_failed if arm == "H" else ())
    got = decide.stage1(world.lines, runs_of={"*": 1}, practice=("T1", "T2"), stub=True)
    text = report.render(world.lines, str(world.tasks), 1, practice=["T1", "T2"])
    assert any("chose by cost" in x for x in got["sentences"].values()) is said
    assert ("chose by cost" in text) is said


def test_after_a_good_retry_new_runs_are_packed_without_retry(world):
    world.line("P", failed=("t1",))
    pack = world.pack()
    answer(pack, wrong=2)
    assert world.apply(pack) == 1
    again = world.pack("--retry", seed=9)
    answer(again)
    assert world.apply(again) == 0
    world.line("K", failed=("t2",), body={"docs/help/new.md": "later\n"})
    assert [c["runs"] for c in cases(world.pack(seed=10)).values() if c["kind"] == "real"] == [[["K", "T1", 1]]]


def test_a_stage_with_no_wrong_control_is_not_read(world, capsys):
    for name in ("T1", "T2"):
        make_task(world.tasks, name, hard=[])
    world.line("P", failed=("t1",))
    assert not world.pack(code=2).exists()
    assert "no wrong control" in capsys.readouterr().err


def test_twelve_wrong_controls_are_spread_over_the_tasks_of_the_batch(world):
    world.line("P", failed=("t1",))
    world.line("P", task="T2", failed=("t1",))
    wrong = [c for c in cases(world.pack()).values() if c["kind"] == "wrong"]
    assert sorted((c["task"], len(c["checks"])) for c in wrong) == [("T1", 6), ("T2", 6)]
    make_task(world.tasks, "T1", hard=TEXT)
    make_task(world.tasks, "T2", hard=TEXT)
    wrong = [c for c in cases(world.pack()).values() if c["kind"] == "wrong"]
    assert sorted((c["task"], len(c["checks"])) for c in wrong) == [("T1", 6), ("T2", 6)]


@pytest.mark.parametrize("file, turned", [("deleted.txt", False), ("../cases.json", False)])
def test_only_a_file_of_the_project_can_be_quoted(world, file, turned):
    line = world.line("P", failed=("t1",))
    Path(line["graded_dir"], "shop", "credit.py").unlink()
    pack = world.pack()
    answer(pack, file=file, quote="shop/credit.py" if file == "deleted.txt" else '"kind": "wrong",')
    assert world.apply(pack) == 0 and world.adjudicated()[("P", "T1", 1)]["checks"]["t1"] is turned


def test_apply_counts_right_answers_with_no_valid_quote_and_right_controls_called_wrong(world, capsys):
    world.line("P", failed=("t1",))
    pack = world.pack()
    answer(pack, file="project/asked/docs/help/t0.md", right_called_wrong=1)
    assert world.apply(pack) == 0
    out = capsys.readouterr().out
    assert "1 of 2 right controls called wrong" in out and "1 of real cases, 1 of right controls" in out


def test_a_decision_is_never_written_twice(world):
    world.line("P", failed=("t1",))
    pack, other = world.pack(), world.pack(seed=8)
    answer(pack)
    answer(other, real="wrong")
    assert world.apply(pack, other) == 0
    assert [x["verdict"] for x in world.decisions()] == ["right"]
    assert world.apply(other) == 0 and len(world.decisions()) == 1


def test_the_seed_draws_the_order_of_the_cases(world):
    world.line("P", failed=("t1",))
    world.line("P", task="T2", failed=("t1",))
    orders = {tuple((c["kind"], c["task"]) for _n, c in sorted(cases(world.pack(seed=s)).items())) for s in range(6)}
    assert len(orders) > 1
