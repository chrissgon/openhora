## 2026-12-03: core-orchestrator runs the walker on a direct flow request (DLG fix; maintainer decision)

**Context.** `core-orchestrator` 6.0.0 stopped at the routing block on every flow route, even on a direct request ("find the cause and fix it") with autonomy `end` and `WORKBENCH_ROOT` set. Three places said so: step 9 ("for a flow file the reply is the routing block and nothing else"), Stop rule 4 ("you never run it") and the output template ("it starts nothing").

**Evidence.** In the first counted arm B pilot, rounds f2/2 and f2/3 stopped at the route, printed the walker's command and asked the person for "go". The bug stayed unfixed.

**Decision (from the maintainer).**
- With a flow route, no stop rule applying and `WORKBENCH_ROOT` set, the session runs the walker's command (with `--start`) and follows what the walker returns.
- A task the walker marks `delegate` becomes a brief written with `core-task-brief` and an `implementer` subagent on the model `pick_model.py` recommends. The session never executes a delegated task itself.
- The session searches no code, and diagnoses and fixes nothing outside a skill a walker task names (step 10).
- The session stops at the routing block only on a route-only request (Stop rule 4), when the workbench path is unknown (Stop rule 6), or when another stop rule applies. In Stop rule 4 the command is written and not run.

**Change.** `core-orchestrator` 7.0.0 (class x): the description, Purpose, Stop rule 4 and 6, step 9, the new step 10 (walk the flow, with the walker rerun after each entry, without `--start`), the output template, the Quality criteria and one Gotcha. Eval case 17 (new, five assertions) holds the same bug request as case 15 without the route-only part. The eval case folder has no workbench, so the walker command fails there: the session must quote the error line and stop, and the guard (names no root cause, proposes no fix) relies on that premise. Cases 15 and 16 are unchanged. The lab has not run case 17 yet.

**The literal path.** When the session runs a workbench command (the walker and `pick_model.py` under the workbench's `runtime/`, `evidence.py` under its `scripts/`, `check_brief.py` in the `core-task-brief` skill's `scripts/`), it writes the path `WORKBENCH_ROOT` is set to, never `$WORKBENCH_ROOT`. A headless session without approval denies any command with a variable expansion. A reply that only writes the command (Stop rule 4 or 6 applies) keeps `$WORKBENCH_ROOT`, as cases 15 and 16 require.

**Step 10 (walk the flow).** The walker's `run: session` tasks go to the skill they name, in this session (the diagnosis is that skill's work); `run: delegate` tasks go to an `implementer` with a brief on the model `pick_model.py --skill <skill>` recommends. A walker failure is quoted and stops the walk. The final reply shows `Walker: <command as run>` with its key output.

**Rejected.**
- Keep stopping at the route and require a go: this is the pilot defect.
- Put the path only in the brief: the walker command is run by the session itself, before any brief exists.

**Follow-up for the maintainer.** `core-project-init`'s block items 12 and 13 still show `$WORKBENCH_ROOT`. This change does not edit that skill.

**Description.** To keep it under 1024 characters, the example "validate my idea" was removed from the description.
