## 2026-12-28: mkt-engage asks for the workbench root only to send, and a date case in a set-up project (issues #1513 and #1213; class X)

Read in the saved runs of the 6.8.0 test of `core-orchestrator`. Both issues name a cause those runs do not support, so `core-orchestrator` gets no new version.

**#1513: the question about the workbench root.**

- One lab model asked for it in two runs: case 25 run 2 and case 26 run 3, 2 of its 6 runs of these cases. No other saved reply of the test, on any model, asks for it.
- Both questions came after `mkt-engage` was loaded, and both replies said that `mkt-engage` needs the root to continue. Neither spoke of recording a use.
- Cause: Stop rule 6 of `mkt-engage` asked for the root whenever it was unknown, and the rules are checked before any file is created. The root is used only to send (step B6), and in these cases the reply could only go to the inbox.
- It stayed hidden because the fixture of the skill's own drafting case has a `Workbench root:` line.
- Decision: Stop rule 6 holds only when a reply is about to be sent. Step B6 names the `Workbench root:` line of the state file as a source. A send with no known root still asks once.
- Class X, `mkt-engage` 3.0.0: the change narrows when a stop rule holds, and a changed line of `## Stop rules` is class X. A sentence in B1 or B6 alone would contradict the rule, which overrides the procedure.
- Not measured: no case of `mkt-engage` reaches a send, so that a send with no known root still asks once has no run.
- Limit: when the root is asked at B6 and the answer comes in another session, the draft is gone and the next run writes it again. Nothing was sent, so nothing is lost for the person who commented.

**#1213: the date in the format of nearby code.**

Case 18 at 6.8.0, 12 runs:

| Model | Loaded a skill or ran `gate.py` | Read the README | Date as the README says |
|---|---|---|---|
| Sonnet | 0 of 3 | 1 of 3 | 1 of 3, the same run |
| Haiku | 0 of 3 | 1 of 3 | 1 of 3, the same run |
| The two other lab models | 6 of 6 | 6 of 6 | 6 of 6 |

- Cause: in the four wrong runs the README was never opened. The fixture has no `AGENTS.md`, so nothing sends the session to the workbench. The rule the issue asks for is already in `gate.py` (a format cited from code is refused; an asked one names the README's line) and in `shared/references/asking.md` section 1.
- Decision: no new rule. Case 38 is added: the request of case 18 in a project set up with the workbench. Case 18 stays as it is.
- Limit: in a project that was not set up, Sonnet and Haiku can make a small change without opening the workbench, and can still copy the format of nearby code.

Rejected:

- The sentence about the record in the step 2 note of `plan.md`: the question did not come from the record, and it would make many cases run again.
- A change to "else ask once and record it" in the project's instruction file: no saved run asked because of it, and outside a plan, asking once is how a project starts to record its uses.
- A format rule in `core-orchestrator`, `eng-implement` or `asking.md`: none of them is loaded in the failing runs.
- A stronger description of `core-orchestrator`: it already asks to be loaded first, and every session pays for its length.
- Adding `AGENTS.md` to case 18: that would make a known failure disappear.
- The same change to the root rule of `mkt-publish`: publishing needs the root, and no failure was seen.
