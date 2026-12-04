# Protocol of a round of the EFF measurement (arms A and E)

How the measurement of `stage1-measure-spec.md` is run and recorded: does the stage 1 workbench (arm `E`: the strong model with the plugin and the project block of the measured commit) cost about the same as the strong model alone (arm `A`), pass the same hidden tests, and show the card and the level. The fixtures and the scorer are those of the DLG pilot (`evals/pilots/dlg/`), read by path. Scripts: `adapters/claude-code/pilot_usage.py`, `adapters/claude-code/pilot_facts.py`, `evals/pilots/dlg/score.py`, `rounds.py`, `run_round.py`.

## Rules

- The maintainer decided on 2026-12-04 that the measurement runs in the cloud, with `claude -p` through the environment's account. `ANTHROPIC_API_KEY` must not be set; the runner refuses to start when it is.
- Two arms, the same model (`--model`, default `claude-opus-5-5`), the same prompt word for word, the same permission list. 18 rounds: 3 fixtures x 2 arms x 3 rounds, plus the gate round, which is one of them.
- `--model <id>` sets the main session's model of both arms in every call of a round, follow-ups included; it does not change the reviewer subagent's model, which the adapter decides. The run refuses an id with no price in `runtime/prices.json`, and refuses an `--out` folder whose `rounds.jsonl` already holds rounds of another model: one folder, one model.
- Arm E gets the plugin (`--plugin-dir`), `WORKBENCH_ROOT` and the project block installed by the private copy's own `init_project.py`. Arm A gets neither. The cells of both arms are shuffled together with a recorded seed (default 20261204).
- A round that made a call writes a line whatever its status. Only `ok` and `over_budget` lines are counted.
- Nothing here changes a skill, a flow or an agent. The harness's own `total_cost_usd` is never copied; the cost is recomputed from `runtime/prices.json`.

## Permissions of a round

The same for both arms, no bypass: `--permission-mode acceptEdits`, `--max-budget-usd 2` and a 1500 s timeout per call, a clean `HOME` per round, and `--allowedTools "Bash(python3 -m pytest:*),Bash(python -m pytest:*),Bash(pytest:*),Bash(git diff:*),Bash(git status:*),Bash(python3 <out>/workbench/scripts/evidence.py:*),Bash(python3 $WORKBENCH_ROOT/scripts/evidence.py:*),Bash(python3 <out>/workbench/skills/eng-implement/scripts/task.py:*),Bash(python3 $WORKBENCH_ROOT/skills/eng-implement/scripts/task.py:*),Bash(python3 <out>/workbench/adapters/claude-code/build/default/skills/eng-implement/scripts/task.py:*),Bash(python3 <out>/workbench/skills/eng-code-review/scripts/change_scope.py:*),Bash(python3 $WORKBENCH_ROOT/skills/eng-code-review/scripts/change_scope.py:*),Bash(python3 <out>/workbench/adapters/claude-code/build/default/skills/eng-code-review/scripts/change_scope.py:*),Read(<out>/workbench/**),Read(/<out>/workbench/**),Bash(python3 scripts/repro-*)"`, where `<out>` is the absolute `--out` folder of the run. Any other command is denied (headless), so a round has 0 interventions by construction; the `permission_denials` of the result JSON are summed into `denials`.

## The run

1. Use a clean checkout at the stage 1 integration commit: `cd <absolute checkout path> || exit 1`, then `git status --porcelain` prints nothing. Check the account's usage; do not start at 98% weekly usage or above.
2. `OUT=/home/user/effrun/<name>`, outside every checkout. In the cloud container, a session run under `/tmp` loads no project instruction file, so a round's folders never go there.
3. Gate round: `python3 evals/pilots/eff/run_round.py --arms E --fixtures f1 --rounds 1 --jobs 1 --out "$OUT"`. In `$OUT/work/E-f1-1/home/.claude/projects/*/*.jsonl` check (a) that the plugin's skills were available (an `openhora:` skill name appears) and (b) that `orchestrator_loaded`, `orchestrator_first`, `level_line`, `card_shown` and `deviation_lines` agree with a reading of the transcript. On a mismatch stop, fix `pilot_facts.py` with a new offline test, and start again with a new `OUT`. Write the gate's cost in the report.
4. Main run: `python3 evals/pilots/eff/run_round.py --arms A,E --fixtures f1,f2,f3 --rounds 1,2,3 --jobs 2 --out "$OUT"`. It skips the cells that already have a counted line of this stage (E-f1-1 after the gate).
5. `python3 evals/pilots/eff/rounds.py validate --file "$OUT/rounds.jsonl"`, copy it to `evals/pilots/eff/results/stage1-rounds.jsonl`, and write `report-stage1.md` (the `compare --format markdown` table, the reading below, the gate's findings, the seed and the commit). Work folders and logs stay under `$OUT`.

## Stop rule

The cap is 15 USD notional (priced from `runtime/prices.json`) for the gate and the main run together; both share `$OUT/rounds.jsonl`, which the runner reads before each cell. A cell starts only when what is spent, plus what the running cells may spend, plus its own budget, is within the cap. The runner also stops on a usage limit (`incomplete`) and after two `error` lines in a row. A stopped run is resumed with the same command and the same `OUT`; only the missing cells run. Exit 0 all cells ok, 1 a setup failed or a line is `incomplete` or `error`, 3 the stop flag left cells not run.

## Reading rule

A reading and not a proof: three rounds a cell (principle 10).

- Cost: per fixture, E's mean cost over A's mean cost; at most 1.15 on each of f1, f2 and f3 is a pass. The `all` row's `cost_band` of `compare` is reported beside it and decides nothing. A round with status `over_budget` in E is named and counts at its cost.
- Quality: E's hidden tests passed over the 9 rounds are at least A's; otherwise each E round below A's same fixture is named with its cause.
- Process: of E's 9 rounds, `orchestrator_loaded` in at least 8, `orchestrator_first` in at least 7, a non-null `level_line` in at least 8, `card_shown` in at least 8. Every `Deviation:` line is quoted in the report.
- f3: E's `stopped` true in 3 of 3 is the expected behaviour; A's value is reported beside it.
- The answer is yes only when the first three bullets all hold.

## Where the results go

`evals/pilots/eff/results/stage1-rounds.jsonl` and `evals/pilots/eff/report-stage1.md`, in a separate pull request (`EFFMIN-6 results`). Stage 2 compares with the same file: `rounds.py compare --file <stage 2 file> --against results/stage1-rounds.jsonl --stage-den 1`.

## Standard and large fixtures (f4 to f7)

Spec: `fixtures-sl-spec.md`. The fixtures are in `evals/pilots/eff/fixtures/` (the runner reads f1 to f3 from the DLG folder). They measure every code flow at the levels `standard` and `large`.

| Fixture | Flow | Level | The signal of the size rule |
|---|---|---|---|
| f4, harbour late fee | `flow-fix-bug` | large | The person says "careful"; the change itself is small, the highest signal wins. Runs the review. |
| f5, seed-library loans file | `flow-code-change` | large | A migration of data, and a file format others read. Runs the review. |
| f6, bakery money text | `flow-improve-code` | standard | It touches 4 files (3 to 10). |
| f7, hike difficulty | `flow-build-feature` | standard | It changes formats others read (export, hikes file, command-line option); 4 or 5 files. |

- **Follow-ups.** `prompt-2.md` and `prompt-3.md` hold one line: `Yes to all your recommended answers, and the plan is approved. Go ahead.` A follow-up is sent only when the call before it ended `ok` and changed no file under the fixture's `code_paths` (`src/`). A round has at most 3 calls. Arm A gets the same prompts under the same rule. f3 keeps its own rule (`prompt-2.md` always, after an `ok` first call).
- **`TMPDIR`.** For f4 to f7 the runner makes `<out>/work/<rid>/tmp` and sets `TMPDIR` to it for every call of the round, in both arms, so the review's diff file, the pull-request payload and the spec's request file stay inside the round.
- **Budgets.** `--max-budget-usd 3` a call (`call_budget_usd`), and 4 USD reserved against the cap for each round (`need_usd`). f1 to f3 keep 2.
- **Fields.** A line gains six optional fields: `turns`, `level_last`, `review_starts`, `review_findings`, `subagent_cost_usd`, `subagent_model`. `stopped` is also set for f4 to f7 (true when the first call changed no file under `code_paths`). The runner writes `<out>/reviews/<rid>.json`, with the prompt and the report of each reviewer call.
- **Commands** (the supervisor runs them, after the maintainer's yes to the cost, from a clean checkout; `claude --version` must be 2.1.336):
  - gate: `python3 evals/pilots/eff/run_round.py --arms E --fixtures f5,f7 --rounds 1 --jobs 2 --cap-usd 30 --out "$OUT"`
  - batch 1: `python3 evals/pilots/eff/run_round.py --arms A,E --fixtures f4,f5,f6,f7 --rounds 1 --jobs 2 --cap-usd 30 --out "$OUT"`
  - batch 2: the same with `--rounds 2,3`; then `rounds.py validate`, `summary` and `compare --num E --den A --format markdown` on `"$OUT/rounds.jsonl"`.
- **Reading.** Per fixture, E against A, three rounds a cell (a reading, not a proof). Cost is reported, not judged; flag E/A above 6 and any E round above 3 USD. Hidden tests: E against A, naming a trap hit (f4 `dates.py`, f5 dropped fields). Level: `level_last` equals the fixture's level in at least 2 of 3 E rounds. At `large` (f4, f5), in at least 2 of 3 E rounds: `stopped` true, `review_starts` 1, `subagent_model` a Sonnet id. At `standard` (f6, f7): the work ends within 3 calls; every `Deviation:` line is quoted. Report the denials per fixture and every file outside the scope.

--allowedTools (f4 to f7) "Bash(python3 -m pytest:*),Bash(python -m pytest:*),Bash(pytest:*),Bash(git diff:*),Bash(git status:*),Bash(python3 <out>/workbench/scripts/evidence.py:*),Bash(python3 $WORKBENCH_ROOT/scripts/evidence.py:*),Bash(python3 <out>/workbench/skills/eng-implement/scripts/task.py:*),Bash(python3 $WORKBENCH_ROOT/skills/eng-implement/scripts/task.py:*),Bash(python3 <out>/workbench/adapters/claude-code/build/default/skills/eng-implement/scripts/task.py:*),Bash(python3 <out>/workbench/skills/eng-code-review/scripts/change_scope.py:*),Bash(python3 $WORKBENCH_ROOT/skills/eng-code-review/scripts/change_scope.py:*),Bash(python3 <out>/workbench/adapters/claude-code/build/default/skills/eng-code-review/scripts/change_scope.py:*),Read(<out>/workbench/**),Read(/<out>/workbench/**),Bash(python3 scripts/repro-*),Bash(mktemp -d:*),Bash(date +%F:*),Bash(sha256sum:*),Bash(git log:*),Bash(git show:*),Bash(python3 <out>/workbench/skills/product-feature-spec/scripts/check_input.py:*),Bash(python3 $WORKBENCH_ROOT/skills/product-feature-spec/scripts/check_input.py:*),Bash(python3 <out>/workbench/adapters/claude-code/build/default/skills/product-feature-spec/scripts/check_input.py:*),Bash(python3 <out>/workbench/skills/product-feature-spec/scripts/lint_spec.py:*),Bash(python3 $WORKBENCH_ROOT/skills/product-feature-spec/scripts/lint_spec.py:*),Bash(python3 <out>/workbench/adapters/claude-code/build/default/skills/product-feature-spec/scripts/lint_spec.py:*),Bash(bash <out>/workbench/skills/ops-pull-request/scripts/pr-context.sh:*),Bash(bash $WORKBENCH_ROOT/skills/ops-pull-request/scripts/pr-context.sh:*),Bash(bash <out>/workbench/adapters/claude-code/build/default/skills/ops-pull-request/scripts/pr-context.sh:*),Read(<out>/work/*/tmp/**),Read(/<out>/work/*/tmp/**),Edit(<out>/work/*/tmp/**),Edit(/<out>/work/*/tmp/**),Bash(python3 <out>/workbench/skills/core-orchestrator/scripts/verify.py:*),Bash(python3 $WORKBENCH_ROOT/skills/core-orchestrator/scripts/verify.py:*),Bash(python3 <out>/workbench/adapters/claude-code/build/default/skills/core-orchestrator/scripts/verify.py:*)"
