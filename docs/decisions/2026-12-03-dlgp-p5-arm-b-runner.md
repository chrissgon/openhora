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

Decision (the maintainer's): the one allowed list of both arms gains these commands, each with `:*`, in two spellings: `python3 <out>/workbench/runtime/flow_walk.py`, `python3 <out>/workbench/skills/core-task-brief/scripts/check_brief.py`, `python3 <out>/workbench/runtime/pick_model.py` (the private copy's path, the runner's `WB_ROOT`, absolute) and the same three with the literal `$WORKBENCH_ROOT`, the spelling the session writes. Review adjustment: the skills tell the session to run their scripts from the skill's own folder, which in arm B is the built plugin (`<out>/workbench/adapters/claude-code/build/default/skills/<skill>/`, relative symlinks made by `build.py`). So `check_brief.py` also gets that third spelling, and the other scripts found on the delegated path get rules too: `eng-implement/scripts/task.py` and `eng-code-review/scripts/change_scope.py` (three spellings each) and `scripts/evidence.py` (two; the project's instruction block tells the session to record uses and outcomes with it). The exact list is in PROTOCOL.md and the test. `env`, `printenv` and every other command stay denied. The runner computes the list in one function, `allowed_tools(out)`, with no arm argument, so it is identical in both arms; in arm A there is no copy and `WORKBENCH_ROOT` is unset, so the entries do nothing. The offline test asserts that the function equals the PROTOCOL.md list, that the five old entries come first, that the additions are exactly these six and that `env` and `printenv` are absent.

What could and could not be verified offline: the repository documents no rule-matching grammar for `--allowedTools` (searched `adapters/claude-code/` and `docs/`: it only says the pilot passes a list). So it could not be checked here that (a) a `:*` rule matches the command text as written, without expanding `$WORKBENCH_ROOT`, (b) a rule with a path and a rule with the variable both match as expected, and (c) a command that chains two commands or redirects output is matched or split as the matcher decides. That the matcher compares the command text is an assumption, which the next round confirms. The next arm B round shows it: the first transcript must hold the walker's run (see PROTOCOL.md, step 6).

Pre-adjustment round kept out of the comparison: the first arm B round is published in `evals/pilots/dlg/results/pre-adjust-rounds.jsonl` (one line, copied verbatim from the run's own `rounds.jsonl`; `rounds.py validate --file` accepts it). It ran with the old list, which blocked the walker, so it does not test the delegation. It is kept because every result is published. `results/rounds.jsonl` does not hold it and `rounds.py summary` (which reads only the file it is given, by default `rounds.jsonl`) does not read it.

## 2026-12-03: Read rule for the private copy, and a second pre-adjustment round (DLG-P P5; issue #1090)

Decision (the maintainer's): the shared allowed list gains two last entries, `Read(<out>/workbench/**)` and `Read(/<out>/workbench/**)`, identical in both arms (inert in arm A, which has no copy). The plugin's skill link path (`<out>/workbench/adapters/claude-code/build/default/skills/<skill>/...`) lies inside `<out>/workbench`, so the rule covers it. Whether the harness's Read rule matches the link path or its realpath cannot be verified offline; both are inside `<out>/workbench`. In Claude Code's Read/Edit rule syntax a single leading `/` is relative to the settings root and a filesystem-absolute path is written `//...`; which reading applies to a CLI `--allowedTools` rule cannot be verified offline, so both forms are emitted, and the next round shows which matched. PROTOCOL.md and the exact-list test are updated.

Second round kept out of the comparison: its line is appended verbatim to `evals/pilots/dlg/results/pre-adjust-rounds.jsonl` (`rounds.py validate --file` accepts it). It ran after #1104 and is out of the comparison because the session hit a denied Read of the private copy (the core-orchestrator's routing table) and a path it could not confirm (`env` and `printenv` are denied, so it could not see `WORKBENCH_ROOT`). It stopped by Stop rule 6 and asked for the path; it did not reach the delegated path. It is kept because every result is published.

The next round depends on the adapter's session-start hook passing `WORKBENCH_ROOT` to the session. That is a separate pull request and advances issue #1103.

## 2026-12-03: The first counted arm B round, two readings, and a stop rule (DLG-P P5; issue #1090)

Decision (the maintainer's): round B-f2-1, run after the session-start hook pull request (#1106), counts as an arm B result, because it is the product's real behaviour as it stands. Its line stays in the round results. It is not a pre-adjustment round.

In that round the hook's context arrived: the session was told `WORKBENCH_ROOT`. Yet the session never opened core-orchestrator. It went straight to eng-root-cause and did the whole fix alone. There was no walker command, no brief and no implementer start. All 6 hidden tests passed.

The P6 report shows two readings: all arm B rounds, and only the rounds that delegated. A round delegated when the walker ran, a brief was written and checked, and the implementer started.

Stop rule: rounds follow the shuffled order. If the two rounds after B-f2-1 (f3 round 1 and f3 round 2) also do not delegate, that is three in a row, and the pilot stops and reports without running the remaining rounds.

The runner is unchanged.

## 2026-12-03: Arm B first pass (B1) stopped; B2 after the orchestrator fix (DLG-P P5; issue #1090)

Decision (the maintainer's): the first arm B pass (B1) ran 5 rounds of the shuffled order (f2/1, f3/1, f3/2, f2/2, f2/3) at integration commit a3303659 and was stopped by the maintainer after f2/3, because a core-orchestrator defect made flow routes stop at the routing block. Its lines are published in `evals/pilots/dlg/results/b1-rounds.jsonl`. The arm B pass will be run again in full (9 rounds, B2) on a new commit the maintainer names after the fix. P6 compares A, B1 and B2.

## 2026-12-03: The reproduction script is allowed in both arms; arm A and arm B run again (A2, B2) (DLG-P P5; issue #1090)

The first B2 round (B-f2-1, at integration commit 422245f0, core-orchestrator 7.0.0) ran the walker with the literal path and invoked eng-root-cause for the flow's session task. Running its reproduction script, `python3 scripts/repro-harvest-ounce-total.py`, was denied ("This command requires approval"), so the cause stayed unconfirmed and the flow stopped before the delegated step. That round goes to `results/pre-adjust-rounds.jsonl`.

Decision (the maintainer's): allow the reproduction script in both arms. The shared allowed list gets one entry, last and identical in both arms. The maintainer named `Bash(python3 scripts/repro-*:*)`, but a headless probe on Claude Code 2.1.335 (run by the supervisor) showed that this form does not match `python3 scripts/repro-x.py --flag 1` (it is denied), and neither does `Bash(python3 scripts/repro-:*)`; the form `Bash(python3 scripts/repro-*)` matches, with and without arguments. The binary's own rule note agrees: before a trailing `:*`, the `*` is not expanded and is matched literally. The entry is therefore `Bash(python3 scripts/repro-*)`. Nothing more generic is allowed: no `python3:*`, and `env` and `printenv` stay denied. The `*` matches any characters, including `/` and `..` (the 2.1.335 matcher turns the rule into an anchored pattern), so the rule is not a path confinement; it grants nothing beyond what `Bash(python3 -m pytest:*)` with `acceptEdits` already allows (running Python the session writes). It does not match a non-Python reproduction, an environment-prefixed run (`TZ=... python3 scripts/repro-...`), an absolute path, or a `cd ... && python3 scripts/repro-...` form.

The earlier arm A rounds stay published as A1 (`results/rounds.jsonl`), and B1 stays published (`results/b1-rounds.jsonl`). Both arms run again in full on the merge commit of this change: A2 and B2, 9 rounds each, in the shuffled order.

## Findings for P6

- With the delegated path blocked, the session neither stopped nor warned; it did the work alone and reported success. The delegation hook only bars an implementer start without a brief; it does not catch a session that never delegates. P6 should decide whether anything should (for example, a stop check that a project with the delegation block started a brief, or at least a visible warning), and the pilot's reading must treat a round with 0 subagent starts as "not delegated", not as a delegation result.
- With the path uncertain (the private copy unreadable and `WORKBENCH_ROOT` not visible), the session stopped by Stop rule 6 and asked for the path. That is the right behaviour, unlike the first round, which did all the work alone when the walker was blocked.
- Main finding: with the hook working, the session (Opus) skipped core-orchestrator and went straight to eng-root-cause, despite the project's AGENTS.md block telling it to use the orchestrator first. In the second pre-adjustment round it had opened the orchestrator. Entry to the delegated path depends on the session following that block, and the eng-root-cause description competes with it.
- In the same round, three `scripts/evidence.py record --start` commands came chained with other commands (with `;` or a `${...}` expansion) and were denied, so the use was not recorded. The instruction that asks to record the use should give the command alone, on one line, because a chained command is denied in real use too.
- Cause of the stops in f2/2 and f2/3 (the maintainer's diagnosis): a defect of core-orchestrator 6.0.0, from the case 16 fix, worded more generally than intended. Step 9 says "For a flow file the reply is the routing block and nothing else" for every flow route; Stop rule 4 says "Only running the command would start it, and you never run it"; the output template says "it starts nothing". On a direct request the skill tells the session to stop at the block. In both rounds the session routed to flow-fix-bug, wrote the walker command in Next and asked for "go"; F2 has one prompt, so the bug stayed unfixed (3 of 6 hidden tests).
- Design finding: in f2/1 the session skipped core-orchestrator (already recorded above, in the main finding).
- Design finding: in f3/2 core-orchestrator routed directly to the eng-implement skill instead of flow-code-change; in f3/1, same fixture, it routed to flow-code-change. Routing between a skill and a flow is not stable for the same request.
- From f3/1 (the one round that delegated: walker started, brief written and checked, Haiku implementer, two Sonnet reviewers, one fix round, re-review; 5 of 5 hidden tests passed):
  - The implementer's first attempt stopped because it could not locate the workbench root; the subagent did not get `WORKBENCH_ROOT` or the session-start context.
  - The session then wrote a "Workbench root:" line into `docs/workbench/state.md` and tried to send the implementer a message; the delegation hook refused the message, as designed.
  - A restart with an edited brief was refused once by the hook because the brief failed the checker, then passed.
  - Chained Bash commands (for example `printenv ...; ...`, `echo "exit=$?"`, a `${...:-unset}` expansion, a redirect to /tmp) were denied, and the session retried each alone.
- Without approval (headless), every command that holds a variable expansion is denied, in the main session and in subagents. In B-f3-1 the implementer had `WORKBENCH_ROOT` in its environment but could not use it: its `$WORKBENCH_ROOT` command was denied, and a subagent does not get the session-start context sentence. The delegated path needs the literal workbench path at every point: in the commands the session runs and in what each subagent is given.
- eng-root-cause accepts a test as the reproduction, but the session chose the script, which the list denied, and stopped instead of using the allowed path.
- Without approval, the proof of the cause must be on the allowed list, or the flow stops before the delegated step.
