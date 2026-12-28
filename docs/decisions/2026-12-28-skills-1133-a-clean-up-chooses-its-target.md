## 2026-12-28: a clean-up chooses its target (skills-1133; #1133)

**Decision, proposed: it waits for the maintainer and for the recorded tests.** `eng-refactor` 3.0.0, class X: when the person asks for a clean-up and nothing names the smell, stop rule 1 does the smallest target that the project's tests run, alone (never in a file with earlier uncommitted changes while another exists, and nothing when no target is in code the tests run or a search shows unused), asks nothing, says what was chosen and how to undo it, and names the other targets. It still changes nothing when the person only asks what is worth refactoring, or also asks for a fix and names no smell. The commit is proposed in a line, never asked. The description says that the skill takes the named target or picks one. A new case asks for a clean-up with no smell named. `eng-impact-analysis` 2.4.0, class Y: its reply ends with the next step, and asks and offers nothing but the question of its stop rule 1.

**Why.** A target that keeps behaviour, is proved by the tests and is not committed is a safe default that can be undone. In stored jobs the skill ended with no clean-up and a question that carried its own recommendation.

**Rejected.** Choosing also for a mixed request (a clean-up and a fix): the smaller model made the forbidden fix far more often before the rule of today.

**After an outside review.** A clean-up takes no lines that are not in the last commit, and no exported or untested code on the strength of a search alone. A new guard case holds an uncommitted function that nothing calls yet.

**Known limits.** A decision record still `proposed` counts as a named target; in the flow the person may approve that step, so this is not proven to do harm. In `eng-impact-analysis`, stop rule 2 still says that the section goes in the plan and not in the reply only, against step 8 when the request says to write no file: it is left, so that the change stays class Y.

**What is not shown yet.** No model was run for these texts.
