# The tokens of the video identity

The closed list is `tokens.json` in this folder; both scripts read it, and a test keeps this table equal to it. A token is `measured` when at least 3 videos of its source carry it, otherwise `unknown`. A video that lacks a fact (its block's method is `not_fetched` or `unknown`, or the value is null) does not carry it; a missing fact is never 0. A value is the median of the videos of the token's source, to two decimals. For a yes-or-no token the value is the number of videos where it is true, out of `n`. The knob column names the file and the key a token informs; the identity only suggests, never sets it. "informative" means the director reads it and no knob exists.

| Key | Meaning | Unit | Method | Knob |
|-----|---------|------|--------|------|
| speech.wpm | How fast the person speaks: words of the subtitle track over the length of the speech. | words a minute | subtitles | `shared/references/video-presets.json` `script.speech_rate_words_per_second` (this value divided by 60) |
| speech.words_per_cue.p50 | The middle number of words in one subtitle cue (the platform's subtitle track, not the captions burned into the picture). | words | subtitles | `providers/renderer/renderer-presets.json` `caption.max_words` (a suggestion) |
| speech.cue_seconds.p50 | The middle length of one subtitle cue. | seconds | subtitles | informative |
| speech.first_word_s | When the first spoken word starts. | seconds | subtitles | informative |
| speech.words_first_3s | Words spoken in the first 3 seconds. | words | subtitles | informative |
| format.hook.end_s | When the first beat (the hook) ends. Noisy: the first beat is not always a hook. | seconds | subtitles | informative |
| format.hook.words | Words in the first beat. | words | subtitles | informative |
| format.hook.question | Whether the first beat is a question. | videos | subtitles | informative |
| format.hook.digit | Whether the first beat holds a digit. | videos | subtitles | informative |
| cuts.per_minute | How many cuts a minute the editor makes. | cuts a minute | ffmpeg:scdet | informative |
| cuts.shot_seconds.p50 | The middle length of a shot. | seconds | ffmpeg:scdet | informative |
| cuts.first_cut_s | When the first cut happens. | seconds | ffmpeg:scdet | informative |
| transitions.hard | The share of cuts that are hard cuts. | share of cuts | heuristic:scdet-profile | informative |
| transitions.soft | The share of cuts that are soft transitions. | share of cuts | heuristic:scdet-profile | informative |
| transitions.fade_black | The share of cuts that are fades to black. | share of cuts | heuristic:scdet-profile | informative |
| motion.energy_mean | How much the picture moves from frame to frame, on average. | energy | ffmpeg:tblend | informative |
| colour.luma_mean | Average brightness of the picture. | 0 to 255 | ffmpeg:signalstats | informative |
| colour.saturation_mean | Average colour saturation of the picture. | 0 to 255 | ffmpeg:signalstats | informative |
| zoom.events | How many zoom events were found; often unknown when the measuring image has no stabiliser filter. | events | ffmpeg:vidstabdetect | informative |
| captions_on_screen.likely_band | The band of the frame where burned-in captions most likely sit (a heuristic). | band 0 to 9 | heuristic:edge-band | `providers/renderer/renderer-presets.json` `caption.positions` (a suggestion) |
| source.duration_s | The length of the video. | seconds | metadata | `shared/references/video-presets.json` `script.limits.target_seconds` |

## Splits

When the videos of a token's source number at least 4, the aggregate looks for a split: sort the values; a cut between two neighbours is a split when each side keeps at least 2 videos, the lower side's largest value times 2 is at most the upper side's smallest, and the upper side's smallest is above the lower side's largest. Of several cuts the one with the largest ratio of the upper smallest to the lower largest wins. A split token is never given a value: the person is asked which group to follow.

## Own and reference

Own videos are the person's own published videos; references are videos the person approved. With at least 3 own videos carrying a token it is `own`; otherwise with at least 3 references it is `reference`; the figures of the other kind are printed beside it and never become it.
