## 2026-12-28: eng-code-review asks for the change before its intent, and asks once (951; version 2.0.0, two stop rules changed, approved by the maintainer on 2026-12-28)

**Fault.** The rule for a missing intent came before the rule for a change that cannot be read, and its reply template had room for one question. A person who asked for the review of a pull request that cannot be read was asked about the intent first, or was stopped twice. On 1.4.0, case 7 has failed runs, one of them a guard assertion (`lab-20261228T144716Z-c0994a27`, committed unchanged).

**Decision.** The change goes first. When it cannot be read, one fixed question asks for the change and for what it is for at once, and recommends a patch file that holds both. A commit message that says what the change does is an intent. A plain yes accepts a recommended answer, as `shared/references/asking.md` says.

**Rejected.** Only swapping the two rules (the person is still stopped a second time). Two numbered questions with a condition on the second (in the trials a model left the second one out). Recommending the only task of the backlog for a change nobody has seen (a yes would make a guess the intent).

**Cost.** `## Stop rules` changed, so the class was X and a full test was needed. Cases 6, 7 and 8 moved here from the change that added cases to six engineering skills; cases 9 and 10 were new.

**Approval.** On 2026-12-28 the maintainer approved both stop rules, and counted as met a trial probe (a patch file that holds the commit messages and the diff is enough, and nobody is stopped again) that passed 5 of 6 runs.

**Result.** The full test of 2.0.0 passed the gate on the four models measured, with no guard failure: the mean with the skill was 0.972 to 0.996 over 30 runs on each, and the gain on the result was 0.30 to 0.42 (`lab-20261228T210742Z-9243bd42`, `lab-20261228T211530Z-c72a5a1f`).

**Known limits.** For a pull request, the person may not have the branch, and the two commands of the recommended patch file need it; they can still send the host's diff and one sentence. The question for a change that cannot be read is the same when the request already says what the change is for. The probe missed 1 of 6 runs. `SKILL.md` is over the 5,000-token advice, as it was before. Other skills where two stops can hold at once were not changed.
