## 2026-12-20: The size of core-orchestrator's SKILL.md falls from 3,279 to 3,114 words by four moves to the references (ITEM-ORCH-SIZE, EFF minimal stage 2, issue #1126)

**What.** `skills/core-orchestrator/SKILL.md` goes from 6.7.0 to 6.8.0 (class y), 3,279 words to 3,114 by `len(text.split())`. Every move is verbatim, to the reference that is read in the case it serves. No stop rule, Step 0, the output template or the external-content line was touched.

- M1: step 5's plan check moves to `references/needs.md`, section "The plan check" (its self-link written as a code span, since a link to itself does not resolve); step 5 skips it on a route to a skill of step 3's code table (no skill there has a row in `needs.md`).
- M2 (the form of a missing path to `references/owners.md`) was not made: that file is a generated copy of `contracts/project-layout.md` and the validator fails on an edit. It waits for the supervisor's decision.
- M4: the sentence on a deliverable that a routing row gives to a skill leaves "When not to use"; step 2's `direct` row says the same.
- M5: the quality criterion on the checks of an existing `Plan:` line moves to `references/plan.md`, section "Checks of a plan".

`scripts/gate.py`'s non-small `Next:` line says `follow its step 5` where it said `at its step 5, read its references/needs.md`; its tests follow. The size test's ceiling is 3,114. A new test, `test_orchestrator_needs_code_rows.py`, keeps M1's skip true: no skill of step 3's table has a row in `needs.md`.

**Not reached.** The stage 1 limit of 2,890 words cannot be reached without moving Step 0, the output template or a stop rule (decision D10 of the plan: accept the count reached as the new ceiling).

**Given up (principle 13).** A model on a non-code route makes one more file read for the plan check's detail; the quality criteria for the `Plan:` line are read only when a plan exists.

**Proof.** Offline tests only so far. A full test of `core-orchestrator` (with ITEM-2 and ITEM-3) and the pilot arm `orch` on f4 decide whether it is kept.

Review change: the criterion that a missing input with an installed owner gets a `Plan:` line stays inline in SKILL.md, since it checks an omission; only the checks of a plan that exists moved. The moved passages in `needs.md` and `plan.md` have a lead-in sentence and no instruction to read the file they sit in.
