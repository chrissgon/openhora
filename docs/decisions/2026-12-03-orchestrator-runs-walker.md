## 2026-12-03: core-orchestrator runs the walker on a direct flow request (DLG fix; maintainer decision)

**Context.** `core-orchestrator` 6.0.0 stopped at the routing block on every flow route, even on a direct request ("find the cause and fix it") with autonomy `end` and `WORKBENCH_ROOT` set. Three places said so: step 9 ("for a flow file the reply is the routing block and nothing else"), Stop rule 4 ("you never run it") and the output template ("it starts nothing").

**Evidence.** In the first counted arm B pilot, rounds f2/2 and f2/3 stopped at the route, printed the walker's command and asked the person for "go". The bug stayed unfixed.

**Decision (from the maintainer).**
- With a flow route, no stop rule applying and `WORKBENCH_ROOT` set, the session runs the walker's command (with `--start`) and follows what the walker returns.
- A task the walker marks `delegate` becomes a brief written with `core-task-brief` and an `implementer` subagent on the model `pick_model.py` recommends. The session never executes a delegated task itself.
- The session never searches the code, diagnoses or fixes the bug itself instead of walking the flow.
- The session stops at the routing block only on a route-only request (Stop rule 4), when the workbench path is unknown (Stop rule 6), or when another stop rule applies. In Stop rule 4 the command is written and not run.

**Change.** `core-orchestrator` 7.0.0 (class x): the description, Stop rule 4, step 9, the output template and one Gotcha. Eval case 17 (new) holds the same bug request as case 15 without the route-only part: the route block, the walker run or attempted, no request for a go, no diagnosis or fix by the session. Cases 15 and 16 are unchanged and keep their intent. The lab has not run case 17 yet.
