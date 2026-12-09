# Feature specification: waitlist

- Owner: product-feature-spec
- Status: approved
- Date: 2038-02-14
- Feature of: docs/product/prd.md, F-8, phase P-2

## Summary

An owner joins a waitlist and is offered a slot that opens.

## Goal and users

- Problem: cancelled slots stay empty. Source: docs/product/prd.md, Problem and goal
- Users: pet owners (U-1). Source: docs/product/prd.md, U-1
- Success: a freed slot is offered to the first owner on the list.

## Scope

- In: joining the list, the offer, its expiry.
- Out: choosing the vet (waits for OPEN-1 of the PRD).

## Sources

- docs/product/prd.md (F-8, R-3, OPEN-1)

## Functional requirements

- REQ-1: A slot is freed only when a visit is cancelled inside the cancellation window set by F-6; a cancellation outside the window frees nothing, so the waitlist cannot offer without the rules of F-6. Source: docs/product/prd.md F-8
- REQ-2: An offer expires after 30 minutes and is withdrawn when the owner has a visit that week. Source: docs/product/prd.md R-3

## Non-functional requirements

- NFR-1: An offer is sent within 1 minute of the slot being freed. Source: user answer 2038-02-10

## Constraints

- technical: web only. Source: docs/product/prd.md, Constraints

## Edge cases

- EDGE-1: Nobody is on the list → the slot returns to the open slots.

## Assumptions

- ASSUMPTION-1: An owner on the list of a vet accepts any vet of the clinic. Safe because: it is the recommended answer of OPEN-1, not yet decided.

## Open questions

- OPEN-1 of the PRD blocks the choice of vet.

## Readiness

- Ready for architecture: no, because OPEN-1 of the PRD is open
