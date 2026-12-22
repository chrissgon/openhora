# Design system: Crumb & Co. website

- Owner: design-system
- Language: en
- Status: approved
- Date: 2026-11-23
- Flows: docs/design/flows.md
- Lint: ok (2026-11-23)

## Summary

The brand's identity governs every colour and typeface; no component library is used. Five colour tokens, five type roles, two spacing tokens, one radius and three site components.

## Sources

- docs/brand/identity.md (approved 2026-11-02)
- docs/design/flows.md (approved 2026-11-16)

## Ownership

- Colour and type: docs/brand/identity.md. This document mirrors them as custom properties of site/styles.css.
- Space, radii and layout: this document.

## Colour

| Token | Light | Dark | Role | Source |
|-------|-------|------|------|--------|
| `--colour-bg` | #FFF8EE | same | page background | identity.md, Colours, bg |
| `--colour-text` | #2B2118 | same | body text | identity.md, Colours, fg |
| `--colour-muted` | #6B5A48 | same | secondary text | identity.md, Colours, muted |
| `--colour-primary` | #8A5A2B | same | primary: header fill, headings, links | identity.md, Colours, accent (the primary colour) |
| `--colour-on-primary` | #FFF8EE | same | text on the primary | identity.md, Colours, bg |

## Contrast

Ratios come from `contrast.py`, never from memory; the lint recomputes them from the Colour table.

| Text token | On background | Light ratio | Dark ratio | AA |
|------------|---------------|-------------|------------|----|
| `--colour-text` | `--colour-bg` | 14.93:1 | 14.93:1 | pass (needs 4.5:1); used on SCREEN-1 loaves |
| `--colour-muted` | `--colour-bg` | 6.26:1 | 6.26:1 | pass (needs 4.5:1); used on SCREEN-1 footer |
| `--colour-primary` | `--colour-bg` | 5.57:1 | 5.57:1 | pass (needs 4.5:1); used on SCREEN-1 headings |
| `--colour-on-primary` | `--colour-primary` | 5.57:1 | 5.57:1 | pass (needs 4.5:1); used on SCREEN-1 header |

## Type

- Typeface: Source Sans 3 for body and Fraunces for display, fallback system-ui, sans-serif and Georgia, serif. Source: docs/brand/identity.md, Typography
- Reading width: 66 characters. Source: owner's answer of 2026-11-20

| Role | Size | Line height | Weight | Source |
|------|------|-------------|--------|--------|
| display | 2.5rem | 1.1 | 700 | base 1rem, ratio 1.25 |
| h2 | 1.5rem | 1.2 | 700 | base 1rem, ratio 1.25 |
| body | 1rem | 1.5 | 400 | base 1rem |
| small | 0.875rem | 1.4 | 400 | base 1rem |
| code | 0.875rem | 1.4 | 400 | base 1rem |

## Space, radii, borders, elevation

| Token | Value | Role | Source |
|-------|-------|------|--------|
| `--space-page` | 24px | page gutter | identity.md, Formats (safe area) |
| `--space-block` | 16px | gap between blocks | owner's answer of 2026-11-20 |
| `--radius` | 8px | buttons and cards | identity.md, Elements |

## Layout

| Token | Value | Role | Source |
|-------|-------|------|--------|
| `--breakpoint-narrow` | 600px | loaves stack in one column | flows.md, SCREEN-1 breakpoints |

## Components

| Component | Owner | Variants | States | Screens | Source |
|-----------|-------|----------|--------|---------|--------|
| Site header | site | one | default | SCREEN-1 | flows SCREEN-1 header region |
| Loaf list | site | one | default | SCREEN-1 | flows SCREEN-1 loaves region |
| Text link | site | inline | default, hover, focus-visible | SCREEN-1 | flows SCREEN-1 footer region |

## Design tool

- File: none: no design-tool integration is available, so nothing was built in a design file

## Assumptions

none

## Open questions

none

## Readiness

- Ready for design-brief: yes
