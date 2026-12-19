## 2026-12-19: A week published by hand is handed over in the chat, and its address comes back from it (PB29; hard limit, adds limit L88)

Package PB29 (issue #1140), wave D2. Specified in the package's task doc; this entry records what was built and the choices made inside it.

**What.** `prepare-week` has two manual modes. `manual-chosen`: the routine argument `manual=yes`, and the publisher is not even asked. `manual-none`: `publisher:<platform>` resolves nothing. In both, the week opens no decision, adds no `week-post` task, schedules no job and never calls the publisher's `check` or `preview`. Each post becomes a hand-over record in `<data dir>/handovers/<platform>/<key>.json` (path, slot, lead time, the image's path and sha256; never the text). The choice of mode is covered by the routine's hash, because `manual`, `lead_minutes` and `account_kind` are step arguments of the flow, checked when the routine is created (`ops_routines._check_flow`).

**The timer.** The messaging bridge's own tick (`--notice-every`, 60 s by default) sends a hand-over from `slot - lead` (15 minutes by default, 5 to 120) to one hour after the slot (marked late), then it is `missed`. The service's dispatcher (30 s) and the scheduler (5 min) were not used: there is no scheduler job, so nothing a person can approve or that can publish exists. One reminder goes at 21:00 in the slot's own offset, or at the end of the hour of grace if later. A week prepared later names the earlier hand-overs that were missed or never marked, once.

**Invariants (as the task doc numbers them; each is a test).**
- I1: the image's bytes are the attached ones, or nothing goes. A file is sent only when the project's file, read without following a link, hashes to the sha256 `attach-image` recorded for that post and path (`ops_post_image.read_image` in the operations layer, and `messaging_post_image.send_image` hashes the bytes again). Otherwise no file is sent and message 1 says why. `attach-image` now records that sha256 in each `attached` entry (a correction of its result; its two tests were updated). A content file whose `Image` line names another path than the attached one sends no file.
- I2: a hand-over goes only to a private chat of a listed sender whose profile covers `effect:publish`; `handover_parts` refuses any other channel or sender (`ops_actor.guard`, plus the listed-sender check added in `ops_handover`). With notices `count` no caption, comment or image is sent.
- I3: an address is recorded only when `manual_document.check_address` accepts it against the platform data file's `post.url` read at that moment (cut at its first `?` or `#`, the scheme, no user or port, a listed host, a full match of the path pattern). No platform host or path is a constant in the manual modules. Anything refused writes nothing.
- I4: a line becomes an address only when it is a reply in a private chat to a ledger record of kind `handover` of that chat, from a listed sender who is in `sent_to` and still passes the guard. An unlisted sender and a group chat are dropped before any row reads the line.
- I5: manual mode never publishes: no `week-post` task, no `effect` decision, no scheduler job; no `check`, `preview` or `publish` call, and for `manual-chosen` not even `provider`.
- I6: no new scheduler job; the hand-over is sent from `Bridge._tick`.
- I7: timing. Nothing is sent before `slot - lead_minutes`; after the slot the first line is `HANDOVER_LATE`; one not sent by `slot + 60 min` is `missed` and never sent; the reminder goes at most once, at or after `remind_at`.
- I8: one cell. `mark_manual` changes only the status cell of the one row whose Content cell is the post's path, from `topic-approved` or `drafted` to `manual`.
- I9: a week with a resolving publisher and no `manual` is unchanged from PB22.
- I10: no post text in state or records. No step result, hand-over record or ledger record holds a caption or comment.

**Answers to the open questions (recommendations taken).**
- Q1: the grant `approve-effect-publish` gates a hand-over, its text widened; the project of a manual platform must grant it to its sender. No new group.
- Q2: the reminder comes at 21:00 in the slot's own offset, or an hour after the slot when that is later.
- Q3: a second valid address for the same post replaces the first, and the reply says which one it replaced.
- Q4: short links are refused, as "exactly one of the platform's hosts" says; the refusal says to copy the post's own link.
- Q5: `--notice-every` above 300 seconds would break the 5-minute promise; this is stated in the docs and not capped.

**Deviations from the doc, each small.**
- The class `HandOvers` lives in `runtime/ops_step_handover.py`, not in `ops_step_seams.py`, which would have passed its 1200-line budget. `earlier` and `listed` take the calling `task_id` first, for the caller check the other services make.
- The sentence fields `where` and `key` collide with the parameters of `phrases.text`, so the phrases use `place` and `post`.
- `expected/pb29.json` also adds `run_limits.NUMBERS: [88]`.
- The helpers `handover_parts` and `handover_mark` check that the sender is listed, which the guard alone (a policy per channel) does not.

**Known properties, not defects.**
- `bridge.deliver` scrubs machine paths and localizes dates in every message, so a caption that contains a path or the exact shape "Wed 21/10/2026" may reach the person altered. The person can take the post from the project.
- A hand-over deferred for one chat but sent to another is not retried for the deferred chat: the record is already `sent`.

- The check that keeps a post from being handed over twice reads the week service only: a post another request still has open, or has approved (its task is done), is `already_open`. The publisher's ledger cannot be read without calling the provider, which manual mode never does (I5). Three paths remain, each a hand-over message to the person and never an automated second publish: (a) a `publish-post` or `week-post` task that ended `failed` with its answer lost while the ledger says pending: the post may be live and is still handed over; (b) a post published by the skill's own job, with no runtime task, is handed over again; (c) the reverse order, a week prepared by hand first and then a publish-mode week: PB22 does not read the hand-over records, and the publish still needs the person's card approval.

**Not done here.** `runtime/handlers/published_posts.py` (the listing of posts published by hand outside the steps); a possible double hand-over when two bridges of different platforms serve one project; pruning of the new records by upkeep. No skill file changed, so no bump and no lab case.
