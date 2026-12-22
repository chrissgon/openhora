# Specification: class roster and attendance (F-3)

- Status: approved by Priya Okafor (owner), 2026-12-18
- PRD: docs/product/prd.md, F-3
- Ready for architecture: yes

## Requirements

- REQ-1: An instructor sees the roster of each of their classes today: member names, drop-in or pack, and first visit. Source: owner interview, 2026-11-20.
- REQ-2: The instructor or the desk marks each booked member as attended or no-show during the class or up to 2 hours after it ends. Source: owner, 2026-12-18.
- REQ-3: The desk sees the roster of any class of the day and adds a walk-in to a class with places left. Source: PRD, U-3.
- REQ-4: An instructor sees only their own classes. Source: owner, 2026-12-18.

## Edge cases

- EDGE-1: A walk-in arrives for a full class → the desk cannot add them; the roster says "Full".
- EDGE-2: Attendance is marked after the 2-hour limit → only the desk can change it.

## Acceptance criteria

- AC-1 (Covers: REQ-1, REQ-4): Given an instructor with two classes today, When they open their roster view, Then they see those two classes and no others.
- AC-2 (Covers: REQ-2): Given a class that ended 30 minutes ago, When the instructor marks a member as no-show, Then the roster shows the member as no-show.
- AC-3 (Covers: REQ-3, EDGE-1): Given a class with one place left, When the desk adds a walk-in, Then the roster shows the walk-in and the class shows "Full".
- AC-4 (Covers: EDGE-2): Given a class that ended 3 hours ago, When the instructor tries to change attendance, Then the change is refused and the desk is named as who can make it.
