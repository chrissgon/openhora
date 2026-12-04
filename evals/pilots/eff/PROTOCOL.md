# Protocol of a round of the EFF measurement (arms A and E)

How the measurement of `stage1-measure-spec.md` is run and recorded: does the stage 1 workbench (arm `E`: the strong model with the plugin and the project block of the measured commit) cost about the same as the strong model alone (arm `A`), pass the same hidden tests, and show the card and the level. The fixtures and the scorer are those of the DLG pilot (`evals/pilots/dlg/`), read by path. Scripts: `adapters/claude-code/pilot_usage.py`, `adapters/claude-code/pilot_facts.py`, `evals/pilots/dlg/score.py`, `rounds.py`, `run_round.py`.

## Rules

- The maintainer decided on 2026-12-04 that the measurement runs in the cloud, with `claude -p` through the environment's account. `ANTHROPIC_API_KEY` must not be set; the runner refuses to start when it is.
- Two arms, the same model (`claude-opus-5-5`), the same prompt word for word, the same permission list. 18 rounds: 3 fixtures x 2 arms x 3 rounds, plus the gate round, which is one of them.
- Arm E gets the plugin (`--plugin-dir`), `WORKBENCH_ROOT` and the project block installed by the built plugin's own copy of `init_project.py`, so the project also gets the `CLAUDE.md` that imports `AGENTS.md`, as a real install does. Arm A gets none of these. The cells of both arms are shuffled together with a recorded seed (default 20261204).
- A round that made a call writes a line whatever its status. Only `ok` and `over_budget` lines are counted.
- Nothing here changes a skill, a flow or an agent. The harness's own `total_cost_usd` is never copied; the cost is recomputed from `runtime/prices.json`.

## Permissions of a round

The same for both arms, no bypass: `--permission-mode acceptEdits`, `--max-budget-usd 2` and a 1500 s timeout per call, a clean `HOME` per round, and `--allowedTools "Bash(python3 -m pytest:*),Bash(python -m pytest:*),Bash(pytest:*),Bash(git diff:*),Bash(git status:*),Bash(python3 <out>/workbench/scripts/evidence.py:*),Bash(python3 $WORKBENCH_ROOT/scripts/evidence.py:*),Bash(python3 <out>/workbench/skills/eng-implement/scripts/task.py:*),Bash(python3 $WORKBENCH_ROOT/skills/eng-implement/scripts/task.py:*),Bash(python3 <out>/workbench/adapters/claude-code/build/default/skills/eng-implement/scripts/task.py:*),Bash(python3 <out>/workbench/skills/eng-code-review/scripts/change_scope.py:*),Bash(python3 $WORKBENCH_ROOT/skills/eng-code-review/scripts/change_scope.py:*),Bash(python3 <out>/workbench/adapters/claude-code/build/default/skills/eng-code-review/scripts/change_scope.py:*),Read(<out>/workbench/**),Read(/<out>/workbench/**),Bash(python3 scripts/repro-*)"`, where `<out>` is the absolute `--out` folder of the run. Any other command is denied (headless), so a round has 0 interventions by construction; the `permission_denials` of the result JSON are summed into `denials`.

## The run

1. Use a clean checkout at the stage 1 integration commit: `cd <absolute checkout path> || exit 1`, then `git status --porcelain` prints nothing. Check the account's usage; do not start at 98% weekly usage or above.
2. `OUT=$(mktemp -d)/eff-stage1`, outside every checkout.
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
