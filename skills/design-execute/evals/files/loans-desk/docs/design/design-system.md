# Design system: Lendwell

- Owner: design-system
- Status: approved
- Date: 2027-03-04
- Flows: docs/design/flows.md
- Lint: ok (2027-03-04)

## Colour

| Token | Light | Dark | Use |
|-------|-------|------|-----|
| --lw-bg | #FAF7F2 | #16140F | page background |
| --lw-surface | #FFFFFF | #211E17 | bars, panels, list |
| --lw-ink | #1F1C16 | #F3EFE6 | text |
| --lw-muted | #5C564A | #B8B0A0 | secondary text |
| --lw-line | #D9D2C3 | #3B362A | borders and dividers |
| --lw-accent | #1F5F4A | #7FD1B2 | the primary button, the chosen filter, focus |
| --lw-on-accent | #FFFFFF | #10231C | text on the accent |
| --lw-alert | #9B2C1F | #FF9C8C | overdue and errors |
| --lw-selected | #E3EFE8 | #2A3A31 | the selected row |

## Type

- Source Sans for text; Source Serif for headings. Both fall back to the system's generic family.
- Scale: title 24 px / 32 px weight 600, section heading 18 px / 24 px weight 600, body 16 px / 24 px, caption 14 px / 20 px.

## Space and shape

- Spacing in multiples of 4 px. Radius 6 px on panels, inputs and buttons. Border 1 px. Controls 40 px high.

## Components

| Component | Screens | Notes |
|-----------|---------|-------|
| Top bar | SCREEN-1 | the wordmark and the primary button |
| Filter bar | SCREEN-1 | toggle buttons, one chosen |
| Loan row | SCREEN-1 | tool, borrower, due date |
| Side panel | SCREEN-1 | one form of panel for loan details and the new loan |
| Notice | SCREEN-1 | one line of status |

## Assumptions

- none
