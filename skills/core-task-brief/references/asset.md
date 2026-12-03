# A brief for an `asset` task

Read this at the step that writes the brief when `Kind` is `asset`.

What is specific to an asset (an image, a brand piece, a layout, a short video): the anchors are the approved style sources (a brand guideline, an approved piece), `Change` gives the dimensions, the format and the path of every file, and `Acceptance` is observable on the file itself (it exists, its size, its text is the text given). The executor creates the file and nothing outside it.

- Every text that appears in the asset is written in `Change`, character for character; the executor does not write copy.
- Colours, fonts and sizes come from an anchor, by value.
- A skill that declares a side effect (one that creates something in an outside tool) cannot be named in `Skill`: the task is not delegated.

## Worked example

Fictional brand `Lumen Bakery`; the skill is `brand-identity`.

```markdown
# Brief: card for the rye loaf

- Owner: core-task-brief
- Language: en
- Status: draft
- Date: 2031-03-04

## Task
Make the 1080 by 1080 card that announces the rye loaf.

## Kind
asset

## Skill
brand-identity

## Anchors
- `docs/brand/guidelines.md` — the palette, the fonts and the margins of a card
- `docs/brand/pieces/sourdough-card.html` — the approved card to copy the layout from

## Change
Create `docs/brand/pieces/rye-card.html`, a card of 1080 by 1080 pixels in the layout of the approved card. The only text is `Rye loaf` as the title and `From 10 March` as the line below it. Colours and fonts are the values of the guidelines.

## Invariants
1. The card uses no colour and no font outside the guidelines.
2. The only text on the card is the two lines of `Change`.

## Acceptance
- The file exists at the path of `Change`.
- Its title text is `Rye loaf` and its second line is `From 10 March`.
- Its width and height are 1080 pixels.

## Out of scope
- `docs/workbench/state.md`
- the guidelines and the approved card

## Stop if
- an anchor does not match the code
- the guidelines give no value for a colour or a font the card needs

## Review
standard: no entry of the hard-limit list applies; it is one local file that nobody has published.

## Assumptions
none
```
