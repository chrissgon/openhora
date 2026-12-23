## 2026-12-23: why a post or a pull request was refused is said in the person's language (REFUSAL-NOTE, first slice, #1391)

**Decision.** The reason of a refusal is kept with the key of its phrase and its values (`said`: [key, {field: value}]), beside the English sentence that was always stored. The terminal and the data the page reads say the phrase, whole, in the person's language.

**Where it is kept.** In two JSON objects that exist: the failure record of a step task (`step_state.failure`) for a post, and `payload.effect` of the review that is opened instead of a card for a pull request. There is no new column and no new version of the store.

**What is said.** `runtime/refusal_note.py` says a phrase only when all of these hold: its key is in a closed list; its fields are exactly the phrase's; each value is a short text of one line with nothing hidden in it; and the stored English is exactly what the record makes. So a note or a review stored before, and a later note over an older record (a stopped task), are shown as they are. A value is put in as text and is never read as a template. The words of the text are chosen after the same credential scan as before.

**Which reasons.** Of a post: characters nobody can see, what looks like a credential, a post marked blocked, one already published, one that is not accepted (too long, no time, an image that is missing or not taken: one sentence for all, and the exact reason stays with the publishing skill's own script), an image that went or changed while the post was prepared, a file that is missing. Of a pull request: every reason found when its task stops to ask for approval. A technical detail (the names of branches, the reason of a change set) leaves the sentence the person reads and stays in `payload.effect.why`.

**The sentence.** The person reads the sentence alone: the step and its code (`prepare: content_refused post`) stay in the record. "No effect was opened" is now "The pull request was not opened".

A pull request has its own sentences for characters nobody can see, because a skill wrote its text: the person answers the review and does not ask again.

**No hash moves.** A review has no payload hash. A card of an open pull request has no `said`, and its effect file is as it was. The messaging bridge knows a card it sent by the hash of the decision's text, and reads decisions without naming a channel: such a read gets the stored English, whatever the language of the person being served. Only a read that names the terminal, the page or the conversation is said.

**A change on the way.** When the changes of a run could not be computed, the code went on to an earlier change set of the same request, or said there was none. It now opens the review and says the changes could not be read.

**Rejected.** Finding the phrase again by matching the stored English, as `phrases.localize` does: a changed sentence would stop matching in silence. A column of its own: a new version of the store for what two JSON objects hold already.

**Known limits.**
- `status` is not told who reads, so it follows the project's language (or the language of the line being answered), and not the `sentence_language` of the page's profile. `task` and `pending` do. What closes it: `status` in `runtime/operations.py` takes `"channel_arg": True`, `ops.status` takes `channel`, and `ops_waits.in_status` passes `phrases.sentence_tag(ctx["cfg"], channel)` to `refusal_note.note`.
- Not said yet, and still in English: a task that could not start because there is no change to open a pull request for, or no place for the code in the settings (`refusal` in `runtime/effect_pull_request.py`: the note comes from `fail` in `runtime/ops_task_run.py`, whose record has no place for a phrase); a post whose file is not text, is too large, or is a link or in a protected place; a post with no text, or another part of its document over a limit; a publisher that refused; a publisher that is not set up; an earlier attempt whose outcome is not known; two ledgers; a provider that failed.
- The sentence for a post that is not accepted is also said for a platform with no data file and for a script that could not run, which fixing the post does not solve: the service gives one code for all of them.
- The list of what is not allowed in a pull request comes last in the review's text, so a reply of about 1 MB pushes it out.
- `status` read through the MCP mode gives the said sentence without the step and the code, because it is not told who reads. `task` there gives the stored note.
- `progress` still says the stored note: `runtime/ops.py` hands the raw rows to `runtime/progress.py`.
- The answer about the state still cuts the note at 80 characters, in the conversation and on a messaging app (`_short` in `runtime/ops_say.py`, `state_reply`), and the review of a pull request is still in English on a messaging app (`runtime/messaging_cards.py`). The second slice does both.
- What `run-step` prints when a person types it says the reason in English.

**Golden rows.** None. 0 model calls, 0 lab runs.
