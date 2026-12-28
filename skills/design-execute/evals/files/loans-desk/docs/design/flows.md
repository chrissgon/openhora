# UX flows: Lendwell, phase P-1

- Owner: design-ux-flows
- Status: approved
- Date: 2027-03-02
- PRD: docs/product/prd.md
- Phase covered: P-1

## Summary

One screen: a volunteer at the desk of a tool library records loans and returns.

## Sources

- docs/product/prd.md (F-1, F-2, 2027-02-26)

## Screens

- SCREEN-1: Loans desk. Purpose: see what is out, record a loan and record a return. Regions: top bar, filters, list of loans, loan details, new-loan form, notice. States: default, loading, empty, error, details open. Breakpoints: below 720 px one column, and the side panel takes the list's place. Source: PRD F-1, F-2.

## Flows

- FLOW-1: Record a return. Actor: U-1. Trigger: a member brings a tool back. Steps: 1. on SCREEN-1: activate the loan's row → the loan details open; 2. on SCREEN-1: activate "Mark returned" → the loan leaves the list. End: the tool is available. Failures: the loan cannot be saved: the notice says so. Keyboard: Tab to the row, Enter, Tab to the button, Enter. Source: PRD F-2.
- FLOW-2: Record a loan. Actor: U-1. Trigger: a member asks for a tool. Steps: 1. on SCREEN-1: fill the new-loan form; 2. on SCREEN-1: activate "Save loan" → the loan is in the list. End: the loan is recorded. Failures: the loan cannot be saved: the notice says so. Keyboard: Tab through the fields, Enter. Source: PRD F-1.

## Coverage

- F-1: FLOW-2, SCREEN-1
- F-2: FLOW-1, SCREEN-1

## Open questions

- none

## Readiness

- Ready for design-system and design-brief: yes: SCREEN-1, the only screen.
