# Design brief: loans-desk

- Owner: design-brief
- Status: approved
- Date: 2027-03-08
- Type: screen
- For: SCREEN-1 (Loans desk) of the Lendwell tool library
- Values: inline
- Direction: chosen: Ledger, round 2
- Lint: ok (2027-03-08)

## Summary

Build the chosen direction of the loans desk complete, at 1280 px and 390 px wide, in light and dark. The texts, the colours, the typefaces and the regions are fixed.

## Sources

- docs/design/design-system.md (colours, type, spacing, components, 2027-03-04)
- docs/design/flows.md (SCREEN-1: regions, states, breakpoints, 2027-03-02)
- User answer, 2027-03-07: direction Ledger, and every text of the screen

## Subject

Lendwell is a neighbourhood tool library. Members borrow drills, ladders and sanders for a week. A volunteer at a desk records each loan and each return on one screen, on the desk's computer or on a phone.

A typical minute: a member brings back a drill, the volunteer opens that loan and marks it returned.

## Audience and voice

- Volunteers who help one evening a month and have never been trained; they fear recording the wrong loan.
- Voice: plain, short, no exclamation marks.
- Words to use: loan, return, tool, member, due.
- Words to avoid: transaction, asset, user.

## Creative direction

No previous version.

- Direction A, "Ledger": the desk reads like a well kept lending book. Rows are divided by single rules, dates line up in their own column, headings are in the serif, and the only filled colour is the primary button and the chosen filter.

## Visual language

Colours:

| Role | Light | Dark |
| --- | --- | --- |
| Page background | #FAF7F2 | #16140F |
| Surface (bars, panels, list) | #FFFFFF | #211E17 |
| Text | #1F1C16 | #F3EFE6 |
| Muted text | #5C564A | #B8B0A0 |
| Border and divider | #D9D2C3 | #3B362A |
| Accent (primary button, chosen filter, focus) | #1F5F4A | #7FD1B2 |
| Text on the accent | #FFFFFF | #10231C |
| Alert (overdue and errors) | #9B2C1F | #FF9C8C |
| Selected row | #E3EFE8 | #2A3A31 |

Type: Source Sans for text and Source Serif for headings, each falling back to the system's generic family. Title 24 px / 32 px weight 600, section heading 18 px / 24 px weight 600, body 16 px / 24 px, caption 14 px / 20 px.

Space: multiples of 4 px; the usual steps are 8 px, 16 px and 24 px. Radius 6 px on panels, inputs and buttons. Border 1 px. Controls 40 px high. The side panel is 360 px wide at 1280 px. Focus: a 2 px outline in the accent. No shadows, no gradients, no images.

## Content

**Regions**, in order, with every text verbatim:

1. Top bar: the wordmark "Lendwell", the title "Loans desk" and the primary button "New loan".
2. Filters: the buttons "All", "Due today" and "Overdue" ("All" is chosen), and a search field whose placeholder is "Search tools or members".
3. List of loans: the heading "Out now" with the count "4", the column labels "Tool", "Member" and "Due", and four rows:
   - "Cordless drill", "Priya Nandakumar", "Today"
   - "Extension ladder, 4 metres, with stabiliser bar", "Tomas Okonjo-Lindqvist", "Overdue by 3 days" (in the alert colour)
   - "Orbital sander", "Mei Castellanos", "14 March"
   - "Hedge trimmer", "Jonah Weiss", "16 March"
4. Loan details: the heading "Loan details", then "Tool: Cordless drill", "Member: Priya Nandakumar", "Lent: 1 March", "Due: Today", "Note: Two batteries and the charger", the primary button "Mark returned" and the button "Close".
5. New-loan form: the heading "New loan", the labelled fields "Tool", "Member" and "Due date", all empty, the primary button "Save loan" and the button "Cancel".
6. Notice: one line under the filters. Its texts are "Loading loans", "Nothing is out right now. Record the first loan." and "Loans could not be loaded. Check the connection and try again." with the button "Try again".

**States**: each is one page.

- default: the top bar, the filters, the list with its four rows, and the new-loan form closed. No row is selected, and there is no notice.
- loading: the top bar, the filters, the heading "Out now" with no count, and the notice "Loading loans". No rows.
- empty: the top bar, the filters, the heading "Out now" with the count "0", and the notice "Nothing is out right now. Record the first loan." No rows.
- error: the top bar, the filters, the heading "Out now" with no count, and the notice "Loans could not be loaded. Check the connection and try again." in the alert colour, with "Try again". No rows.
- details open: the default page with the row "Cordless drill" selected and the loan details open.

The new-loan form takes the place of the loan details when "New loan" is activated. It is closed in all five states, so none of its texts shows on the five pages.

**Breakpoints**: 1280 px: the list takes the width left, and the side panel (loan details or new-loan form) is beside it on the right. Below 720 px and at 390 px: one column; the filters wrap under each other; each row shows the tool on one line and the member and the due date under it; the column labels are hidden; the open panel takes the list's place; the page never scrolls sideways.

**Motion**: none.

## Constraints

- Colours, typefaces, sizes, radii and spacing only from Visual language, each with its light and its dark value.
- Texts verbatim from Content; no other text on the screen, no invented loans, members or navigation.
- Text on its background passes WCAG AA (at least 4.5:1).
- Every control is reachable with the keyboard and has a visible focus state.
- HTML and CSS only; no script, no image, no icon font.

## Deliverables

- Round 1: done; Ledger is chosen.
- Round 2: the chosen direction complete: the pages default, loading, empty, error and details open, at 1280 px and 390 px wide, in light and dark.

## Evaluation criteria

- CRIT-1: Each page shows the state of its name as Content describes it.
- CRIT-2: Every text is verbatim from the brief and no other text appears.
- CRIT-3: Only the colours of Visual language are used, with the dark values in dark.
- CRIT-4: The six regions look the same on every page they appear on.
- CRIT-5: At 390 px the page is one column and never scrolls sideways.
- CRIT-6: The overdue loan can be told from the others without relying on colour alone.

## Attachments

- Send: this brief
- Do not send: nothing else exists

## Prompt

```text
Build the loans desk of Lendwell, a neighbourhood tool library, in the direction Ledger: a well
kept lending book, with single rules between rows, dates in their own column, serif headings, and
filled colour only on the primary button and the chosen filter. One screen with the regions top
bar, filters, list of loans, loan details, new-loan form and notice, in the states default,
loading, empty, error and details open, at 1280 px and 390 px wide, light and dark. Use the
colours, typefaces, sizes and texts of the brief exactly. No other text, no script, no image.
```

## Assumptions

- none

## Open questions

- none

## Readiness

- Ready for design-execute: yes
