## 2026-12-28: a step can end "nothing to do" (R25; issue #1155, part 1)

A week with no planned post ended the topics task as `failed`, so the request stayed open for ever and a retry only sent the notice again; an unanswered numbers question ended the same way. An executor of a step kind may now end its task "nothing to do" with a code the kind declares. The task takes the existing state `cancelled` plus a new column, `tasks.nothing_code`, that says why; the tasks that depend on it and, at the end, the request get the same. A person reads "nothing to do", never "cancelled". `topics-card` (`no_posts_planned`) and `ask-and-wait` (`no_reply`) use it. This supersedes the `failed` end those two kinds had (the entries of PB20 and PB24, not edited).

Why: every reader already takes `cancelled` as over, not a failure and not work done, so a reader nobody remembered is right by itself. The one reader that is not is the withdrawal of a scheduled post after an approval (`runtime/publish_withdraw.py` `after_approval`): the approval can close the request itself, so it withdraws only when the request is `cancelled` and has no `nothing_code`.

Rejected:

- A new word (`skipped`) in `tasks.state`: it rebuilds the central table and about twenty readers must learn it; one forgotten reader leaves a request open or keeps files for ever.
- `done` with a mark: the board would count it as work done and the tasks after it would start.
- The code only in the note: a reader would have to parse a sentence.
- A note `upstream nothing to do: <code>` for the later tasks: a code is no word for a person.

Two guards beside it. A request that carries a stop request is never closed by this rule: it is the cancel's to end, so a request the person cancels never has a code (and a post scheduled for it is still withdrawn). `topics-card` sends no "no posts planned" notice for a week that has a slot approved and not over (`topic-approved`, `drafted`, `scheduled`, `manual`), since the end is final; it fails with `topics_already_approved`. A week of only `published`, `missed` or `failed` slots has nothing left to prepare and ends "nothing to do". A trailing " (...)" is not part of the status (`mkt-publish` writes the job id, the address or the reason there). A status that is not the calendar's (another word, another case, text after the word outside parentheses) fails with `calendar_unreadable`.

Accepted: `ask-and-wait` records `notice_sent` before it sends its closing notice, so after a crash between the two a retry ends the task without sending it: at most once, by choice.

Not done here: a delivery released by an agent's mode, in a request that also has a task with nothing to do, gets no acceptance card, since the request is not counted as completed (`_refresh` in `providers/store/sqlite.py`, `_deliveries_acceptance` from `runtime/ops_round.py`). It goes to a task of its own.

The page is a second pull request: it still draws such a row as `cancelled`.
