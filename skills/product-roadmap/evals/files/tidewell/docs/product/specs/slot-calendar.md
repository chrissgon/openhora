# Feature specification: slot-calendar

- Owner: product-feature-spec
- Status: approved
- Date: 2038-02-12
- Feature of: docs/product/prd.md, F-2, phase P-1

## Summary

The clinic sees the open and the taken slots of each vet.

## Goal and users

- Problem: clinics lose visits to phone tag. Source: docs/product/prd.md, Problem and goal
- Users: front-desk staff (U-2). Source: docs/product/prd.md, U-2
- Success: the calendar shows a slot only when its vet works then.

## Scope

- In: the slot grid per vet and day, open and taken states.
- Out: booking by owners (F-1), the printed list (F-5).

## Sources

- docs/product/prd.md (F-1, F-2, F-3)

## Functional requirements

- REQ-1: Slots are generated from the opening hours and the vet rota of F-3; a vet who does not work on a day has no slots that day. Source: docs/product/prd.md F-2
- REQ-2: A slot is open or taken, and a taken slot shows the owner and the pet. Source: docs/product/prd.md F-2

## Non-functional requirements

- NFR-1: The calendar of a week for 4 vets renders in under 2 seconds. Source: user answer 2038-02-10

## Constraints

- technical: web only. Source: docs/product/prd.md, Constraints

## Edge cases

- EDGE-1: A vet's rota changes while visits exist on a removed day → the visits stay and are flagged for the front desk.

## Acceptance criteria

- AC-1:
  Given a vet who works only on Monday
  When the front desk opens the calendar for a week
  Then slots exist on Monday only
  Covers: REQ-1

## Assumptions

- none

## Open questions

- none

## Readiness

- Ready for architecture: yes
