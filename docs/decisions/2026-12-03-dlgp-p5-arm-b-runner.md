## 2026-12-03: Arm B installs the project's delegation block in each round's copy (DLG-P P5; issue #1090)

Decision: for arm B (`--plugin-dir` given) the runner of the pilot runs `skills/core-project-init/scripts/init_project.py --root <work> --apply --autonomy end --docs all --name pilot` on the round's copy before the baseline commit. It creates `docs/workbench/state.md` and the workbench section of `AGENTS.md`. The script is deterministic and calls no model. The scorer's base for arm B is the copy after the install, so those two files never count as outside scope, and the baseline commit comes after the install, so `git diff` shows only the session's work. A non-zero exit of the script fails the round: no line is appended. The prompt stays word for word the same in both arms.

The block is the one the project's own onboarding writes, installed by the same script a person would run. Arm A has neither the block nor the workbench plugin and keeps a pristine fixture as its base. The session environment of arm B sets `WORKBENCH_ROOT` and keeps the VM's default of `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`.

OPEN-7 (autonomy mode): `end` is chosen because a headless round has no person to approve a checkpoint. Recommendation: keep `end`.

The runner also gets `--dry-run-setup`, which builds the round folders, prints their paths as JSON and exits 0 without calling `claude`, so the setup can be tested offline. Arm B without `--plugin-dir`, or arm A with one, is refused (exit 2).

Alternatives rejected: putting the block into the prompt (the prompt must stay identical across arms), and a per-round checkpoint mode (nobody could answer it).

Corrections after the independent review of the pull request:

- OPEN-8: process-owned paths (`docs/workbench/` and `.workbench-local/`) are excluded from `files_outside_scope` by `score.py`, in both arms, because arm B writes briefs, state and evidence there by design and arm A never does. Recommendation: keep. The 9 arm A lines are unaffected: they were re-scored with the new scorer and no value changed.
- Leak route closed: `WORKBENCH_ROOT` used to point at the checkout that holds the fixtures' hidden tests and reference patches. Now, for arm B, the runner extracts the committed HEAD of the repository into `<out>/workbench` without `evals/pilots/`, builds the default pack there and uses that build and that root. `--plugin-dir` only selects arm B. The repository must be at the integration commit the maintainer names.
- Neutral names: the project name is `project` and the git author `dev@example.invalid` in both arms from now on. The 9 recorded arm A rounds used the older author `pilot@example.invalid` and the name `pilot` (arm A has no name); no behavioural effect is expected.

## 2026-12-03: The shared allowed list gets the three workbench commands (DLG-P P5; issue #1090)

What happened: the first arm B round (f2, round 1) ended with status ok but never delegated. The session tried `env | grep WORKBENCH` (denied) and could not run the walker (`runtime/flow_walk.py`), `check_brief.py` or `pick_model.py`, because the shared allowed list held only pytest, `git diff` and `git status`. It did the work alone (`subagent_stats` spawned 0, refused 0).

Decision (the maintainer's): the one allowed list of both arms gains these commands, each with `:*`, in two spellings: `python3 <out>/workbench/runtime/flow_walk.py`, `python3 <out>/workbench/skills/core-task-brief/scripts/check_brief.py`, `python3 <out>/workbench/runtime/pick_model.py` (the private copy's path, the runner's `WB_ROOT`, absolute) and the same three with the literal `$WORKBENCH_ROOT`, the spelling the session writes. `env`, `printenv` and every other command stay denied. The runner computes the list in one function, `allowed_tools(out)`, with no arm argument, so it is identical in both arms; in arm A there is no copy and `WORKBENCH_ROOT` is unset, so the entries do nothing. The offline test asserts that the function equals the PROTOCOL.md list, that the five old entries come first, that the additions are exactly these six and that `env` and `printenv` are absent.

What could and could not be verified offline: the repository documents no rule-matching grammar for `--allowedTools` (searched `adapters/claude-code/` and `docs/`: it only says the pilot passes a list). So it could not be checked here that (a) a `:*` rule matches the command text as written, without expanding `$WORKBENCH_ROOT`, (b) a rule with a path and a rule with the variable both match as expected, and (c) a command that chains two commands or redirects output is matched or split as the matcher decides. The assumption is that the matcher compares the command text, as the maintainer stated. The next arm B round shows it: the first transcript must hold the walker's run (see PROTOCOL.md, step 6).

Pre-adjustment round kept out of the comparison: the first arm B round is published in `evals/pilots/dlg/results/pre-adjust-rounds.jsonl` (one line, copied verbatim from the run's own `rounds.jsonl`; `rounds.py validate --file` accepts it). It ran with the old list, which blocked the walker, so it does not test the delegation. It is kept because every result is published. `results/rounds.jsonl` does not hold it and `rounds.py summary` (which reads only the file it is given, by default `rounds.jsonl`) does not read it.

## Findings for P6

- With the delegated path blocked, the session neither stopped nor warned; it did the work alone and reported success. The delegation hook only bars an implementer start without a brief; it does not catch a session that never delegates. P6 should decide whether anything should (for example, a stop check that a project with the delegation block started a brief, or at least a visible warning), and the pilot's reading must treat a round with 0 subagent starts as "not delegated", not as a delegation result.
