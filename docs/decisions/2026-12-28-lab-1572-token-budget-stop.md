## 2026-12-28: the lab's own test pauses no account for a call stopped at its token budget (lab-1572; issue #1572, part B)

Part A (`2026-12-28-runtime-1572-token-budget-stop.md`) left the lab's own test of a skill as it was, for the maintainer to decide: on the `claude-code` adapter the key proxy's 429 at the token budget was read as an exhausted account, so a model run or a grading call was drawn again, without counting, until one fitted the budget. On `agents-dir` no marker matches, so the same run was tried three times. The maintainer said yes on 2026-12-28.

**Decision.** `execution.account_limit` answers None when the key proxy's own count says it stopped the call at its token budget (`budget_stop`, from `meter.json`). It holds for model runs, grading calls and the routing mode, on every adapter. A 429 below the budget, or with a count that is missing or damaged, pauses as before.

**What a test records from now on**, at the budget:

- A model run has the retries every failure of an adapter has, then it is an infrastructure failure and the event is incomplete. Before, on `claude-code`, it could end with a score from a later draw. By the rule that was already there, a run still incomplete after `max_resumes` resumptions is written as `timeout` with score 0.
- A grading call is refused after the grading retries. Before, on `claude-code`, it had no bound.
- A routing prompt fails after one start. Before, on `claude-code`, it was drawn again.

Whether such a run should be graded instead stays open (#1109).

**Kind of measurement change: infrastructure** (retries and pauses). Nothing a run sees changes and no fingerprinted file changes, so the committed fingerprint stands, `eval_status.py measurement` has nothing to write, and no stored line or baseline is touched.

**Saving and loss.** Saved: the same number of tries on every model, and a bound on a grading call. Lost: a Claude run that would have fitted the budget on a later draw now needs a resume, and three resumptions that all end at the budget score 0.

**Rejected.** Taking the 429 marker away: a real exhausted account leaves the same words. A new sentence for the person: not approved, so none is added.
