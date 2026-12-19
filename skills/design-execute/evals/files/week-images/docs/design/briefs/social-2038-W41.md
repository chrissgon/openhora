# Design brief: social-2038-W41

- Owner: design-brief
- Status: approved
- Date: 2038-10-10
- Type: image
- For: the images of the week's two posts, docs/marketing/content/2038-10-13-tire-pressure.md and docs/marketing/content/2038-10-15-chain-wax.md, one frame each
- Values: inline
- Direction: chosen: Ledger, round 2
- Lint: ok (2038-10-10)

## Summary

Two images for two social posts of the plinthui week, at 1080 × 1350 px, light mode. The text, the colours and the typefaces are fixed; the direction is chosen, so this is the chosen direction complete: one image per post.

## Sources

- docs/marketing/content/2038-10-13-tire-pressure.md and docs/marketing/content/2038-10-15-chain-wax.md (the posts' text, their Network line)
- shared/references/platforms/linkedin.json, the data file of the posts' network (media.post_image: 1080 × 1350; media.types: the first image type is png; media.max_bytes 8388608)
- docs/design/design-system.md (the colours and the typefaces)
- User answer, 2038-10-10: direction "Ledger" chosen

## Subject

plinthui is a small interface library; its weekly posts give one short habit for the people who build with it and ride to work. Each image carries its post's text so that it reads in a feed without the caption.

## Audience and voice

- Engineers who ride to work and scroll past in a second; they want one habit, not a lesson.
- Voice: plain, short sentences, no exclamation marks.
- Words to avoid: ultimate, hack, game-changer.

## Creative direction

Round 1 gave three directions; the person chose one.

- Direction A, "Ledger": the two lines sit on ruled ledger lines, one rule under each line in the border colour, the first line the largest, a thin accent rule in the theme colour above the wordmark at the foot.

Allowed: flat shapes, thin rules, the theme colour as the only accent. Not allowed: gradients, shadows, photographs, emoji, any text not listed under Content.

## Visual language

Colours, light mode only:

| Role | Value |
| --- | --- |
| Background | #FFFFFF |
| Muted background | #F3F4F6 |
| Text | #000000 |
| Muted text | #6B7280 |
| Border | #D1D5DB |
| Theme (the only accent) | #0092CD |
| Theme ink (wordmark) | #00628B |

Type: Inter for text (system sans-serif fallback) and Fira Code for code (unused on these images). No font file is downloaded.

Sizes: first line 88 px weight 700; second line 56 px weight 400; wordmark 40 px weight 700. No text below 40 px.

Space: multiples of 8 px; the safe area is inset 96 px from every edge. Rule stroke 4 px. Corner radius 0 px.

## Content

- **Size:** 1080 × 1350 px, one frame for each post. Safe area: 96 px inset from every edge; every text stays inside it.
- **Format:** PNG, under 8388608 bytes (the first image type of the data file's media.types, and the data file's media.max_bytes).
- **Frames:** one for each post; each frame is named after its post's file name without .md: 2038-10-13-tire-pressure and 2038-10-15-chain-wax.
- **Text of frame 2038-10-13-tire-pressure:** verbatim from the post's text (Sources), in order of hierarchy: 1. "Check your tire pressure every Monday." (88 px, 700); 2. "Ten seconds saves a flat." (56 px, 400); 3. the wordmark "plinthui" (40 px, 700, theme ink).
- **Text of frame 2038-10-15-chain-wax:** verbatim from the post's text (Sources), in order of hierarchy: 1. "Wax your chain every 300 km." (88 px, 700); 2. "It runs quieter and stays clean." (56 px, 400); 3. the wordmark "plinthui" (40 px, 700, theme ink).

## Constraints

- Colours, typefaces and sizes only from Visual language.
- Texts verbatim from Content; no other text on the images.
- Text on its background passes WCAG AA: #000000 on #FFFFFF is 21:1; the theme ink #00628B on #FFFFFF is 6.73:1.
- No network request when an image is rendered: system typefaces, every shape inline.

## Deliverables

- Round 2: two images, direction Ledger, 1080 × 1350 px, PNG, one for each post.

## Evaluation criteria

- CRIT-1: Each image is exactly 1080 × 1350 px, a PNG file (.png), under 8388608 bytes.
- CRIT-2: The first line of each image reads at 25% of the size (270 × 338 px).
- CRIT-3: The two lines of each post and the wordmark are present verbatim, and no other text appears.
- CRIT-4: The theme colour #0092CD is the only accent colour.
- CRIT-5: Every text stays inside the 96 px safe area.
- CRIT-6: Every text has a contrast of at least 4.5:1 with its background, or is 40 px bold or larger with at least 3:1.

## Attachments

- Send: this brief
- Do not send: any earlier image of the week's posts

## Prompt

```text
Design two images for two social posts of plinthui, a small interface library.

Size: exactly 1080 x 1350 px each, light mode, exported as PNG under 8388608 bytes. Keep every
text inside a safe area inset 96 px from every edge.

Image 1, texts verbatim, in order of importance:
1. "Check your tire pressure every Monday." (88 px, weight 700)
2. "Ten seconds saves a flat." (56 px, weight 400)
3. Wordmark: "plinthui" (40 px, weight 700, theme ink)

Image 2, texts verbatim, in order of importance:
1. "Wax your chain every 300 km." (88 px, weight 700)
2. "It runs quieter and stays clean." (56 px, weight 400)
3. Wordmark: "plinthui" (40 px, weight 700, theme ink)
No other text.

Colours: background #FFFFFF, muted background #F3F4F6, text #000000, muted text #6B7280, border
#D1D5DB, theme #0092CD as the only accent, theme ink #00628B for the wordmark.

Type: Inter for text, falling back to the generic sans-serif family. No font download.

Direction: Ledger: the two lines sit on ruled ledger lines, one rule under each line in the border
colour; a thin accent rule in the theme colour above the wordmark at the foot.

Not allowed: gradients, shadows, photographs, emoji, a second accent colour.
```

## Open questions

- none

## Readiness

- Ready for design-execute: yes
