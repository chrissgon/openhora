# Video identity

- Owner: brand-video-identity
- Language: <the language of the request; the keys, the headings and the words `Own videos`, `Reference videos`, `Ready` and `OPEN-<n>` stay as they are>
- Status: draft
- Ready: <yes | no>   (no while an OPEN-<n> line below is unanswered)
- Date: <YYYY-MM-DD, from `date +%F`>

A figure is the median of the videos named in its citation. Every figure is followed by `(<key>, <source>, n=<n>)`: the key of `references/tokens.md`, where it comes from (`own` or `reference`) and how many videos carry it. One figure before each citation, no quartile, no digit in a label. A figure in this document is never an estimate: it was printed by the aggregate script. Every token with status `measured` is stated once, in its family.

## Pacing
- Cuts a minute: <value> (cuts.per_minute, <source>, n=<n>)
- Shot length in seconds: <value> (cuts.shot_seconds.p50, <source>, n=<n>)
- First cut at second: <value> (cuts.first_cut_s, <source>, n=<n>)
- Share of cuts that are hard: <value> (transitions.hard, <source>, n=<n>)
- Share of cuts that are soft: <value> (transitions.soft, <source>, n=<n>)
- Share of cuts that fade to black: <value> (transitions.fade_black, <source>, n=<n>)
- Words a minute: <value> (speech.wpm, <source>, n=<n>)
- First word at second: <value> (speech.first_word_s, <source>, n=<n>)
<for a token with status `unknown` or `open`: one line with its key and the word `unknown` or `open`, and why (fewer than 3 videos carry it, the method could not measure it, or the videos split in two groups: see Open questions). No figure.>

## Hook
- Words spoken at the start: <value> (speech.words_first_3s, <source>, n=<n>)
- First beat ends at second: <value> (format.hook.end_s, <source>, n=<n>)
- Words in the first beat: <value> (format.hook.words, <source>, n=<n>)
- Videos whose first beat is a question: <k> of <n> (format.hook.question, <source>, n=<n>)
- Videos whose first beat holds a digit: <k> of <n> (format.hook.digit, <source>, n=<n>)
<the end of the hook is noisy; say so in one line>

## Captions
- Words in a subtitle cue: <value> (speech.words_per_cue.p50, <source>, n=<n>)
- Seconds a subtitle cue lasts: <value> (speech.cue_seconds.p50, <source>, n=<n>)
- Band of the frame where burned-in captions sit (0 to 9, a heuristic): <value> (captions_on_screen.likely_band, <source>, n=<n>)
<one line: the cues are the platform's subtitle track, not the captions burned into the picture>

## Motion
- Motion energy: <value> (motion.energy_mean, <source>, n=<n>)
- Zoom events: <value> (zoom.events, <source>, n=<n>)

## Colour
- Average brightness, 0 to 255: <value> (colour.luma_mean, <source>, n=<n>)
- Average saturation, 0 to 255: <value> (colour.saturation_mean, <source>, n=<n>)
<colours and fonts of the brand: when docs/brand/identity.md exists, one line `- <hex codes and font names, copied> (docs/brand/identity.md, line <number>)`; otherwise one line: left to the theme>

## Length
- Seconds: <value> (source.duration_s, <source>, n=<n>)

## Sources
Own videos: <count>
Reference videos: <count>
<one line per skipped file: its reason, never its text>
<with no own video: "No own video yet: every token is marked reference; run this skill again after about 5 published videos.">

## Open questions
<one single line for each split token and each own-against-reference gap: `OPEN-<n>: <the token's key> ...` with the question, the two groups or the two medians with their counts (only figures the aggregate printed for that token), its options and a recommended answer with no figure; `none` when there are none>

## Assumptions
<one line per assumption, each starting `Assumption:`; `none` when every fact has a source>
