## 2026-12-28: a run stopped at its token budget ends, and pauses nothing (runtime-1572; issue #1572)

A run may use `run_token_budget` tokens. At that number its key proxy answers with a 429 of its own. On the `claude-code` adapter the attempts read that 429 as an exhausted account (the marker `"api_error_status": 429`): they paused every run on the account, took the attempt off the count and started the same work again, without end. On `agents-dir` no marker matches, so the same work was started three times.

**Decision.** In the task runtime (`lab.run_skill`) the key proxy's own count is asked as soon as the adapter ends (`execution.budget_stop`, from `meter.json`). A failed attempt at the budget ends the run: one start, no pause, the kind and the reason it had. A count that is missing, lost or damaged says nothing, and the markers decide as before.

**Not changed: the lab's own test of a skill.** It still pauses on one adapter and tries again on the other. To change it moves what a test records, which is the maintainer's decision (#1109 is near it). No fingerprinted file changes. One text of the lab does: its own failure reason now also names the budget when a request was refused only because of reserved tokens; counts, kind and retries are unchanged.

**Rejected.** Taking the 429 marker away: a real exhausted account leaves the same words. Reading the proxy's sentence in the reply: a run can write it, and the count is out of its reach. Trying again up to the retries: the same work meets the same budget.
