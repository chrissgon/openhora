## 2026-12-03: The delegation hook of the claude-code adapter (DLG4; delegation spec #1074, section 5.5, decision D-2)

**Context.** The implementer starts only from a brief that passes `core-task-brief`'s checker, and nothing it does may change `docs/workbench/state.md`. A model can forget both, so the adapter enforces them in code where the harness allows it. The harness is measured offline, on 2.1.335 (binary) and 2.1.42 (type declarations); the pinned 2.1.309 is not available to the cloud executors.

**Measured.**
- The subagent tool is `Agent` (older name `Task`); its input carries `subagent_type`, `prompt`, `name`, `model`, `run_in_background`, `isolation`, `resume`, `cwd`. `PreToolUse` carries `tool_name`, `tool_input`, `tool_use_id` and can deny. `SubagentStart` and `SubagentStop` carry `agent_id` and the resolved `agent_type`.
- Hooks load through the skills-dir link (`claude plugin details` lists them, also for a build whose `hooks` is a symlink), so no installer opt-in or settings write exists for the hook.
- The harness resolves an agent type by lowercasing it and removing white space, dashes and `_`; agents run in the background by default, and the post-tool event then fires at launch with `status: async_launched`.

**Decision.**
- D1. The hook is part of the plugin (`hooks/hooks.json`, linked by `build.py`), standard library only, and not in the measurement fingerprint.
- D2. It denies an `implementer` start with no brief path, a brief that is not a regular file under `<project>/docs/workbench/tasks/`, more than four briefs, a failing brief, `isolation`, `resume`, a `cwd` other than the project, or a check that cannot run or exceeds 45 s in all (fail closed for this type only). It does not deny `run_in_background`.
- D3. The type is compared in the harness's normalised form (NFKC, lowercase, no white space, dashes or `_`), and `SubagentStart` reports an implementer that has no allowed start behind it, since that event cannot block.
- D4. A `SendMessage` to a recorded implementer (name or agent id) is denied: a started implementer is not given new work; a new one starts from a brief.
- D5. The hash of `state.md` (by content, so git status is irrelevant) is stored under the tool-use id and the agent id in a private folder (checked for owner and mode, records written with `O_EXCL|O_NOFOLLOW`); it is compared on the post-tool event (foreground) or when the agent stops (background), under the project stored at the start; a change and a missing record are both reported.
- D6. A `PreToolUse` guard exits 2 when `python3` is missing.

**Deviations from spec 5.5.** The adapter sets `WORKBENCH_ADAPTER=claude-code` through a `SessionStart` hook and `$CLAUDE_ENV_FILE` (when unset), where the spec ties it to a settings opt-in that does not exist; it applies to every session where the pack is installed, writes no settings, and goes with the uninstall. The same hook passes a set `WORKBENCH_ROOT` to the session as `additionalContext` (`The environment variable WORKBENCH_ROOT is set to <path>.`) when it is an absolute path (at most 4096 characters, one clean line) of a folder holding `runtime/flow_walk.py`, and exports it with `shlex.quote` (best effort; a same-valued line already in the env file is not repeated, a different one silences the hook). Unset, empty or invalid, it says and exports nothing, and the path is never derived from the plugin root. This advances #1103 for the set case only; deriving the path when unset stays open. The same deviation note applies. The hook also hooks `SendMessage`, `SubagentStart` and `SubagentStop` and refuses `isolation`, `resume` and another `cwd`, which the spec did not list.

**Limits.** A valid brief named beside contrary instructions passes (the spec asks only for a path); a hook the harness kills is a non-blocking error; the implementer shares the user and can delete the records, so the hook makes a change visible and defends against no adversary; a background run is compared when it stops, and that report goes to the person, not the session.

**Not verified.** Anything on 2.1.309; that the harness runs the hooks for a real call; the exact type string of the plugin's agent; what `${CLAUDE_PLUGIN_ROOT}` holds under the link. The README lists them as checks before `main`.
