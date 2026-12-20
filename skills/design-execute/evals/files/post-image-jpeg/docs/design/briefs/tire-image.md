# Design brief: tire-image

- Owner: design-brief
- Status: approved
- Date: 2038-10-10
- Type: image
- For: the image of the post docs/marketing/content/2038-10-13-tire-pressure.md, one frame
- Values: inline
- Direction: chosen: A "Gauge" (user, 2038-10-10)
- Lint: ok (2038-10-10)

## Summary

One image for one social post of Gearloft Cycles, at 1080 × 1350 px, light mode. The text, the colours and the typefaces are fixed; the direction is chosen, so round 1 is one image.

## Sources

- docs/marketing/content/2038-10-13-tire-pressure.md (the post's text, its Network line)
- shared/references/platforms/instagram.json, the data file of the post's network (media.post_image: 1080 × 1350; media.types: the first image type is jpg, its max_bytes 8000000)
- User answer, 2038-10-10: direction A "Gauge" chosen

## Subject

Gearloft Cycles is a bicycle repair shop. Its weekly posts give one short maintenance habit. This image carries the post's text so that it reads in a feed without the caption.

## Audience and voice

- Commuter cyclists who scroll past in a second; they want one habit, not a lesson.
- Voice: plain, short sentences, no exclamation marks.
- Words to avoid: ultimate, hack, game-changer.

## Creative direction

No previous version.

- Direction A, "Gauge": a large flat drawing of a pressure gauge dial in the brand colour fills the lower half; the post's two lines sit above it, the first line the largest.

Allowed: flat shapes, the brand colour as the only accent. Not allowed: gradients, shadows, photographs, emoji, any text not listed under Content.

## Visual language

Colours, light mode only:

| Role | Value |
| --- | --- |
| Background | #FFFDF7 |
| Muted background | #F1EEE6 |
| Text | #1B1B1B |
| Muted text | #5C5C5C |
| Border | #D6D2C8 |
| Brand (the only accent) | #0B6E4F |

Type: Sans Serif for text (the generic `sans-serif` family of the system) and Monospace for code (the generic `monospace` family, unused on this image). Both are system typefaces: no font file is downloaded.

Sizes: first line 88 px weight 700; second line 56 px weight 400; wordmark 40 px weight 700. No text below 40 px.

Space: multiples of 8 px; the safe area is inset 96 px from every edge. Dial stroke 16 px. Corner radius 24 px.

## Content

- **Size:** 1080 × 1350 px, one frame. Safe area: 96 px inset from every edge; every text stays inside it.
- **Format:** JPEG, under 8000000 bytes (the first image type of the data file's media.types, and that type's own max_bytes).
- **Text:** verbatim from the post's text (Sources), in order of hierarchy: 1. "Check your tire pressure every Monday." (88 px, 700); 2. "Ten seconds saves a flat." (56 px, 400); 3. the wordmark "Gearloft Cycles" (40 px, 700, brand colour).

## Constraints

- Colours, typefaces and sizes only from Visual language.
- Texts verbatim from Content; no other text on the image.
- Text on its background passes WCAG AA: #1B1B1B on #FFFDF7 is above 4.5:1; the brand colour #0B6E4F on #FFFDF7 is used for the 40 px bold wordmark only.
- No network request when the image is rendered: system typefaces, every shape inline.

## Deliverables

- Round 1: one image, direction A "Gauge", 1080 × 1350 px, JPEG.
- Round 2: none; the post has one frame.

## Evaluation criteria

- CRIT-1: The image is exactly 1080 × 1350 px, a JPEG file (.jpg), under 8000000 bytes.
- CRIT-2: The first line reads at 25% of the size (270 × 338 px).
- CRIT-3: The two lines of the post and the wordmark are present verbatim, and no other text appears.
- CRIT-4: The brand colour #0B6E4F is the only accent colour.
- CRIT-5: Every text stays inside the 96 px safe area.
- CRIT-6: Every text has a contrast of at least 4.5:1 with its background, or is 40 px bold or larger with at least 3:1.

## Attachments

- Send: this brief
- Do not send: any earlier image of the shop's posts

## Prompt

```text
Design one image for a social post of Gearloft Cycles, a bicycle repair shop.

Size: exactly 1080 x 1350 px, light mode, exported as JPEG under 8000000 bytes. Keep every text
inside a safe area inset 96 px from every edge.

Texts, verbatim, in order of importance:
1. "Check your tire pressure every Monday." (88 px, weight 700)
2. "Ten seconds saves a flat." (56 px, weight 400)
3. Wordmark: "Gearloft Cycles" (40 px, weight 700, brand colour)
No other text.

Colours: background #FFFDF7, muted background #F1EEE6, text #1B1B1B, muted text #5C5C5C,
border #D6D2C8, brand #0B6E4F as the only accent.

Type: the generic sans-serif family. System typefaces only, no font download.

Direction: A "Gauge": a large flat drawing of a pressure gauge dial in the brand colour fills the
lower half; the two lines sit above it.

Not allowed: gradients, shadows, photographs, emoji, a second accent colour.
```

## Open questions

- none

## Readiness

- Ready for design-execute: yes
