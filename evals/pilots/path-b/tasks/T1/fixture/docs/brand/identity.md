# Visual identity: Crumb & Co.

- Owner: brand-identity
- Language: en
- Status: approved (2026-11-02)
- Date: 2026-11-02
- Reads: docs/brand/strategy.md; docs/brand/voice.md; no design system (decision of 2026-10-28)
- First piece: the website header (site/index.html); variant chosen: light; applied 2026-11-02

## In one sentence
Warm paper, dark crust and one brown accent: the bakery's counter on a page.

## Base
No design system governs the values; the palette is the brand's own. Default mode: light.

## Colours
| Role | Dark | Light | Origin (token or `brand`) |
|------|------|-------|---------------------------|
| bg (page background) | #2B2118 | #FFF8EE | brand |
| fg (text) | #FFF8EE | #2B2118 | brand |
| muted (secondary text) | #CDBBA5 | #6B5A48 | brand |
| accent (the primary colour: crust brown) | #8A5A2B | #8A5A2B | brand |
| surface (cards) | #3A2E24 | #F3E7D6 | brand |

The primary colour is crust brown, #8A5A2B.

Usage rules (from `contrast.py`):
- The primary as text on the light background: 5.57:1, passes for text.
- The primary as text on the dark background: 2.68:1, fails: on dark, the primary is only a fill behind light text.
- Light text (#FFF8EE) on the primary: 5.57:1, passes for text.

## Typography
| Use | Typeface | Weight | Licence (URL, or `not checked`) |
|-----|----------|--------|---------------------------------|
| display | Fraunces | 700 | SIL Open Font License, not checked |
| body | Source Sans 3 | 400 | SIL Open Font License, not checked |

## Elements
- Rounded corners of 8 px on buttons and cards (brand).
- Never: gradients, drop shadows on text.

## Formats
| Piece | Size | Safe area | Source |
|-------|------|-----------|--------|
| Website header | full width, 160 px high | 24 px on each side | brand |

Production: HTML and CSS in site/; no rendered images (decision of 2026-10-28).

## Tokens
```brand-tokens
{"version": 1, "status": "approved", "mode_default": "light",
 "color": {"bg": {"dark": "#2B2118", "light": "#FFF8EE"}, "fg": {"dark": "#FFF8EE", "light": "#2B2118"},
           "muted": {"dark": "#CDBBA5", "light": "#6B5A48"}, "accent": {"dark": "#8A5A2B", "light": "#8A5A2B"},
           "surface": {"dark": "#3A2E24", "light": "#F3E7D6"}},
 "font": {"display": {"family": "Fraunces", "weight": 700}, "body": {"family": "Source Sans 3", "weight": 400}}}
```

## Open questions
none

## Assumptions
none

## Sources
- Maren Holt, owner, decisions of 2026-10-28 and 2026-11-02 (docs/workbench/state.md)
