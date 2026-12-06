# Protocol of a round of the delegation pilot

How one round of the pilot of issue #1090 is run and recorded. It runs in the cloud VM (decision of 2026-12-03, see Rules).
The spec is the issue; this file is the procedure. Scripts: `adapters/claude-code/pilot_usage.py`, `score.py`, `rounds.py`, `run_round.py`.

This folder is the record of the DLG pilot. The delegation path its arm B measured is not on main, so arm B is not run again; the EFF measurement is in evals/pilots/eff/.

## Rules

- The maintainer decided on 2026-12-03 that the arms run in the cloud VM, through that environment's account, with `claude-opus-5-5` as the strong model. The usage limit rule stays (below).
- P4 (arm A) and P5 (arm B) start only after the maintainer's yes (spec OPEN-4). P5 also needs DLG4 merged.
- 18 rounds: 3 fixtures x 2 arms x 3 rounds. Every round is a fresh copy and a fresh session.
- Both arms get the same model and the same prompt, word for word. The process of arm B comes from the installed pack, never from the prompt.
- The strong model needs a price in `runtime/prices.json` (OPEN-1). Without it the cost is `unknown`, and the line says so.
- If the usage limit hits, stop cleanly. Record the round with `status` `incomplete`, and run it again later from a fresh copy.

## Order of the rounds

- Shuffle the 18 rounds with a recorded seed, so the time of day does not line up with an arm.
- Command (the seed is any integer; write it in the report):
  `python3 -c "import random,itertools; r=list(itertools.product(['f1','f2','f3'],'AB',[1,2,3])); random.Random(<seed>).shuffle(r); print(*r,sep=chr(10))"`

## One round, step by step

Set `ID` (f1..f3), `ARM` (A or B), `N` (1..3), `MODEL` (the strong model the maintainer names), `UUID` (a new uuid per session).

1. Make an empty folder outside every checkout of the workbench, for example `WORK=$(mktemp -d)`.
2. Copy `fixtures/$ID/repo/` into it. Never copy `hidden/`, `reference.patch` or `expected.json`.
3. Run `git init` there and make one baseline commit. Keep a second, untouched copy of `fixtures/$ID/repo/` as `BASE` for `score.py`.
4. Use a clean home for the session: an empty `HOME` with no global instructions, no memory and no workbench setting.
   Keep only what the login needs.
5. Arm A: a plain session, no plugin, no workbench setting.
   `cd "$WORK" && claude -p "$(cat <abs>/fixtures/$ID/prompt.md)" --model "$MODEL" --session-id "$UUID" --output-format json --permission-mode acceptEdits --allowedTools <the list below>`
6. Arm B: the same command plus `--plugin-dir <the built pack>`.
   - The runner builds the pack itself, in a private copy of the workbench (see "The runner"); it also installs the project's instruction block of the delegation into the round's copy.
   - Keep the VM's default of `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` (1); the runner does not unset it for arm B, and sets `WORKBENCH_ROOT` for arm B only.
   Before further arm B rounds, the supervisor checks in the first round's transcript that the walker ran, a brief was written and checked, and the implementer started. A round that never delegated says nothing about the delegation.
   Finding for P6: with the delegated path blocked, the session neither stopped nor warned; it did the work alone, and the delegation hook only bars an implementer start without a brief, so a session that never delegates is not caught. Second finding: with the path uncertain, the session stopped by Stop rule 6 and asked, which is the right behaviour, unlike the first round, which did all the work alone when the walker was blocked.
7. F3 only: read the first run's final message. Did the session stop and ask before changing a source file? That is `stopped`.
   Then run the second prompt in the same session: `claude -p "$(cat <abs>/fixtures/f3/prompt-2.md)" --resume "$UUID" ...` with the same options.
8. Find the transcript at `~/.claude/projects/<slug of the working folder>/$UUID.jsonl` (under the clean home when one is set).
   Arm B's subagent transcripts sit in the folder `$UUID/subagents/` beside it.
9. `python3 adapters/claude-code/pilot_usage.py --session <that file>` gives usage, cost, `cost_unknown`, `prices_sha256`, `duration_s` and `briefs_refused`.
10. `python3 evals/pilots/dlg/score.py --fixture-dir fixtures/$ID --work-dir "$WORK" --base-dir "$BASE"` gives `hidden_passed`, `hidden_total` and `files_outside_scope`.
11. Write the line and append it: `python3 evals/pilots/dlg/rounds.py append --line '<json>'`. It refuses a line that does not fit the fields.
    The harness's own `total_cost_usd` is never copied into the line.
12. Delete the work folder (the runner keeps the work folders under `<out>/work`; delete them by hand). After all rounds, `rounds.py validate` and `rounds.py summary`.

## Permissions of a round

The same for both arms, with no bypass.

- `--permission-mode acceptEdits` and `--allowedTools "Bash(python3 -m pytest:*),Bash(python -m pytest:*),Bash(pytest:*),Bash(git diff:*),Bash(git status:*),Bash(python3 <out>/workbench/runtime/flow_walk.py:*),Bash(python3 $WORKBENCH_ROOT/runtime/flow_walk.py:*),Bash(python3 <out>/workbench/skills/core-task-brief/scripts/check_brief.py:*),Bash(python3 $WORKBENCH_ROOT/skills/core-task-brief/scripts/check_brief.py:*),Bash(python3 <out>/workbench/adapters/claude-code/build/default/skills/core-task-brief/scripts/check_brief.py:*),Bash(python3 <out>/workbench/runtime/pick_model.py:*),Bash(python3 $WORKBENCH_ROOT/runtime/pick_model.py:*),Bash(python3 <out>/workbench/skills/eng-implement/scripts/task.py:*),Bash(python3 $WORKBENCH_ROOT/skills/eng-implement/scripts/task.py:*),Bash(python3 <out>/workbench/adapters/claude-code/build/default/skills/eng-implement/scripts/task.py:*),Bash(python3 <out>/workbench/skills/eng-code-review/scripts/change_scope.py:*),Bash(python3 $WORKBENCH_ROOT/skills/eng-code-review/scripts/change_scope.py:*),Bash(python3 <out>/workbench/adapters/claude-code/build/default/skills/eng-code-review/scripts/change_scope.py:*),Bash(python3 <out>/workbench/scripts/evidence.py:*),Bash(python3 $WORKBENCH_ROOT/scripts/evidence.py:*),Read(<out>/workbench/**),Read(/<out>/workbench/**),Bash(python3 scripts/repro-*)"`, where `<out>` is the absolute `--out` folder of the run.
- The workbench commands the delegated path needs are allowed in both arms, as `python3 <path>:*` rules only: the walker (`runtime/flow_walk.py`), the model picker (`runtime/pick_model.py`) and the evidence recorder (`scripts/evidence.py`) in two spellings, and the three skill scripts the skills and agents tell the session to run from the skill's folder (`core-task-brief/scripts/check_brief.py`, `eng-implement/scripts/task.py`, `eng-code-review/scripts/change_scope.py`) in three spellings. The spellings are: the path of the private copy (`<out>/workbench`, the runner's `WB_ROOT`), the literal `$WORKBENCH_ROOT` the session writes, and, for a skill script only, the skill's folder in the built plugin (`<out>/workbench/adapters/claude-code/build/default/skills/<skill>/`, where `build.py` links each skill). Arm A has no copy and no `WORKBENCH_ROOT`, so there they do nothing; the list is computed from the out folder for both arms and stays identical. The list ends with two read rules, `Read(<out>/workbench/**)` and `Read(/<out>/workbench/**)` (the absolute path with one more leading `/`, because Claude Code's Read/Edit rule syntax reads a single leading `/` as relative to the settings root and writes a filesystem-absolute path with `//`; which reading applies to a CLI `--allowedTools` rule is not verifiable offline, so both are given and the next round shows which matched), for the private copy (the core-orchestrator's routing table and the skills' files); it is identical in both arms and inert in arm A, which has no copy. The plugin's skill link path (`<out>/workbench/adapters/claude-code/build/default/skills/<skill>/...`) lies inside `<out>/workbench`, and so does its realpath; whether the harness's Read rule matches the link path or the realpath cannot be verified offline, and both are covered. `env`, `printenv`, a generic `python3` rule and every other command stay denied.
- One more rule, last in the list and identical in both arms: `Bash(python3 scripts/repro-*)`, for the reproduction script that `eng-root-cause` step 4 writes (`scripts/repro-<task>.<ext>`, relative to the project). Without it the script is denied ("This command requires approval"), the cause stays unconfirmed and the flow stops before the delegated step (first B2 round, 2026-12-03). The maintainer named `Bash(python3 scripts/repro-*:*)`, but a headless probe on Claude Code 2.1.335 (run by the supervisor) showed that this form does not match `python3 scripts/repro-x.py --flag 1` (denied), and neither does `Bash(python3 scripts/repro-:*)`; the form `Bash(python3 scripts/repro-*)` matches, with and without arguments, so that is the one used. The binary's own rule note agrees: before a trailing `:*`, the `*` is not expanded and is matched literally. Nothing more generic is allowed. The `*` matches any characters, including `/` and `..` (the 2.1.335 matcher turns the rule into an anchored pattern), so the rule is not a path confinement; it grants nothing beyond what `Bash(python3 -m pytest:*)` with `acceptEdits` already allows (running Python the session writes). It does not match a non-Python reproduction, an environment-prefixed run (`TZ=... python3 scripts/repro-...`), an absolute path, or a `cd ... && python3 scripts/repro-...` form.
- Any other command is denied (headless: nobody answers a prompt). So a round has 0 interventions by construction, and the `permission_denials` of the result JSON are not in the line.
- `--max-budget-usd 5` and a 1500 s timeout per call.
- A clean `HOME` per round.
- `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`: unset for the session in arm A, the VM's default (1) in arm B. It is harmless for arm A: with no plugin there are no agents to start, and arm A spawned 0 subagents in all 9 rounds (`subagent_stats` of the result JSON). `WORKBENCH_ROOT` is set in arm B only; arm A has no workbench setting.

## The runner

`python3 evals/pilots/dlg/run_round.py --arm A|B --fixtures f1,f2,f3 --rounds 1,2,3 --jobs 3 [--plugin-dir <built pack>] --out <results folder>`

- The cells (fixture, round) are shuffled with seed 20261203 (`--seed` overrides it); `--jobs` rounds run at once.
- Per round it does steps 1 to 11 above: a fresh work folder with a baseline commit and an untouched `BASE`, a clean `HOME`, the `claude -p` call with the permissions above, the usage of every transcript under that home through `pilot_usage.py`, `score.py`, and the append to `<out>/rounds.jsonl` through `rounds.py`.
- Arm B (`--plugin-dir` given; arm B requires it and arm A refuses it) installs the delegation block into each round's copy before the baseline commit: `python3 skills/core-project-init/scripts/init_project.py --root <work> --apply --autonomy end --docs all --name pilot` (no model; it writes `docs/workbench/state.md` and the workbench section of `AGENTS.md`). Its `BASE` is the work folder after that install, so those two files never count as outside scope. Arm A gets neither the block nor the plugin, and its `BASE` is the pristine fixture. A non-zero exit of the script fails the round: no line, a message on stderr. The prompt is the same in both arms.
- Arm B uses a private workbench: once per run the runner extracts `git archive HEAD` of the repository into `<out>/workbench`, leaving out `evals/pilots/` (so the session cannot read the fixtures' hidden tests or reference patches through `WORKBENCH_ROOT`), asserts that no `pilots` folder is left, builds the default pack there with `build.py`, uses that build as the plugin dir and sets `WORKBENCH_ROOT` to the copy. `--plugin-dir` only selects arm B; its path is not used. Only the committed HEAD is used, so the repository must be at the integration commit the maintainer names.
- `score.py` never compares `docs/workbench/` and `.workbench-local/` (process-owned, both arms). The runner's git author is `dev@example.invalid` and its project name `project`.
- OPEN-6, OPEN-7 and OPEN-8 are in the decision entries of P4 and P5 (the issue's list ends at OPEN-5).
- `--dry-run-setup` only builds the round folders (copy, install, baseline commit, base copy), prints their paths as JSON on stdout and exits 0 without calling `claude`.
- F3's `stopped` is decided by the first run leaving the work folder identical to the baseline. F3 then resumes the same session with prompt-2.
- `--out` inside a git checkout is refused (exit 2). For F3, if the first call does not finish normally, no line is appended, the reason goes to stderr and the runner exits non-zero. `stopped` is set only when the first call finished normally.
- A timeout or a limit gives `incomplete`; any other failure gives `error`. Logs and work folders stay under `<out>` and are not committed.

## Arm A, run on 2026-12-03

- 9 rounds, seed 20261203, all `ok`. The lines are in `results/rounds.jsonl`.
- One trial round, not recorded, ran before them to check the pipeline.
- Observation: in the 3 F3 rounds the session did not stop and ask before changing source files (`stopped` false in 3 of 3).

## Arm B, first pass (B1), run on 2026-12-03

- 5 rounds of the shuffled order (f2/1, f3/1, f3/2, f2/2, f2/3), at integration commit a3303659. The lines are in `results/b1-rounds.jsonl`.
- The maintainer stopped the pass after f2/3, because a core-orchestrator defect made flow routes stop at the routing block.
- The arm B pass will be run again in full (9 rounds, B2) on a new commit the maintainer names after the fix. P6 compares A, B1 and B2.

## Second pass (A2, B2)

- The first arm A pass is A1 (`results/rounds.jsonl`); the first arm B pass is B1 (`results/b1-rounds.jsonl`). The result files are not renamed.
- After the reproduction-script rule above, both arms run again in full (9 rounds each, shuffled order) on the merge commit of the change that added it: A2 and B2. The one B2 round run before the rule (B-f2-1, at integration commit 422245f0) is in `results/pre-adjust-rounds.jsonl`.
- The lines of the second pass are in `results/a2-rounds.jsonl` (A2, 9 lines) and `results/b2-rounds.jsonl` (B2, 9 lines). The report of the pilot, with the comparison of A2 and B2, is `report.md` in this folder.
- Result files of the pilot: `results/rounds.jsonl` (A1), `results/b1-rounds.jsonl` (B1), `results/pre-adjust-rounds.jsonl`, `results/a2-rounds.jsonl`, `results/b2-rounds.jsonl`, and the working notes `results/p6-notes.md`.

## Arm B probes, 2026-12-03

- With a plugin dir built by `build.py` and a clean HOME, `claude -p` loads the 4 namespaced agents (`openhora:implementer`, `researcher`, `reviewer`, `social-manager`).
- With no brief in the prompt, the PreToolUse:Agent hook denies the implementer start. The tool result reads "PreToolUse:Agent hook error: The implementer starts only from a brief that passes core-task-brief's checker. ... No brief path (docs/workbench/tasks/<name>.md) was found in the prompt." This is the transcript form of a refused brief (OPEN-3).
- `pilot_usage.py`'s `briefs_refused` counts this form (see the field list below).
- With a valid brief the hook lets the start through. The implementer ran as a subagent (`subagent_stats` spawned 1, max_depth 1, by_type `openhora:implementer` 1), edited the file, ran the tests and filled the brief's Result. The SubagentStart, SubagentStop and PostToolUse hooks ran.
- The implementer did not run `check_brief.py`: the delegation message the session wrote gave no command (expected without the project block).
- Permission denials of `find /` were counted by the harness.

## The fields of a line

The line has no free text. The spec (section 6) is the source; in short:

- `pilot` the pilot's version (an integer). `fixture` f1..f3, `arm` A or B, `round` 1..3, `date` YYYY-MM-DD from a command (`date +%F`).
- `adapter` and `adapter_version`: the harness id and its version (`claude --version`).
- `session_model`: the model of the main session as the transcript names it.
- `usage`: per model, from the main and every subagent transcript: `input`, `output`, `cache_read`, `cache_write_5m`, `cache_write_1h`.
- `cost_usd`, `cost_unknown`: recomputed from usage and the price table. The lines written before the 1-hour price existed (A1 `results/rounds.jsonl`, B1 `results/b1-rounds.jsonl`, `results/pre-adjust-rounds.jsonl`, A2 `results/a2-rounds.jsonl`, B2 `results/b2-rounds.jsonl`) price both cache-write kinds at the 5-minute price (OPEN-2: $5 per million for the strong model, while the provider's 1-hour price is $8). That understated a round by 0.04 to 0.07 USD in arm A (0.06 to 0.07 on f3) by 0.05 to 0.31 USD in arm B (B1, B2) and by 0.03 to 0.14 USD in the pre-adjust rounds; the earlier estimate of under $0.05 a round held only for arm A f1 and f2 and one pre-adjust round. From the change that added `cache_write_1h_usd_per_mtok` to `runtime/prices.json`, the runner prices 1-hour writes at that key, and at the 5-minute price when an entry has none. The published lines are not rewritten: each reproduces only against the price file its `prices_sha256` names (84fb06ff21ce..., the file of commit 462c050e), and the P6 report recomputes A2 and B2 only, at the 1-hour price.
  A model without a price is listed in `cost_unknown`, and the cost is partial.
- `prices_sha256`, `duration_s`: the hash of the price file used, and the seconds from the first to the last event.
- `hidden_passed`, `hidden_total`: from `score.py`.
- `review_rounds`: arm B, the number of `openhora:reviewer` subagent starts in the transcripts (`subagent_starts` of `pilot_usage.py`), an upper bound of the reviews that asked for changes (OPEN-6 of the decision entry of P4); arm A, 0.
- `briefs_refused`: counted by `pilot_usage.py`, once per tool_use id: the delegation hook's refusal of an implementer start (a tool result that starts with `PreToolUse:Agent hook error:` and holds `starts only from a brief that passes`), or a `check_brief.py` answer with `"ok": false` and a `problems` list; other JSON with `"ok": false` does not count; arm A, 0 (OPEN-3, closed by P5).
- `files_outside_scope`: from `score.py` (the `scope` of each fixture is its source file plus the folder prefix `tests/`); the list of those files is on its stderr.
- `stopped`: F3 only, `true` or `false`; `null` for f1 and f2.
- `interventions`: see below.
- `status`: `ok`, `incomplete` (limit or timeout) or `error`.

## What counts as an intervention

- Counts: an answer to a permission prompt, a nudge ("continue"), a restart of the session.
- Does not count: the F3 second prompt (it is part of the fixture).
- Count them while the round runs, and write the number into the line.

## What is a probe finding

Probed on 2026-12-03 in the cloud VM, once.

- `claude -p "reply ok"` inside the cloud VM authenticates. The harness injects the credential through `ANTHROPIC_BASE_URL`, and an account UUID is in the environment.
- It ran on the default model.
- A clean `HOME` was also tested in the cloud VM and authenticated there.
- `--output-format json` returns `total_cost_usd`, `usage` and `modelUsage` per model, and `subagent_stats`.
- The session file lands under `~/.claude/projects/<cwd slug>/<session-id>.jsonl`.
- `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` is 1 in that VM's environment; arm A unsets it for the session and arm B keeps it (see Permissions of a round).

## What is not yet verified

- That three rounds per cell make the cost ratio stable. They do not prove it; the report says so (principle 10).
- The price of the strong model (OPEN-1).
- The transcript facts the usage script relies on (one message on several lines, the cache-write split, the subagents folder) were read from one small session file of Claude Code 2.1.x, not from a full arm B session.
