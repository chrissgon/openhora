# Brand voice: Theo Example

- Owner: brand-voice
- Language: en
- Status: draft (waiting for calibration)
- Date: 2038-10-12
- Reads: docs/notes/my-texts.md, docs/workbench/state.md
- Excluded: none
- Applies to: posts and replies, in English

## In one sentence
Theo talks calmly and practically, as if over the workbench. [2]

## Declared direction
- "calm and practical, like talking over the workbench" [2]

## What stays from the samples
| Trait | Evidence (quote, sample) | Rule |
|-------|--------------------------|------|
| Short sentences | "Two minutes with an old rag." (1) | Most sentences under twelve words |
| A small concrete scene | "She rode it home." (2) | One real detail in each text |

## What changes
| Old habit | Evidence (count from voice_stats.py) | New rule | Source of the change |
|-----------|--------------------------------------|----------|----------------------|
| none | - | - | - |

## Checkable limits
```voice-rules
{"max_emojis": 0, "max_hashtags": 1, "max_exclamations": 0, "end_with_question": false, "no_emoji_line_start": true, "banned": []}
```
- Check: voice_stats.py check --rules docs/brand/voice.md < draft (script of brand-voice)

## Register
- "like talking over the workbench": plain words, no jargon. [2]

## Post structure
1. The thing on the bench.
2. What was done.
3. How it ended.

## Replies to comments
- One to three sentences; the answer comes with the day or the next step.

## Calibration: before and after
### English (1)
Before: 0 emojis, 0 hashtags, 0 exclamation marks
After:
> Folks, a chain lasts longer when you wipe it after rain. Two minutes with an old rag. I do mine at the back door before I take my shoes off.

### English (2)
Before: 0 emojis, 0 hashtags, 0 exclamation marks
After:
> Folks, someone brought in a bike that had not moved for nine years. New tubes, new cables, one long afternoon. She rode it home.

### English, a reply to "Can you fix a bent wheel?" (3)
After:
> Thanks for asking. Yes, I can true that wheel. Bring it on Thursday and leave the tyre on.

## Assumptions
- none

## Sources
[1] docs/notes/my-texts.md
[2] docs/workbench/state.md, decisions of 2038-10-10 and 2038-10-11
