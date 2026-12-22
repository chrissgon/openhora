# PRD: Orchard Lane Yoga class booking

- Status: approved by Priya Okafor (owner), 2026-12-04
- Language: en
- Date: 2026-12-04

## Problem

Members can only book by phone or at the desk, during desk hours (07:00 to 20:00). The desk spends about two hours a day on booking calls (Source: desk log, November 2026, kept by the owner). Classes are capped at 18 mats in Room A and 10 in Room B, and the paper lists are often wrong at the door (Source: owner interview, 2026-11-20).

## Users

| Id | Group | What they need | Source |
|----|-------|----------------|--------|
| U-1 | Members (about 240 active) | Book and cancel classes at any hour from their phone | owner interview, 2026-11-20 |
| U-2 | Instructors (6) | See who is booked before the class and mark who came | owner interview, 2026-11-20 |
| U-3 | Front-desk staff (3) | Book for walk-ins and members who call, and fix a booking | owner interview, 2026-11-20 |

## Features

| Id | Feature (outcome for the user) | Priority | Phase | Spec | Source |
|----|--------------------------------|----------|-------|------|--------|
| F-1 | A member sees the week's timetable and books a place in a class | must | 1 | docs/product/specs/class-booking.md | owner interview, 2026-11-20 |
| F-2 | A member cancels a booking and gets the class credit back when it is early enough | must | 1 | docs/product/specs/cancellation.md | owner interview, 2026-11-20 |
| F-3 | An instructor or the desk sees a class's roster and marks attendance | must | 1 | docs/product/specs/class-roster.md | owner interview, 2026-11-20 |
| F-4 | A member joins a waitlist for a full class and is booked when a place frees up | should | 2 | not yet | owner interview, 2026-11-20 |
| F-5 | A member sees how many classes are left on their class pack | should | 2 | not yet | desk log, November 2026 |
| F-6 | A member pays for a class pack online | later | 3 | not yet | decision 2026-12-04 |

## Success metrics

| Metric | Baseline | Target | How measured |
|--------|----------|--------|--------------|
| Share of bookings made in the app | 0% | 60% within 3 months of phase 1 | bookings table, by channel |
| Desk time on booking calls | about 2 h per day | under 30 min per day | desk log |
| Roster wrong at the door | none (not counted) | none | instructor report after class |

## Constraints

- Members sign in with their email and a one-time code; no passwords (decision 2026-12-02).
- Members already have records at the desk; there is no self sign-up in phase 1 (owner interview, 2026-11-20).
- No online payment before phase 3 (decision 2026-12-04).

## Risks

- Members who do not use smartphones keep calling the desk; the desk must be able to book for them (F-3 and the desk side of F-1).
- A roster that is wrong at the door undoes the trust in the app; attendance marking is part of phase 1.

## Release phases

- Phase 1: F-1, F-2, F-3.
- Phase 2: F-4, F-5.
- Phase 3: F-6.

## Assumptions

- ASSUMPTION: members open the app on their phone; the desk uses a laptop. Reason: owner interview, 2026-11-20, not measured.
