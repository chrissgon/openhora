# The tokens of the video identity

The closed list is `tokens.json` in this folder; both scripts read it, and a test keeps this table equal to it. A token is `measured` when at least 3 videos of its source carry it, otherwise `unknown`. A video that lacks a fact (its block's method is `not_fetched` or `unknown`, or the value is null) does not carry it; a missing fact is never 0. A value is the median of the videos of the token's source, to two decimals. For a yes-or-no token the value is the number of videos where it is true, out of `n`. The knob column names the file and the key a token informs; the identity only suggests, never sets it. "informative" means the director reads it and no knob exists. The audio tokens come from the background left after a model removes the voice; they are signed where a level or a ducking can be negative (`signed` in `tokens.json`), and a heavy mix limits them: see the limits line of the Sound section.

| Key | Meaning | Unit | Method | Knob | Split min |
|-----|---------|------|--------|------|-----------|
| speech.wpm | How fast the person speaks: words of the subtitle track over the length of the speech. | words a minute | subtitles | `shared/references/video-presets.json` `script.speech_rate_words_per_second` (this value divided by 60) | 30 |
| speech.words_per_cue.p50 | The middle number of words in one subtitle cue (the platform's subtitle track, not the captions burned into the picture). | words | subtitles | `providers/renderer/renderer-presets.json` `caption.max_words` (a suggestion) | 2 |
| speech.cue_seconds.p50 | The middle length of one subtitle cue. | seconds | subtitles | informative | 0.5 |
| speech.first_word_s | When the first spoken word starts. | seconds | subtitles | informative | 1 |
| speech.words_first_3s | Words spoken in the first 3 seconds. | words | subtitles | informative | 4 |
| format.hook.end_s | When the first beat (the hook) ends. Noisy: the first beat is not always a hook. | seconds | subtitles | informative | never |
| format.hook.words | Words in the first beat. | words | subtitles | informative | never |
| format.hook.question | Whether the first beat is a question. | videos | subtitles | informative | never |
| format.hook.digit | Whether the first beat holds a digit. | videos | subtitles | informative | never |
| cuts.per_minute | How many cuts a minute the editor makes. | cuts a minute | ffmpeg:scdet | informative | 3 |
| cuts.shot_seconds.p50 | The middle length of a shot. | seconds | ffmpeg:scdet | informative | 3 |
| cuts.first_cut_s | When the first cut happens. | seconds | ffmpeg:scdet | informative | 2 |
| transitions.hard | The share of cuts that are hard cuts. | share of cuts | heuristic:scdet-profile | informative | 0.2 |
| transitions.soft | The share of cuts that are soft transitions. | share of cuts | heuristic:scdet-profile | informative | 0.2 |
| transitions.fade_black | The share of cuts that are fades to black. | share of cuts | heuristic:scdet-profile | informative | 0.2 |
| motion.energy_mean | How much the picture moves from frame to frame, on average. | energy | ffmpeg:tblend | informative | 1.0 |
| colour.luma_mean | Average brightness of the picture. | 0 to 255 | ffmpeg:signalstats | informative | 30 |
| colour.saturation_mean | Average colour saturation of the picture. | 0 to 255 | ffmpeg:signalstats | informative | 10 |
| zoom.events | How many zoom events were found; often unknown when the measuring image has no stabiliser filter. | events | ffmpeg:vidstabdetect | informative | 2 |
| captions_on_screen.likely_band | The band of the frame where burned-in captions most likely sit (a heuristic). | band 0 to 9 | heuristic:edge-band | `providers/renderer/renderer-presets.json` `caption.positions` (a suggestion) | never |
| audio.music_share | The share of the video where a background (music or ambience, the voice taken out) is heard above the bed gate of -45 LUFS. | share of the video | deep-filter:residual+ebur128 | whether a bed is proposed: `shared/references/video-sound.json` `defaults.bed` (a suggestion) | 0.3 |
| audio.bed_db_under_voice | How loud the background is while the voice speaks (median of its momentary loudness). | LUFS | deep-filter:residual+ebur128 | informative | never |
| audio.bed_db_in_pauses | How loud the background is in the pauses of the voice (median of its momentary loudness). | LUFS | deep-filter:residual+ebur128 | informative | never |
| audio.ducking_db | How much quieter the background is under the voice than in its pauses; under-reports a duck deeper than about 8 dB. | dB | deep-filter:residual+ebur128 | `providers/renderer/renderer-presets.json` `audio.duck.depth_db` (a suggestion) | never |
| audio.sfx_per_minute | How many short loud background events a minute (a hit or a whoosh; a strong musical beat can count as one). | events a minute | deep-filter:residual+ebur128 | how many sound events get an effect: `shared/references/video-sound.json` `defaults.events` (a suggestion) | 3 |
| source.duration_s | The length of the video. | seconds | metadata | `shared/references/video-presets.json` `script.limits.target_seconds` | 30 |

## Splits

When the videos of a token's source number at least 4, the aggregate looks for a split: sort the values; a cut between two neighbours is a split when each side keeps at least 2 videos, the lower side's largest value times 2 is at most the upper side's smallest, and the upper side's smallest is above the lower side's largest. Of several cuts the one with the largest ratio of the upper smallest to the lower largest wins. The cut must also leave a gap: the upper side's smallest value minus the lower side's largest is at least the token's `split_min` (the last column, in the token's unit); `never` (null) means the token never splits (the noisy, heuristic and yes-or-no tokens). The `split_min` values are the supervisor's thresholds of "a different style, not noise", to be refined by later real runs; they are not measurements. A split token is never given a value: the person is asked which group to follow.

## Own and reference

Own videos are the person's own published videos; references are videos the person approved. With at least 3 own videos carrying a token it is `own`; otherwise with at least 3 references it is `reference`; the figures of the other kind are printed beside it and never become it.
