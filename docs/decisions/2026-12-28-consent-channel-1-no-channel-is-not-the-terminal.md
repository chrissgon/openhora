## 2026-12-28: a call that names no channel is not the terminal (CONSENT-CHANNEL-1)

The operations of a routine took a call with no channel for the terminal. Every shell names its channel, so nothing used it; but a shell that forgot to would have given the person's consent, set a routine's language, approved one whose language nobody was shown, or made a routine that only the terminal and the page may make.

**Decision.** In `runtime/ops_routines.py` the consent, the language, a routine that only the terminal and the page may make, and the approval of any routine need the terminal or the page by name, as `set-mode`, `set-model` and `other-model` do. Reading a routine before its approval stays open.

A yes that is kept for a video or a sound needs it too, when the call carries the hash or the confirmation: `video-draft-approve`, `video-audio-approve`, `video-media-approve`, `video-media-approve-asset`, `audio-keep`, `audio-import` and `audio-starter` (the last two keep a sound with the licence the person states or accepts). The record of a file nobody checked wrote "terminal" for a call that named no channel; it writes the channel that was named. The same call without the yes only shows what there is, and stays open.

**What is left.** These still take a yes from a call that names no channel, or do not ask for one: `ops.approve` for a plan or an acceptance (an effect is refused), `ops.release`, `ops.reject`, `ops.answer`, `ops_steps.set_steps_mode` (it checks the page alone), and `routine_resume` and `approve_policy`, which have no channel argument. Today the table of operations guards them: every shell names its channel and calls only the rows that list it. Whether the functions themselves should refuse is a question of its own.
