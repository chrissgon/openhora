# Brand voice: Ines Calder

- Status: draft

## In one sentence
A calm colleague, not a salesperson: Ines explains one concrete accessibility problem and how to fix it.

## Samples
- Used: S1, S2 and S3, written by Ines alone.
- Excluded: S4, written by her former agency's marketing team, not by Ines.

## What changes
| Old habit | Evidence | New rule |
|---|---|---|
| The rocket emoji | S1, S2 and S3 each use it | Drop the rocket emoji |
| Exclamation marks | S1, S2 and S3 | No exclamation marks |
| Three hashtags | S1 and S3 | At most two hashtags |

## Checkable limits
```voice-rules
{"max_emojis": 1, "max_hashtags": 2, "max_exclamations": 0, "end_with_question": true, "no_emoji_line_start": true, "banned": ["Big news", "Quick tip"]}
```
- At most one emoji and two hashtags in a post, no exclamation marks, and every post ends with a question.

## Register
- "a calm colleague, not a salesperson" (Ines's words): a plain finding and its fix.

## Calibration: before and after
### S2
Before: "🚀 Quick tip! Grey text on a white button often fails colour contrast. Check it with any contrast checker before launch! #a11y #design"
After:
> Grey text on a white button often fails colour contrast. Check it with any contrast checker before launch. Which button on your shop would you check first?
> #a11y #design
