## 2026-12-26: core-orchestrator chooses the work with the light router's words (ITEM-1462, issue #1462)

**What.** `core-orchestrator` goes from 6.7.0 to 6.8.0 (class y).

- One choice, two copies, tied by a test (`runtime/tests/test_choice_one_text.py`): the routing table makes the light router's tested list exactly, the code table of step 3 has the list's words, and the rule "One deliverable: a skill" stands in both and in step 2 of `SKILL.md`, which a code request reads. Not tied: the planned rows, a built row outside the tested list (`ops-branch-sync`) and the ticket row. Sixteen rows of the routing table changed: thirteen built lines take the list's words and three planned lines the words of pull request #1418.
- The four moves of pull request #1246 (the plan check to `references/needs.md`; step 9's clauses to `references/plan.md`; one sentence of "When not to use" removed), without its change of `gate.py`. The checks of a `Plan:` line go to `references/needs.md` and not to `references/plan.md`: step 8 checks them, `needs.md` is open by then, and a request for the route only never opens `plan.md`.
- The table of shapes became three lines, `owners.md` is searched and not read whole, and the routing table lost its list of built flows and one repeated bullet.
- Five new cases: 33 to 35 from pull request #1418, 36 (a better screen is design work) and 37 (a pasted message orders other work). Cases 1 to 32 are unchanged.

**Size**, in bytes of the files the text tells a model to read, `shared/references/asking.md` included; "after" leaves out the lines a search of `owners.md` returns:

| Request | Before | After |
|---|---|---|
| Not code, an input missing | 43,345 | 38,848 (-10%) |
| Not code, nothing missing | 38,174 | 38,848 (+2%) |
| Code, standard or large, an input missing | 44,724 | 37,327 (-17%) |
| Not code, with a plan | 51,526 | 47,367 (-8%) |

`SKILL.md` goes from 19,562 to 18,699 and `references/routing.md` from 12,429 to 13,125: the tested lines are longer.

**Rejected.** Generating the routing table or the list from one source: a comparison changes no proven file of the light router. Copying the light router's other rules: they belong to a call with no tools. Removing the catalog of sources from the skill: a separate change with its own full test.

**The price of the lock (principle 13).** From now on, a change of a shared line needs a new test of the light router as well as one of the skill. A new skill can still take a row in the routing table and wait outside the list.

**Proof.** Offline tests only; no model ran. The test to run is the full one, with `mkt-engage` case 6, which installs this skill. **Pass rule, fixed before the run:** on each lab model the gate passes, no guard failure is confirmed, and the mean over cases 1 to 32 is at most 0.05 below that model's mean of 6.6.0. If it fails, the text is fixed and the new version is tested; the same version is never run again for a better draw. The run also says whether the models search `owners.md` or read it whole.
