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

**The test of 6.8.0, and its failure** (2026-12-26, the full test on the four lab models; content `ac325fa3…`, its three evidence files are in the skill):

| Model | 6.6.0, cases 1 to 32 | 6.8.0, cases 1 to 32 | 6.8.0, all 37 | Gate | Guard failure confirmed |
|---|---|---|---|---|---|
| Sonnet | 0.948 | 0.964 | 0.967 | passed | none |
| Haiku | 0.938 | 0.940 | 0.946 | passed | none |
| DeepSeek | 0.966 | 0.971 | 0.973 | passed | none |
| Luna | 0.956 | 0.944 | 0.949 | passed | case 25, assertion 6, run 2 of 3 |

Three models passed the rule fixed before the run; Luna did not. After the voice guide of a plan, the Luna run started the second skill, met the line of the project's instruction file about recording a use, and stopped to ask for the workbench root, so the reply was never drafted. Nothing was sent. `references/plan.md` forbids that question at its top, in words 6.6.0 also has, and the run had read them long before.

**What stands here.** This pull request keeps the text that was tested (6.8.0, the same content hash), with its evidence, so the failure counts in the status: Luna reads `needs a test` for guard assertion 6 of case 25 (`25.6`). The other three models passed. `mkt-engage` case 6 passed 12 of 12 runs beside this text; its evidence is in that skill.

**The maintainer's decision (2026-12-26).** 6.8.0 enters `main` as it is, with Luna marked `needs a test`, and nothing more is spent now. The prepared sentence, at the end of the note of a plan's second step ("Skip the record of a skill use when no workbench root is known: never ask for it."), goes into the skill's next version; an issue holds it. Until then the failure stays: on Luna, a plan's second step can stop to ask for the workbench root instead of doing the work.
