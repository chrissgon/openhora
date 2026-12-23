## 2026-12-23: two readings of the router pilot's rule (R2; unknown costs and conditions not decided)

The rule of the router test (`evals/pilots/router/RULE.md`) does not say what two cases give. The supervisor of the test settled both on 2026-12-23, with the reviewer of the specification agreeing, before any run; the author of the specification was not reachable.

- **Unknown costs.** When the cost is unknown for more than 5% of the runs of T or of S among the 124, condition 10 is "fail", as in the earlier form of the rule. The mean is over the lines with a known cost, and the report prints the number of unknown lines of each arm beside it, so that a fail for missing meters is not read as an expensive router.
- **Conditions not decided.** When no condition of S failed and at least one is "not decided" (no timed run, missing recorded lines), the whole decision is "not decided" and T2 is not recommended. One failed condition is enough: S is out and T2 is judged. A missing line of a blind case still refuses the decision.

Tests: `evals/tests/test_pilot_router_drive.py` (`test_unknown_costs_above_five_percent_fail`, `test_what_cannot_be_judged_leaves_the_decision_open`, `test_a_failed_condition_decides_although_another_is_open`).

Rejected: a mean over the known costs alone with no limit (a run with no meter would make a router look cheap), and judging T2 while a condition of S is open (S is judged first).
