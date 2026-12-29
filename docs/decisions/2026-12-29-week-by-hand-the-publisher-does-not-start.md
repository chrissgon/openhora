## 2026-12-29: a week is offered by hand when the publisher could not be asked at all (#1695; builds on the week by hand, PB29)

**Which failures.** Only the `--check` of `prepare-week` that gave no answer in time, or that failed while the publisher's program cannot even print its `--help` (`providers/resolve.py` `starts`). The step then fails with `not_asked`, and `retry --by-hand` takes it as it takes `not_configured`. A program that starts and answers a failure or a refusal keeps its code. A service that is down is one of those: the publisher ends with the same exit code for it as for other failures.

**Rejected:** reading the error's text (it is free text); reading the exit code (a launcher that could not fetch the program ends with the same codes as the program's own refusal).

**No post twice.** The publisher's ledger cannot be read then, so the week is not offered when openhora's own records say the publisher may have a post of it: a `week-post` or `publish-post` task of one of its posts that is done, running, waiting or blocked, or a calendar row of the week with the status `scheduled` or `published`. A calendar that cannot be read counts too.

**Left open:** a post given to the publisher outside openhora's tasks with no calendar row altered is not seen; nor is a task that was cancelled or failed while the outcome of its publication was unknown. A week published by hand because the account is not connected has the same two gaps.
