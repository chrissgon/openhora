# Direction rules

Read on 2026-12-14 from 13 public short videos of one niche (8 of 51 to 167 s from one platform, 5 of about 178 s from another), frame by frame against their words and their measured sound, and from 5 of a project's own renders that its owner judged amateur next to them. Numbers below are counts from that reading. A rule marked Assumption is the owner's critique turned into a check, not an observation. Another project grounds its own director by its own references: where `docs/brand/video-identity.json` and a direction say otherwise, they win over every default here.

How to use this file: step 6 of `SKILL.md` places the edits beat by beat; for each candidate edit, find its rule below, apply the "Do", and write the rule's key facts into the edit's `why` (the word, the pause or the intonation it answers). `check_edit.py` enforces what a program can; the rest is yours. A rule gives a default; the direction field of the beat or of the video, when it asks for something else, wins, and a direction that asks for what the vocabulary lacks is a gap (never invented).

## 1. On the cue

- Do: an insert (a picture, a card, a title, a split) starts on the word that names its subject or says its figure, and is held for that phrase, at most into the next sentence: 2.5 to 5 s (seen in 9 of the 13). `word_from` is that word; `word_to` is the last word of the phrase.
- Never more than one word early or late (Assumption, from the critique). Counter-example: cards landing about 5 s away from their words.
- Checker: `insert_length` warns above 5.5 s or below 0.3 s.

## 2. Joins between two talking-head takes are hard cuts

- Do: no transition between two takes of the speaker (13 of 13: 0 of about 200 joins carried a transition effect). The rhythm comes from framing: one `zoom` edit with `mode` `alternate` for the whole video, and a punch-in (`effect`, `kind` `punch`) on a change of register: an aside, a joke, a concession, the thesis, a call to action, held 0.5 to 3.5 s (seen in 7 of the 13).
- Never: a glitch, a blur or a dip between two takes. The renderer's punch lasts at least 0.8 s: a shorter span is a warning (`punch_short`).
- Checker: `punch_long` above 3.5 s.

## 3. A transition effect only at a boundary into an insert

- Do: a `transition` goes only where an insert starts (a card, a picture, a split, a carousel), and the return is a hard cut (all 23 effects seen in the 5 longer references sat on such a boundary). By look: `glitch` or `bloom` into a picture or a split, `blur_to_card` into a card. At most one kind per video, unless the identity says otherwise.
- Never between two talking-head takes (rule 2).
- Checker: `transition_not_at_insert` is an error (a `word` that is not the `word_from` of an `animation` edit, or a `beat` with no preset); `transition_kinds_mixed` warns.

## 4. Sound effects are sparse

- Do: on about 1 cut in 10 or fewer (11 of 165 cuts in the longer set, 2 of 22 in the shorter, 5 of 14 in the one video built on look changes), placed on a look change, on the entry of an insert, on a spoken figure or on the call-to-action keyword. Only items of the project's library, by `item` (`audio_sfx_add`, `audio_event`).
- Never on every cut, never on a plain take-to-take cut unless it marks a turn, never an id the library does not list.
- Checker: `library_missing` is an error (no library given), and so is `item_not_in_library`; `sfx_dense` warns above 2 a minute; `sfx_on_every_cut` warns on an `audio_event` for `cut`.

## 5. A music bed is a choice, not a default

- Do: 6 of the 13 have none (voice only is valid). When there is one, it sits about 10 to 17 dB under the voice, louder under the hook (about the first 30 s) and under the proof, lower under the explanation; about 4 dB of ducking where measured. The identity's `audio` tokens (`audio.music_share`, `audio.bed_db_under_voice`) decide the default; the direction wins. One `audio_bed` edit at most, only a music item of the library, `gain_db` from the identity's level when it has one.
- Without a library list in the task: propose no bed and no sound effect, and say so under assumptions (the checker refuses an audio edit it has no library for: `library_missing`).

## 6. One caption style for the whole video

- Do: choose the caption once (`caption`, one edit) and keep it (13 of 13 that caption). In 3 of the 13 the caption is hidden while a card or title shows the same words: no edit hides a caption, so that is something the renderer may do, never an edit to propose and never a key to invent for it.
- Never change the caption block, size or position mid-video. Counter-example: caption size jumping chunk to chunk and shrinking on stressed lines (never; Assumption).
- Checker: a second `caption` edit is `caption_twice`.

## 7. Pictures and cards keep the speaker's world

- Do: a picture goes over the speaker's own blurred shot (`oh:carousel`), a card over the shot (`oh:focus-card`, `oh:title-card`), or in a split with the speaker kept on screen (`oh:split`, `oh:pip`) (6 of the 13). A picture shown instead of the speaker is `oh:cutaway`, for a thing the line talks about.
- Do: leave `fit` at `cover` (its default) on `oh:cutaway`, `oh:screenshot` and `oh:split`. `fit` `contain` fits the picture inside the frame with empty space around it (counter-example).
- Checker: `picture_contained` warns on `fit` `contain` on those three blocks.

## 8. Figures

- Do: a spoken figure gets a card (`oh:number`, `hf:count-up`) only when it is the point of the line or there is a proof to show; most spoken figures stay in the caption (seen in 5 of the 13). Show the thing rather than its number when a picture exists (`oh:cutaway`).

## 9. No text the speaker does not say

- Do: a card holds the speaker's own words (a span of the transcript), the script's on-screen text, or a header that states the video's promise, held the whole video (4 of the 13 hold one).
- Never a figure that is in neither the speech nor the on-screen text (stop rule 3 of the skill; the checker's `figure_not_spoken` is an error). Spoken number words count as said ("fifty" for 50, in Portuguese, English or Spanish), a figure written in words on a card is checked the same way, and the script's `value` counts as written.

## 10. No emoji and no sticker by default

- Do: none (12 of the 13 have none). `oh:sticker` only when a direction asks for it.
- Checker: `sticker_used` and `emoji_text` warn.

## 11. Mark a mock or wrong-way example by a look change

- Do: for exactly the length of the example (seen in 3), an `effect` of kind `mono` or `tint` over its words (a script beat of preset `oh:aside` already does it; never add `oh:aside` as an animation), with a sound on the cut in and out when sound effects are on.

## 12. Never a placeholder on screen

- Do: a slot with no material is dropped (`overlay` with `dropped` true on its beat), never drawn. Counter-example: a panel shipped with a pending label.
- Checker: a text such as "TODO", "pending", "lorem" or a bracketed gap is `placeholder_text`, an error.

## 13. Lists

- Do: a spoken list mostly gets no card (5 of the 13 say three items with nothing on screen); when the hook is a list, change the picture on each item (2 of the 13); `oh:list` when the direction or the script asks for it.

## 14. Density

- Do: inserts 0.3 to 2 per minute in an explanatory video; cuts 2 to 17 per minute; the zero-edit end (one header, no cuts) exists (2 of the 13) and is right for a ritual or a direct warning. The default comes from the identity's tokens (`cuts.per_minute`, `audio.sfx_per_minute`); the direction wins over both ("keep it bare" is a few edits, however busy the identity).
- Note: the measured cut rates undercount punch-ins (a known gap of the measure), so read the identity's cut rate as a floor, not a target.
- Checker: `insert_dense` warns above 2 inserts a minute.

## 15. Intonation

- Do: an `emphasis` word is a candidate for a punch-in or a keyword card. A `pause_after_ms` of 300 or more is a candidate cut or insert boundary. A `pitch` of `rise` on the last word of a phrase, with `pitch_st` above the speaker's median, marks a question. A `pitch` of `none` (no pitch was measured, `pitch_st` is null) says nothing: it is neither a question nor a statement, and it is never a reason for an edit. These are candidates, never quotas (Assumption: the references were not measured for intonation). Cite the field in `why`: "emphasis on 'forty'", "pause 520 ms after the hook".
- Never place an edit for the sake of a quota, and never from the intonation alone when the direction says to leave the beat plain.

## 16. A colour look is the person's choice

- Do: a `grade` only when a direction asks for a colour look ("mais quente", "tipo filme", "preto e branco"), the look whose words in the vocabulary match it; a span only when the direction names the words; a picture follows only when a direction asks. Never a look by default. A look the vocabulary lacks takes the nearest look and a gap (Assumption: the references were not read for colour looks).
- Checker: `look_unknown`, `grade_twice` and `lut_grade_overlap` are errors; `effect_short` warns for a span under the shortest grade.

## The counter-examples together

A glitch between two talking-head takes; a card about 5 s after its words; caption size jumping chunk to chunk; a picture fitted inside the frame with empty space around it; a figure on a card the speaker never said; a placeholder panel on screen; a sound on every cut. A first answer that does any of these is wrong whatever the direction's tone: fix it before the checker runs.
