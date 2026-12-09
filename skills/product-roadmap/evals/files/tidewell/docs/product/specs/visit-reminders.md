# Feature specification: visit-reminders

- Owner: product-feature-spec
- Status: approved
- Date: 2038-02-13
- Feature of: docs/product/prd.md, F-4, phase P-1

## Summary

An owner gets a reminder 2 days before the visit.

## Goal and users

- Problem: owners forget their visit. Source: docs/product/prd.md, Problem and goal
- Users: pet owners (U-1). Source: docs/product/prd.md, U-1
- Success: every booked visit sends one reminder 2 days before.

## Scope

- In: the reminder by text message and by e-mail.
- Out: messages other than the reminder.

## Sources

- docs/product/prd.md (F-4, R-1, F-7)

## Functional requirements

- REQ-1: A reminder is sent 2 days before each booked visit, by text message and by e-mail. Source: docs/product/prd.md F-4, R-1
- REQ-2: The text of every reminder is rendered from a message template of F-7; without a template there is nothing to send, so the template of the reminder must exist before reminders run. Source: docs/product/prd.md F-4, F-7

## Non-functional requirements

- NFR-1: A reminder leaves within 10 minutes of its due time. Source: user answer 2038-02-10

## Constraints

- technical: web only. Source: docs/product/prd.md, Constraints

## Edge cases

- EDGE-1: A visit booked less than 2 days ahead → the reminder is sent at once.

## Acceptance criteria

- AC-1:
  Given a visit in 3 days
  When one day passes
  Then the owner receives the reminder by text message and e-mail
  Covers: REQ-1, REQ-2

## Assumptions

- none

## Open questions

- none

## Readiness

- Ready for architecture: yes
