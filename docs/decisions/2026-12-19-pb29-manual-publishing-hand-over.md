## 2026-12-19: A week published by hand is handed over in the chat, and its address comes back from it (PB29; hard limit, adds limit L88)

Package PB29 (issue #1140), wave D2. Specified in the package's task doc; this entry records what was built and the choices made inside it.

**What.** `prepare-week` has two manual modes. `manual-chosen`: the routine argument `manual=yes`, and the publisher is not even asked. `manual-none`: `publisher:<platform>` resolves nothing. In both, the week opens no decision, adds no `week-post` task, schedules no job and never calls the publisher's `check` or `preview`. Each post becomes a hand-over record in `<data dir>/handovers/<platform>/<key>.json` (path, slot, lead time, the image's path and sha256; never the text). The choice of mode is covered by the routine's hash, because `manual`, `lead_minutes` and `account_kind` are step arguments of the flow, checked when the routine is created (`ops_routines._check_flow`).

**The timer.** The messaging bridge's own tick (`--notice-every`, 60 s by default) sends a hand-over from `slot - lead` (15 minutes by default, 5 to 120) to one hour after the slot (marked late), then it is `missed`. The service's dispatcher (30 s) and the scheduler (5 min) were not used: there is no scheduler job, so nothing a person can approve or that can publish exists. One reminder goes at 21:00 in the slot's own offset, or at the end of the hour of grace if later. A week prepared later names the earlier hand-overs that were missed or never marked, once.

**Chain of the hard limits.**
- I1: a post's image goes only as the exact bytes `attach-image` recorded, and only to a sender the approval guard covers. `attach-image` now records the sha256 in each `attached` entry (a correction of its result, with its two tests updated); `ops_handover.handover_parts` reads the image through `ops_post_image.read_image` against that hash, and `messaging_post_image.send_image` hashes the bytes again before sending. A changed, missing or not attached image sends no file and says why.
- I2: an address and a calendar cell are written only when the address matches the platform data file's form (`manual_document.check_address`: one printable token, cut at its first `?` or `#`, the scheme, no user or port, a host listed in `post.url.hosts`, a full match of `path_pattern`). No platform host or path is a constant in the manual modules.
- I3: only a listed sender's reply, in that chat, to a hand-over message, where the sender is in `sent_to` and still passes the guard, can record an address. A group chat, an unlisted sender or another chat is dropped by `drop-unlisted` and the row `reply` before anything is read; the operations helpers also check that the sender is listed in the project's configuration.
- I4: manual mode opens no decision, adds no task, schedules no job, calls no publisher. The grant `approve-effect-publish` is the right to receive a post and to send back its address; its text in `GRANT_TEXT` says so.

**Answers to the open questions (recommendations taken).** Q1 a lead of 15 minutes, set by the routine in 5 to 120. Q2 the image as a document, not a photo, so the platform does not recompress it. Q3 the reminder at 21:00 local to the slot. Q4 a second address replaces the first and the reply says so. Q5 a missed hand-over is not sent late beyond the hour: it is named in the next week's summary. PB23's step arguments pass through: a flow that sets `manual`, `lead_minutes` or `account_kind` has them checked at routine creation.

**Deviations from the doc, each small.**
- The class `HandOvers` lives in `runtime/ops_step_handover.py`, not in `ops_step_seams.py`, which would have passed its 1200-line budget. `earlier` and `listed` take the calling `task_id` first, for the caller check the other services make.
- The sentence fields `where` and `key` collide with the parameters of `phrases.text`, so the phrases use `place` and `post`.
- `expected/pb29.json` also adds `run_limits.NUMBERS: [88]`.
- The helpers `handover_parts` and `handover_mark` check that the sender is listed, which the guard alone (a policy per channel) does not.

**Known properties, not defects.**
- `bridge.deliver` scrubs machine paths and localizes dates in every message, so a caption that contains a path or the exact shape "Wed 21/10/2026" may reach the person altered. The record holds the caption as written; the person can take it from the project.
- A hand-over deferred for one chat but sent to another is not retried for the deferred chat: the record is already `sent`.

**Not done here.** `runtime/handlers/published_posts.py` (the listing of posts published by hand outside the steps); a possible double hand-over when two bridges of different platforms serve one project; pruning of the new records by upkeep. No skill file changed, so no bump and no lab case.
