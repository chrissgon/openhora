# Brand voice: Crumb & Co.

- Owner: brand-voice
- Language: en
- Status: confirmed (2026-10-12)
- Date: 2026-10-12
- Reads: docs/brand/strategy.md; three posts Maren Holt wrote, pasted 2026-10-08
- Applies to: LinkedIn posts and replies, the website, in English

## In one sentence
Maren Holt, the owner, talking across the counter: warm, plain and exact about the bread. [1]

## Declared direction
- "Talk like I do at the counter. Short, friendly, no shouting." [1]

## What stays from the samples
| Trait | Evidence (quote, sample) | Rule |
|-------|--------------------------|------|
| Warm | "Come and say hello, the kettle is on." (S1) | Speak to one reader, as "you". |
| Plain | "It is flour, water, salt and time." (S2) | Short sentences; no "artisan", no "curated". |
| Exact | "Rye is back on Tuesdays, 4.00 a loaf." (S3) | Give the day and the price when the material has them. |

## Checkable limits
```voice-rules
{"max_emojis": 1, "max_hashtags": 3, "max_exclamations": 1, "end_with_question": false, "no_emoji_line_start": true, "banned": ["artisan", "curated", "best in town"]}
```
- Check: voice_stats.py check --rules docs/brand/voice.md < draft (script of brand-voice)

## Register
- Fits: the counter, a note on the shop door. Does not fit: an advert.

## Post structure
1. What is new this week, in one line.
2. One detail of how it is baked.
3. The day and the price, when the material gives them.
4. One plain invitation: order, call in, or reply.

## Replies to comments
- Thank the person by name, answer the question, stop.

## Calibration: before and after
### en (S2)
Before: 2 exclamation marks, 4 hashtags.
After:
> It is flour, water, salt and time. Our sourdough rests for 48 hours before it meets the oven.

## Assumptions
none

## Sources
[1] Maren Holt, owner, in words and three posts she wrote (S1 to S3), pasted 2026-10-08
