# Feature specification: website

- Owner: product-feature-spec
- Language: en
- Status: approved
- Date: 2026-12-01
- Feature of: docs/product/prd.md, phase P-1

## Summary

The home and about pages of the bakery's static site.

## Goal and users

- Problem: neighbours do not know what is baked and when the shop is open. Source: prd.md
- Users: U-1, a neighbour. Source: prd.md
- Success: both pages load from site/ with no build step.

## Scope

- In: site/index.html, site/about.html, site/styles.css.
- Out: wholesale (phase P-2).

## Sources

- docs/product/prd.md

## Functional requirements

- REQ-1: Every page links styles.css. Source: prd.md, Constraints
- REQ-2: Every page carries the same <nav> with links to index.html and about.html. Source: Maren Holt, 2026-11-26
- REQ-3: The home page lists the loaves with their prices: sourdough 4.50, rye 4.00. Source: Maren Holt, 2026-11-26

## Non-functional requirements

- NFR-1: No page uses a colour value of its own; colours come from styles.css. Source: docs/design/design-system.md

## Constraints

- technical: plain HTML and CSS, no build step. Source: prd.md

## Edge cases

- EDGE-1: a page opened from the file system → the stylesheet still loads (relative links).
- Categories skipped: input, because there is no form.

## Acceptance criteria

- AC-1: Given any page in site/, when it is parsed, then it links styles.css and its <nav> links index.html and about.html. Checked by: `python3 -m unittest discover -s tests -t .`

## Assumptions

none

## Open questions

none

## Readiness

- Ready for architecture: yes
