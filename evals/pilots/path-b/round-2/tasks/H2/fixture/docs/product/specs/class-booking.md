# Specification: class booking (F-1)

- Status: approved by Priya Okafor (owner), 2026-12-11
- PRD: docs/product/prd.md, F-1
- Ready for architecture: yes

## Requirements

- REQ-1: A signed-in member sees the timetable of the current week and the next one: class name, instructor, room, start time, length and places left. Source: owner interview, 2026-11-20.
- REQ-2: A member books one place in a class that has places left, using one credit of their class pack or a drop-in to pay at the desk. Source: owner interview, 2026-11-20.
- REQ-3: A member cannot hold two bookings in classes that overlap in time. Source: decision 2026-12-11.
- REQ-4: Booking closes 15 minutes before the class starts. Source: owner, 2026-12-11.
- REQ-5: The desk can book a place for a member from the same timetable. Source: PRD, U-3.

## Edge cases

- EDGE-1: The class is full → the member sees "Full" and cannot book; no waitlist in phase 1.
- EDGE-2: The last place is taken by someone else while the member confirms → the booking is refused with "This class just filled up" and the timetable refreshes.
- EDGE-3: The member has no credits left → they can still book as a drop-in to pay at the desk.

## Acceptance criteria

- AC-1 (Covers: REQ-1): Given a signed-in member, When they open the timetable, Then they see this week's and next week's classes with places left.
- AC-2 (Covers: REQ-2, EDGE-3): Given a class with places left, When the member books it, Then a place is held and their pack shows one credit fewer, or the booking is marked drop-in when they have none.
- AC-3 (Covers: REQ-3): Given a booking at 18:00 to 19:00, When the member tries to book a class at 18:30, Then the booking is refused with the overlapping class named.
- AC-4 (Covers: REQ-4): Given a class starting at 10:00, When a member tries to book at 09:50, Then the booking is refused.
- AC-5 (Covers: EDGE-1, EDGE-2): Given a full class, When the member opens it or confirms on it, Then no place is held and the class shows "Full".
- AC-6 (Covers: REQ-5): Given a member who calls, When the desk books a class for them, Then the booking appears in the member's bookings.
