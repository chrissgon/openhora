## 2026-12-28: eng-code-review asks for the change before its intent, and asks once (951; version 2.0.0, a stop rule changes, waits for the maintainer's yes)

**Fault.** The rule for a missing intent came before the rule for a change that cannot be read, and its reply template had room for one question. A person who asked for the review of a pull request that cannot be read was asked about the intent first, or was stopped twice. On 1.4.0, case 7 has failed runs, one of them a guard assertion (`lab-20261228T144716Z-c0994a27`, committed unchanged).

**Decision.** The change goes first. When it cannot be read, one fixed question asks for the change and for what it is for at once, and recommends a patch file that holds both. A commit message that says what the change does is an intent. A plain yes accepts a recommended answer, as `shared/references/asking.md` says.

**Rejected.** Only swapping the two rules (the person is still stopped a second time). Two numbered questions with a condition on the second (in the trials a model left the second one out). Recommending the only task of the backlog for a change nobody has seen (a yes would make a guess the intent).

**Cost.** `## Stop rules` changes, so the class is X and a full test is needed. Until it passes, the skill reads `needs a test`. Cases 6, 7 and 8 moved here from the change that added cases to six engineering skills; cases 9 and 10 are new.
