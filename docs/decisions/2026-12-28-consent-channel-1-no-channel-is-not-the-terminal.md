## 2026-12-28: a call that names no channel is not the terminal (CONSENT-CHANNEL-1)

The operations of a routine took a call with no channel for the terminal. Every shell names its channel, so nothing used it; but a shell that forgot to would have given the person's consent, set a routine's language, approved one whose language nobody was shown, or made a routine that only the terminal and the page may make.

**Decision.** In `runtime/ops_routines.py` these four need the terminal or the page by name, as `set-mode`, `set-model` and `other-model` do. The rest of a routine's operations are as before.

A yes that is recorded for a video or a sound needs it too: `video-draft-approve`, `video-audio-approve`, `video-media-approve`, `video-media-approve-asset` and `audio-keep`, when the call carries the hash or the confirmation. The record of a file nobody checked wrote "terminal" for a call that named no channel; it writes the channel that was named. The same call without the yes only shows what there is, and stays open.

**Left as it is, on purpose.** The writes to the person's own accounts (`runtime/account_start.py`) only open a card, and the approval of that card already refuses a call with no channel (`ops_grants.effect_refusal`). The other operations of the recordings, the audio, the media of a video and the references read, prepare, search, fetch or remove, and record no yes. The other places only choose words or a path to show.
