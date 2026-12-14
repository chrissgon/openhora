# Writing the script of a video or images post

Read at step 4 of `SKILL.md`, after `../../shared/references/video-presets.md` (the preset vocabulary). The script is the ```script block of the output template.

## Syntax

One `key: value` per line, a key in lowercase, one space after the colon, beats separated by a blank line, `beat:` numbered 1, 2, 3 and so on. A video script opens with a **header** (below), then the beats. The beat keys are `beat`, `line`, `role`, `emphasis`, `on-screen`, `direction`, `preset` and the parameters of the chosen preset. The main text parameter of the preset is the beat's `on-screen` line and is never written under its own name as well; `check_script.py` refuses a parameter the preset does not declare, a main parameter written twice and any field that carries a time.

The header, at the top of the block, before `beat: 1`: one line each, each key at most once, in any order.

```
hook_type: number
title: Three habits that matter
cta_kind: send
send_to: a friend who wants to save
loop: no
pattern: list
```

`hook_type` (one of contrarian, mistake, result, curiosity, number, question, story) and `title` are always written for a `reel` or `video`. `cta_kind` (save, send, comment, follow-up-video) is written because the script has a `cta` beat; `send_to` (at most 40 characters) only when `cta_kind` is `send`. `loop` (yes or no) and `pattern` (list, myth, story, problem-solution, before-after, steps) are optional: write them only when the script is built that way. `direction` (at most 300 characters) is optional too: the person's words for the whole video, such as "calm, no fuss". A carousel or static post has no header.

## The three fields of a beat

A beat of a video script holds three different things, each in its own field, so that nothing the person says, nothing the viewer reads and nothing the person asks of the edit is mixed with another:

| Field | Holds | Who reads it |
|-------|-------|--------------|
| `line` | the speech: the exact words the person says, and the only words spoken | the person (as a teleprompter), the transcript alignment |
| `on-screen` | the text the viewer reads on the screen: the person's exact words, the main parameter of the beat's preset, written only with a preset | the renderer, which draws it |
| `direction` | what the person asks of the edit for this beat: free words for the director ("slow, let it breathe", "a quick push in here", "show the notebook"), optional, in the person's own voice | the director of the edit, and no one else |

A direction is never spoken and never shown: it is the person's words to the director, and no program draws it, aligns it or counts it. Write one only when the person gave one (in the request, the calendar slot or the material) or asked for some ("add some directions for the edit"); a script nobody asked directions for has none. When the person asks you to add them, write them yourself as proposals: what to show, the pace, the feel of the beat, drawn from the material and the voice guide, in short plain words, on at least two beats and never on every beat by habit, and list under Assumptions `Assumption: the directions are proposals, not the person's words`. A figure, a name or a claim belongs in `line` or `on-screen`, never only in a direction: a direction that holds a number the person never says or shows is a number nobody will see. A direction that copies the beat's `line`, or holds the whole line and at most 3 other words, is refused (`direction_repeats_line`): the speech goes in `line`. Quoting words of the line to pin a moment ("zoom when I say ...") is fine. An m:ss time and a time range are refused in a direction, as in other text fields; a direction is never read by the render.

A move the vocabulary lacks (a zoom, a faster cut) goes, as the person's own words and with no m:ss time, into that beat's `direction`, where the director reads it. A time and a colour outside the palette tokens are not written in any field: name each under `Left out` in the person's own words, with the reason.

Check each direction at step 9 of `SKILL.md`: it is there only because the person gave or asked for it; it holds no figure, name or claim that is not in a `line`, an `on-screen` or the material; it does not copy its beat's line; when you wrote the directions as proposals, they are on at least two beats and listed under Assumptions.

Every beat of a video script also carries `role:` (hook, setup, point, proof, turn, payoff or cta), and `emphasis: punch` only where a punch-in is wanted (otherwise leave `emphasis` out). Beat 1 is the `hook`; the `cta` is the last beat.

Example of a `number` beat: the label is the on-screen text and the figure is `value`.

```
beat: 3
line: That habit saved me 340 euros in one month.
on-screen: euros saved in one month
preset: number
value: 340
```

Writing `on-screen: 340` is wrong: the label is the text, `value` holds the figure.

Example of a `split` beat: the speaker keeps the top half and the picture fills the bottom half; `side` names the half the picture takes.

```
beat: 4
role: proof
line: Here is the receipt next to my notes, and you can see the total drop.
on-screen: The receipt
preset: split
asset: a photo of the grocery receipt beside the notebook
side: bottom
fit: cover
```

## The block's template

A `reel` or `video` script, header first, as a filled-in example in fictional words: replace every line with your own, keep the shape. The header lines `hook_type`, `title` and `cta_kind` are always written; `send_to` only when `cta_kind` is `send`; `loop`, `pattern`, `emphasis` and `direction` only when the script is built that way or the person gave one (here `loop: no`, `pattern: problem-solution`, one `emphasis: punch` and three `direction` lines, one for the video and two for beats). The example passes `check_script.py`: a `number` hook carries a digit, the title uses words of the hook line, the `payoff` is beat 4 of 5 and the `cta` is the last beat.

```script
hook_type: number
title: Habits cut my spending
cta_kind: send
send_to: a friend who wants to save
loop: no
pattern: problem-solution
direction: calm and plain, no fuss

beat: 1
role: hook
line: 3 habits cut my spending by 340 euros in one month.
on-screen: Habits cut spending
direction: start fast, hold on my face
preset: keyword

beat: 2
role: point
line: First, name every euro on the first of the month so each one has a job.
direction: show the budget sheet and let it breathe
preset: cutaway
asset: a screenshot of the monthly budget sheet
fit: cover

beat: 3
role: proof
emphasis: punch
line: Together those habits saved me 340 euros, and the month felt calmer.
on-screen: euros saved in one month
preset: number
value: 340

beat: 4
role: payoff
line: Small habits cut my spending because each one removes a decision I used to avoid.

beat: 5
role: cta
line: Send this to a friend who wants to spend with intention.
```

The choices behind each line: `hook_type` is one of contrarian, mistake, result, curiosity, number, question, story; `cta_kind` one of save, send, comment, follow-up-video; `role` one of hook, setup, point, proof, turn, payoff, cta; `preset` one of the vocabulary's; a beat with no animation has only its `role`, its `line` and, when the person gave one, its `direction`.

A `carousel` or `static` script has no header, no role, no emphasis and no direction: each beat holds `beat` and the `line` the image carries, and nothing else.

## Video formats (`reel`, `video`)

- A beat is one spoken thought, written as the exact words the person says, in the slot's language, in short spoken sentences. The lines together are everything the person says. Every fact in a line is on step 3's list.
- Length: as long as the user says, and inside the format's `Duration:` line of the reference. **One speech rate everywhere: 2.5 words per second** (150 words a minute). The default target is 60 to 90 seconds, 150 to 225 words, 120 seconds (300 words) at the most; when the user gives no length, aim at that and list it under Assumptions. A shorter or longer script is allowed and `check_script.py` only warns.
- Order: the voice's post structure, hook first.

## The roles

| Role | What the beat does | Example line (the function matters, not the wording) |
|------|--------------------|------------------------------------------------------|
| `hook` | the first beat: the promise or the claim | "Most people rehearse the wrong interview answer." |
| `setup` | the context the point needs | "I have coached engineers through hiring loops for years, and one habit sinks them." |
| `point` | one idea that keeps the hook's promise | "First, answer in the order the interviewer asked." |
| `proof` | an example, a number or a quoted verse that backs a point | "In one mock round, switching the order made the answer half as long." |
| `turn` | the reversal or the twist | "But the real problem is not the order." |
| `payoff` | the answer the hook opened; sits late | "Lead with the decision, then give the reason, and the answer stays short." |
| `cta` | the one ask, the last beat | "Send this to someone preparing for an interview this week." |

## The eleven rules: what the checker enforces, what you judge

The checker reads a **closed predicate**: a count, a digit token (a run that starts with a digit, with `.` or `,` inside), a word of a language list in `../../shared/references/video-presets.json`, a quoted span. It never judges taste: the quality half of each rule is yours, at step 9. A script with a header or a role is a version 2 script and every rule below is a refusal (`"problems"`), except where it says warning; a script with neither is a version 1 script, and the same rules are warnings, so that it keeps passing.

| # | The checker enforces | You judge |
|---|----------------------|-----------|
| 1 Open with the promise | beat 1 has role `hook`; its line has at most 18 words (a line that starts with an opener phrase of the language list draws a warning, never a refusal); by `hook_type`: `number` has a digit token in its first sentence, `question` ends with `?`, `mistake` and `contrarian` hold a negation word | the line makes a claim a viewer wants resolved; a `result` or `curiosity` hook withholds the method |
| 2 The title mirrors the key phrase | `title` has 3 to 5 words, each a word of beat 1's line; beat 1's on-screen text, if any, holds 2 to 5 words of that line | the title is the phrase a viewer would remember |
| 3 Open a loop, close it late | a `payoff` beat exists, comes after more than half of the beats that come before the `cta`, and holds a word of the title that is not a stop word | the payoff answers the hook, not merely repeats it |
| 4 One idea per beat | a line over 30 words is refused; a line under 8 words warns, except a `turn` | one idea per beat |
| 5 A visual event at least every 6 s | a warning when a run of beats with no preset and no `emphasis: punch` holds more than 15 words | events fall where the idea changes |
| 6 Each preset serves its idea | a `list` has 2 to 4 items; a `number` beat's `value` is a digit token of its own `line` and of the material | each preset serves its idea, and the picture is not one preset over and over |
| 7 Match the pattern to the roles | when `pattern` is written, the roles (or presets) its row needs are present | the `turn` really states the truth |
| 8 End on one CTA | exactly one `cta` beat, the last, of at most 20 words; `cta_kind` written; `send_to` written for `send` | the line before it is the payoff, not a recap; the ask is specific |
| 9 The register leaves room | with `--register calm`: at most one preset per 20 words, no `emphasis: punch` on a `turn` or a `payoff`, and a quoted span of 3 words or more is a `quote` beat with its `author` | the script fits the voice file |
| 10 No invented facts | every digit token of a spoken line is a digit token of the material | every name and every quoted verse exists in the material, or is left out (a number or a name the material lacks is Stop rule 4, not a rule of this table) |
| 11 Length | a warning, never a refusal, when the spoken words are outside 150 to 225 (300 is the most) | the length fits the content |

Also checked: with `loop: yes` the video ends where it begins, with no end card: a last line with a goodbye word of the language list draws a warning, never a refusal.

## What to pass to the checker

- `--language <the slot's language, as the calendar writes it: EN, PT-BR>`: without it the checks that read the word lists are skipped with a warning.
- `--register calm` when the voice guide's `## Register`, `## Spoken register` or `## In one sentence` section holds the word calm, quiet, gentle, devotional, reverent or serene; `--register neutral` otherwise. The word list is a heuristic and never blocks anything: whichever register you pass, list `Assumption: <calm|neutral> register (<the word the guide uses, or: the voice guide does not state one>)` under Assumptions, so that the person can correct it.
- `--material <file>` once for each file of step 3's material (text files only: a file that is not UTF-8 text is skipped with a `material_unreadable` warning, and a text file over 2 MB is read up to its last whole word with `material_truncated`), and `--figure <token>` for each figure the user stated that no file holds (the post's Claims and sources table needs a row for it, with `the user's words` as its source: the checker refuses a `--figure` with no such row): without them rule 10 and the material half of rule 6 are skipped with a warning.

A warning is read, never ignored: fix it when you can, and list what stayed in the reply.

## Each beat's picture

- From the vocabulary only. A beat carries one preset with its parameters as the vocabulary declares them, or none (the person just talks, and the beat has only its `line`).
- The on-screen text goes in `on-screen` and nowhere else. It is the few words worth reading, not a second copy of the spoken line. On the hook beat, the on-screen text, when there is one, repeats 2 to 5 words of the hook line.
- A `number` beat is only for a number on step 3's list, with the value written as the material gives it and the unit in the label, and with that figure written in the beat's own `line` as digits.
- A layout preset (`cutaway`, `pip`, `split`) only when the user or the material says the person has something to show. Its `asset` is a description in words of what to show, never a file name, a path or a link.
- Let the presets differ where the ideas differ: not every beat needs a `keyword`. Leave optional parameters (`icon`, `color`) out unless the voice or the strategy asks for them.

## The aside: a candid beat

`aside` is the one preset of kind `effect`. For its beat the speaker's own shot turns black and white and the voice gets an echo; a hard cut then brings back normal colour and dry sound, as if that bit were an outtake left in by accident. The speaker stays on screen, the captions keep their normal look, and nothing sets the cut: both edges are always hard cuts. Its parameters: `echo` (`light` or `strong`, default `light`) and, as `on-screen`, an optional `label` of at most 40 characters.

The line of an aside is **short and candid**: a confession, a thought said half to oneself, never the point of the video. Two uses:

- **The cold-open hook**: an out-of-context confession before the video starts properly. On the hook, a label (if any) repeats 2 to 5 words of the line, as any on-screen text of the hook does.

```
beat: 1
role: hook
line: Honestly, I almost quit baking bread after my fifth flat loaf.
preset: aside
echo: strong
```

- **A candid aside mid-video**: a self-deprecating remark or a candid pause, usually a `turn` or a `setup`.

```
beat: 4
role: turn
line: Which, to be fair, took me way too long to figure out.
on-screen: not my finest hour
preset: aside
```

The checker refuses an `aside` beside a layout (`effect_with_layout`: the speaker must be on screen, and a beat holds one preset anyway). It takes any role, and it counts as a visual event for rule 5, as any preset does. How many asides a video holds, and whether a punch-in shares its beat, is the director's judgement, not a rule of the script.

## What the vocabulary does not offer

A colour that is not a palette token, a font, a transition that is not listed, a sound (the `aside`'s echo is the only sound treatment, and it is the preset's, not a free choice), a position that is not listed: not written. Use the nearest allowed value or none, and say what was not available in the reply's `Left out`.

## No time of any kind

No timestamp, no duration, no "at 0:05", no "for 3 seconds" as a beat's timing, in any field. The program places each preset over the words of its beat's line. A figure the person says as a fact ("it took me 10 minutes") is content and stays in the line.

## Image formats (`carousel`, `static`)

- A beat is one image: its `line` is the exact text the image carries, in the slot's language, within the reference's limits. The beats have no preset, no `on-screen` and no asset. A static post has one beat.
- The number of beats stays inside the format's `Items:` line of the reference (a static post has one image); when the reference marks a limit `not checked`, say so under Assumptions.
- When the reference says the format is described but not yet produced, write it anyway and say in the reply that nothing makes its images yet.
