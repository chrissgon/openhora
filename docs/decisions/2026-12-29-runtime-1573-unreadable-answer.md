## 2026-12-29: an answer the key proxy cannot read pauses no account (runtime-1573; issue #1573)

When the key proxy of a run cannot read an answer of the provider, it refuses every later request of that run with a 429 of its own. On the `claude-code` adapter the attempts read that 429 as an exhausted account (the marker `"api_error_status": 429`): every run on the account paused and the start was not counted. An overload that the provider reports in the middle of a streamed answer is enough to cause it. On `agents-dir` no marker matches, so there it was already a failure of the adapter.

**Decision.** `execution.account_limit` answers None when the key proxy's own count (`meter.json`) says it turned a request away for this reason (`refused.uncountable` above 0). The attempt is then a failure of the adapter: one try, no pause, tried again inside the retries. This differs from the token budget (#1572), where the same work would meet the same end and is not started again.

**Only the proxy's own refusal counts.** An answer it could not read, with nothing refused after it, says nothing: a 429 in that run is the provider's, and pauses as before. So does a count that is missing, lost or damaged. If the account is exhausted as well, the next start meets the provider's own 429 and pauses: one try is lost, never the pause.

**A limit in dollars is not looser.** It covers all the starts of a run together (#1590). When an answer could not be read, what was spent is not known, so such a run is still not started again. What changes for it is that the other runs on the account go on.

**The lab's own test of a skill gets the same rule**, by the same function: model runs, grading calls and routing prompts. The reply that is graded comes, as before, from a start whose answers were all read. What moves: such a start is now an `adapter_failures` and not a `pauses` in the tally, and the retries bound it: after them it is an infrastructure failure, as on the other adapter; a grading call is refused after its own retries; a routing prompt fails after one start. The maintainer chose the same for the token budget on 2026-12-28 (#1572, part B).

**Kind of measurement change: infrastructure** (retries and pauses). Nothing a run sees changes, no fingerprinted file changes, no stored line or baseline is touched, and `eval_status.py measurement` has nothing to write.

**Saving and loss.** Saved: a pause of every run on the account, up to ten minutes each time, for a fault of one answer. Lost: a run that meets this more times than its retries now fails where it would have gone on.

**Rejected.** Another status code from the proxy (503): the file is part of the measurement fingerprint and of the image's definition, and the count already says it. Taking the 429 marker away: a real exhausted account leaves the same words. Reading the proxy's sentence in the reply: a run can write it.
