# Path B pilot

## Purpose

- The pilot answers one question (`PILOT-SPEC` section 1): does a process compiled by code help Haiku 5.5 finish complex work that spans several areas, compared with the same skills organised by the model itself?
- It writes no lab evidence and moves no band; it sits outside the measurement fingerprint, and its provenance cannot be checked.
- Its tests live in `evals/tests/test_pilot_b_*.py`, where CI collects them.

## Layout

```
evals/pilots/path-b/
  README.md               purpose, layout, the compile's command; GB3 adds "Running the pilot"
  compile.py              the frozen compile: targets, pick prompt and parser, closure, flow file
  preset_fixes.json       the corrected order and texts of build-feature
  RULE.md                 the committed decision rule (GB1)
  tasks/T1 ... T5/        task.json, key.json, assertions.json, expected.json, fixture/, hidden/ (GB1)
  drive.py arms.py decide.py report.py   the driver, the arms' calls, the rule, the report (GB3)
  results/ report.md      the real run (GB4)
```

## The compile

```
python3 evals/pilots/path-b/compile.py --project <dir> [--pick <id>]... [--accept <skill>]... [--name <flow>] [--targets] [--prompt --request <text>]
```

- `--targets` prints the closed list; `--prompt --request` prints the pick prompt; otherwise the picks are compiled and the flow file and its report are printed. A refusal prints `Error: <code>: <message>` and exits 3; a usage error exits 2.
- Target kinds, in this order: `preset:<flow>` (a whole flow), `doc:<path>` (a document), `doc:<path>#<heading>` (one section), `new:<template>=<slug>` (a new document).
- **Frozen once merged.** After the merge of GB2, no commit changes `compile.py` or `preset_fixes.json`; the merge commit is the freeze commit that `RULE.md` names. A later bug is reported, never fixed in place.
- Departures from the task doc, ruled by the supervisor:
  - `view_of` returns a fourth key, `flows`: the parsed project flow files, which `targets` needs because `view["files"]` holds only hashes.
  - A `new:` pick that binds into a preset node also binds its own placeholder to its slug in that node.
  - A pulled node binds `<feature>`, `<task>` and `<change>` to the process slug.
  - The picks are put in the order of the target list, and the tasks are ordered by what each needs (ties: list order); `order-conflict` is only a true cycle; `unmet-row` is raised when nothing provides a required group.
  - `AGENTS.md` and other paths outside `docs/` are not targets (`unknown-target`); `preset:design` is excluded; a dependent that would be refused when accepted is not offered (`report.dependents_refused`); a heading with " — " round-trips through `parse_pick`.
  - A preset with a skill outside the default pack is dropped; a project flow with a workbench flow's name is shadowed and listed in `report.shadowed`; an invalid flow name raises `bad-slug`; `required_cells` is public.
  - A pulled node binds its placeholders to the path it was pulled for. Each offered dependent is test-compiled alone, so accepting several together can still be refused (for example over the limit of 12 tasks); the shapes' full offered sets are tested.
  - `document-before-code-writes-tracked` means a non-code node that writes a tracked path and is not a transitive dependant of every code node; the compile adds no edge.

## Running the pilot

Every command runs from a clean worktree of the pilot branch, never from the live main checkout. The out folder must be absolute, outside the checkout, and empty or absent; each arm run has a folder of its own in it, and nothing is written in the checkout.

**The token.** The runner reads `CLAUDE_CODE_OAUTH_TOKEN` only through the existing pass-env path. If the variable is missing, it refuses with a clear message naming it. It never prints or stores the token.

**Stub validation** (no model call, no token; it needs Docker and the eval image, because the runtime takes change sets and runs the hidden checks in the container). The stub refuses to start while `CLAUDE_CODE_OAUTH_TOKEN` is set, which proves that it makes no model call. It replaces the pick, the skill runs, the P turns and the grading, and the runtime's lookup of a key; the compile, the runtime's operations, the change sets, the hidden checks, the decision and the report are the real ones.

```
python3 evals/pilots/path-b/drive.py --stub --arms B,P --runs 1 --jobs 3 --out <abs dir>
python3 evals/pilots/path-b/report.py --results <abs dir>/runs.jsonl --stub
```

**Real run** (the maintainer's to start, after he sets the token himself; never a builder or the supervisor). The preflight checks the key, the eval image, a clean checkout and that each task's expected compile still equals what the frozen compile gives.

```
uv run --with keyring==25.7.0 python3 evals/pilots/path-b/drive.py --preflight
uv run --with keyring==25.7.0 python3 evals/pilots/path-b/drive.py --arms B,P --runs 3 --jobs 3 --out "$HOME/.local/share/openhora/pilots/path-b/$(date +%Y%m%d-%H%M%S)"
```

Arm R, today's runtime, is **refused on a real run** (`--arms R` exits 2 with a message, before any preflight): it has no per-node spend cap (today's flows carry no `max_cost_usd`, and on the subscription the runtime sets none) and no path for a question the router asks. It needs its own caps and its own question path first. Its code stays in `drive.py` for that day, and the stub does not cover it.

**The scripted person.** A key entry's pattern is matched against the question text before its first `?`; a `Recommended:` tail never takes part, and entries are tried in key order. In arm P the key's `end_question` (the pull request's gate line) is read only when no key entry answers the turn's lines. A deliverable marked `"must_change": true` in `task.json` counts as `deliverable-missing` when its content hash equals the fixture's.

Arm P has no `blocked` ending: its endings come from the first classifier (no facts, PILOT-SPEC 6.3), so a turn that names a missing input is a question when it asks, answered when the key fits. A `key.json` that holds `must_change` is refused (the flag belongs on a deliverable of `task.json`).

**Stopping.** Ctrl-C, SIGTERM or SIGHUP on `drive.py` sends SIGTERM to each child's process group (each child ends its own containers), waits 30 seconds, sends SIGKILL to what is left, collects what the children wrote and exits 130.

**Spend.** One arm run (arm, task, run) is capped at 4.00 USD, retries included. The driver counts every attempt's cost: what each contained run reported (the attempts the lab set aside included), and the run's own cap for a run with no token count and no report. An arm run that fails on infrastructure and is run again carries what its earlier attempts spent (`--spent-before`); a re-run that starts at the cap ends at once as `incomplete/capped`. A stop at a run's own spend limit is `incomplete/capped` in both arms and is never run again: the lab's own retries are off for the pilot's contained runs (`retries` 0), so a transient adapter failure costs a re-run of the whole arm run by the driver (at most `--max-infra` times), never an unseen repeat inside one run. The pick call has a 1.00 USD cap and, on the account limit, starts the pause every runner of the machine reads.

**Resuming** (`--resume`). A run that stops before its end (exit 4, 5 or 130, or a machine that went down) is continued in its own out folder, with the same arms and the same flags: `python3 evals/pilots/path-b/drive.py [--stub] --arms B,P --runs 3 --jobs 3 --out <the existing folder> --resume`. The folder must have been made by this model and these arms, in the same stub mode: `drive.json` in it records them, and the result lines say for a folder with no such file; any difference exits 2 and starts nothing. A folder made on another commit is resumed only when that commit is in this clone and `compile.py`, `preset_fixes.json`, `RULE.md` and every file under `tasks/` are byte-identical between it and this checkout; one line names both commits, and each new result line carries its own commit. Otherwise it exits 2. Then, for each (arm, task, run):
- one with a counted line, or an `incomplete` or `completed` one, is skipped;
- one whose last attempt failed on infrastructure continues at the next attempt number, under the same `--max-infra` limit, carrying what it spent (its `spent.json`);
- one whose last attempt left a folder and no line (a child that crashed) is started again as the next attempt, carrying its `spent.json`, or the whole 4.00 USD cap when there is none;
- one that was never started begins at attempt 1.
It is for the same task, run and arm lists as the first run; `--resume` does not go with `--one`.

**A node that cannot start.** When the runtime cannot start a node of the compiled plan (for example a skill with no runtime manifest), the arm run of B ends as the counted result `incomplete/node-failed`: the compile gave a plan the runtime cannot run, which is a property of path B, never a crash and never infrastructure. Any other runtime error still crashes the child (exit 5).

**What the driver leaves open.** An `effect` is never approved or rejected, and neither is an `acceptance` (the backlog's tasks, proposed when its review is released): both stay open, resolve nothing and are counted once as an interruption of their kind. Some failed nodes of B are counted results, `incomplete/node-failed`: see `round-2/RULE.md` section 7.

**The out folder** holds `drive.json` (what made the folder, for `--resume`), `runs.jsonl` (one line per arm run attempt, sorted by arm, task, run and attempt), `questions.jsonl` (every question the scripted person met), `lines/` and `questions/` (what each child wrote), `logs/` (each child's output) and `runs/<arm>-<task>-r<run>-a<attempt>/` (the project, the runtime's data and every contained run). Then the results are copied and the report is written:

```
cp <out>/runs.jsonl <out>/questions.jsonl evals/pilots/path-b/results/
python3 evals/pilots/path-b/report.py --results evals/pilots/path-b/results/runs.jsonl --questions evals/pilots/path-b/results/questions.jsonl --write evals/pilots/path-b/report.md
```

**Exit codes of `drive.py`:** 0 done; 2 a usage error or a refused preflight (the message names what to fix and never holds a value); 4 an arm run failed on infrastructure more than `--max-infra` times (it is run again up to that many times, and is never counted); 5 a child crashed (an arm run that wrote no result line; its last 40 stderr lines are printed). A run that fails in the model's work is a counted result, never an exit code.

The first round's results and report are in `results/round-1/` (`runs.jsonl`, `questions.jsonl`, `report.md`).

The rule is `decide.py` (PILOT-SPEC section 7); `report.py` applies it only when each of B and P has exactly the 15 counted lines of tasks T1 to T5 and runs 1 to 3.

## Round 2

`drive.py` runs round 2 only (PILOT-R2-SPEC). Where this section and the text above differ, this section holds for the current driver.

**Where round 2's files are.** `round-2/compile.py` (the compile, with its repair prompt, named documents and hidden presets), `round-2/preset_fixes.json`, `round-2/RULE.md` (the committed rule, which a real run needs: `drive.py` refuses without it, with the message "round-2/RULE.md is not committed") and `round-2/tasks/` (T1 to T5, then the held-out tasks H1 to H4). The driver reads no file of round 1. Round 1 is reproduced from its published results commit `357b218e`, never by an option; `3ad0848f` was only its compile freeze.

**What changed in the driver.** B makes one repair pick after a refused pick or compile, and its line's `pick` holds `ids`, `first_ids`, `first_refusal`, `repaired`, `accurate`, `skills_match`, `hidden` and `documents`. A `git status` line (`?? path`) is never a question, and, while `OFFERS_ASK` holds, a closing offer such as "Tell me if you want me to do that" is an asked line in both arms. A reply the first classifier left `unclassified` is answered when the key answers one of its asked lines: a review in B, a turn in P. A held-out task whose expected compile is refused has `expected.json` `{"refused": {"code", "message"}}` and a `key.json` `p_skills`, the skills P gets; arm R refuses it. P's lines carry `skills_loaded`.

**The rule and the report.** `decide.py` scales with N: F = N // 2 + 1 and M = ceil(N / 5), with the held-out rules 1b and 1c while `HELD_RULES` holds. With N = 15 it is round 1's rule exactly. `report.py` computes it when each of B and P has 3 counted lines for every task of `round-2/tasks`, prints the rule's lines with their numbers, and splits each arm into the original tasks (T*) and the held-out ones (H*), by cause, with `unanswered-question` on its own line.

**The pick rehearsal (`--pick-only`), for the maintainer alone.** It runs the pick and its repair pick for each task and run, in a copy of the fixture, with no runtime project, no grading and no `runs.jsonl`, and writes `<out>/picks.jsonl`. Each call is capped at 0.05 USD, and `--max-usd` (default 1.00) bounds all of them: a call reserves its cap under a file lock before it starts, and when the next call would pass the bound the command stops, prints the cap message and exits 4. The bound has one limit that code cannot remove: the 0.05 USD cap of a call is checked by the model's tool after a turn, so a call can cost more than it reserved. Once one has, no new call starts, and the total can pass `--max-usd` by at most the overrun of the calls already in flight (at most `--jobs` of them, each by what it cost past its cap). An overrun ends the command with its own message and exit 4, even when the total stays under the cap. The bound is per run of the command: after a crash or a stop, run again in a new `--out` with `--spent-before` set to what `<out>/picks/spent.json` shows as spent plus reserved, so that the total across runs stays under the cap. Nobody else runs it, and nobody runs `drive.py` without `--stub`:

```
uv run --with keyring==25.7.0 python3 evals/pilots/path-b/drive.py --pick-only --runs 5 --tasks T1,T2,T3,T4,T5 --jobs 3 --max-usd 1.00 --out <folder outside the checkout>
```

**The real run** is the command of `tasks/R2-RUN.md` step 2, started by the maintainer:

```
uv run --with keyring==25.7.0 python3 evals/pilots/path-b/drive.py --arms B,P --runs 3 --jobs 3 --out "$HOME/.local/share/openhora/pilots/path-b/r2-$(date +%Y%m%d-%H%M%S)"
```

Its results go to `evals/pilots/path-b/results/round-2/`.

**Resuming.** `--resume` needs the frozen files unchanged between the run's commit and this checkout: `round-2/compile.py`, `round-2/preset_fixes.json`, `round-2/RULE.md`, every file under `round-2/tasks/`, and `drive.py`, `arms.py`, `decide.py` and `report.py`. Otherwise it exits 2 and names the first file that differs.
