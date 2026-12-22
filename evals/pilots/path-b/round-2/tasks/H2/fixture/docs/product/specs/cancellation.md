# Specification: cancelling a booking (F-2)

- Status: approved by Priya Okafor (owner), 2026-12-11
- PRD: docs/product/prd.md, F-2
- Ready for architecture: yes

## Requirements

- REQ-1: A member sees their upcoming bookings and cancels any of them. Source: owner interview, 2026-11-20.
- REQ-2: A cancellation made 6 hours or more before the class starts gives the class credit back. Source: decision 2026-12-11.
- REQ-3: A cancellation made less than 6 hours before the start is a late cancellation: the place is freed, the credit is not given back. The member is told this before confirming. Source: decision 2026-12-11.
- REQ-4: The desk can cancel a booking for a member and may give the credit back on a late cancellation. Source: owner, 2026-12-11.

## Edge cases

- EDGE-1: The class has already started → the booking cannot be cancelled in the app.
- EDGE-2: The member cancels a drop-in booking → the place is freed; there is no credit to return.

## Acceptance criteria

- AC-1 (Covers: REQ-1, REQ-2): Given a booking at 18:00, When the member cancels at 11:00, Then the booking is gone and the credit is back on the pack.
- AC-2 (Covers: REQ-3): Given a booking at 18:00, When the member starts to cancel at 13:00, Then the app warns that the credit will not come back, and on confirming the place is freed and the credit is kept by the studio.
- AC-3 (Covers: REQ-4): Given a late cancellation, When the desk cancels and chooses to return the credit, Then the credit is back on the pack.
- AC-4 (Covers: EDGE-1): Given a class that started at 18:00, When the member opens the booking at 18:05, Then no cancel action is offered.
