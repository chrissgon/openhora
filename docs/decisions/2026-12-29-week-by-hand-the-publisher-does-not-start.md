## 2026-12-29: a week is offered by hand when the publisher could not be asked at all (#1695; builds on the week by hand, PB29)

**Which failures.** Only the `--check` of `prepare-week` that gave no answer in time, or that failed while the publisher's program cannot even print its `--help` (`providers/resolve.py` `starts`). The step then fails with `not_asked`, and `retry --by-hand` takes it as it takes `not_configured`. A program that starts and answers a failure or a refusal keeps its code. A service that is down is one of those: the publisher ends with the same exit code for it as for other failures.

**Rejected:** reading the error's text (it is free text); reading the exit code (a launcher that could not fetch the program ends with the same codes as the program's own refusal).

**No post twice.** Judged post by post, not for the whole week. A post is not handed over when a `week-post` or `publish-post` task of it, in another request, is alive or done (in the same request: done, running, waiting or blocked), or when such a task, cancelled or failed, of any request made a snapshot folder at its approval (a job may have been set). The other posts are handed over. This holds for every week published by hand, the account that is not connected included.

**Price:** a post withdrawn cleanly is held back too: the folder stays, and the withdrawal's answer `cancelled` is recorded nowhere.

**Rejected:** holding back the whole week for one post (good posts stay unpublished).

**Left open:** a post given to the publisher outside openhora's tasks with no calendar row altered is not seen.
