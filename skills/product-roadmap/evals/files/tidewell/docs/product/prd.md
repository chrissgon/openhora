# PRD: Tidewell

- Owner: product-prd
- Status: approved
- Date: 2038-02-07
- Brief: docs/workbench/briefs/tidewell.md

## Summary

A scheduling tool for small veterinary clinics: pet owners book visits online, the clinic runs its day from one schedule.

## Problem and goal

- Problem: clinics lose visits to phone tag and no-shows. Source: brief
- Goal: most visits are booked online and few owners miss their visit. Source: brief

## Users

- U-1: Pet owners. Situation: book a visit for a dog or a cat a few times a year. Needs: pick a free slot without calling. Source: brief
- U-2: Front-desk staff. Situation: run the day's visits for 2 to 4 vets. Needs: see who comes, when and with which vet. Source: brief, facts established without asking

## Scope

- In: online booking, the clinic schedule, messages to owners. Source: brief decision 1
- Out: medical records, billing. Source: brief decision 2

## Sources

- docs/workbench/briefs/tidewell.md

## Features

- F-1: Online booking page. Outcome: an owner picks a free slot and books a visit without calling. Priority: must. Phase: P-1. Needs: F-2. Source: brief decision 1
- F-2: Slot calendar. Outcome: the clinic sees the open and the taken slots of each vet. Priority: must. Phase: P-1. Needs: F-3. Source: brief decision 1
- F-3: Clinic hours and vet rota. Outcome: the clinic sets its opening hours and which vet works on which day. Priority: must. Phase: P-1. Source: brief decision 1
- F-4: Visit reminders. Outcome: an owner gets a reminder 2 days before the visit. Priority: must. Phase: P-1. Source: brief decision 3
- F-5: Day sheet. Outcome: the front desk prints the list of the day's visits per vet. Priority: must. Phase: P-1. Needs: F-2. Source: brief decision 1
- F-6: Cancellation rules. Outcome: the clinic sets the free-cancellation window and owners see it when they book. Priority: should. Phase: P-3. Source: brief decision 5
- F-7: Message templates. Outcome: the clinic edits the wording of the messages owners receive. Priority: should. Phase: P-2. Source: brief decision 3
- F-8: Waitlist. Outcome: an owner joins a waitlist and is offered a slot that opens. Priority: should. Phase: P-2. Source: brief decision 5
- F-9: Multi-clinic accounts. Outcome: one owner of several clinics switches between them. Priority: later. Phase: none. Source: brief decision 6

## Success metrics

- M-1: Visits booked online. Target: 60% of visits. Baseline: none. Measured by: the booking source of each visit. Source: user answer 2038-02-03
- M-2: Missed visits. Target: under 8% of visits. Baseline: none. Measured by: visits marked missed by the front desk. Source: user answer 2038-02-03

## Constraints

- technical: web only, no native app. Source: brief decision 4

## Dependencies and risks

- R-1: The text-message gateway delays or drops messages. Trigger: delivery reports show more than 5% of messages late. Impact: F-4 reminders reach owners too late and missed visits stay high. Mitigation: send the reminder by e-mail too.
- R-2: Two owners pick the same slot at the same moment. Trigger: a slot gets two bookings. Impact: F-1 books a visit the clinic cannot honour. Mitigation: hold a picked slot for 5 minutes.
- R-3: A freed slot is offered to an owner who already rebooked. Trigger: an owner gets an offer for a visit they no longer need. Impact: F-8 sends offers that annoy owners. Mitigation: an offer expires after 30 minutes and is withdrawn when the owner has a visit that week.

## Release phases

- P-1: Core. Includes: F-1, F-2, F-3, F-4, F-5. Exit: (a) an owner books a visit online without calling, and receives the reminder; (b) the front desk runs a whole day from the printed day sheet without another schedule. Source: brief
- P-2: Smarter scheduling. Includes: F-7, F-8. Exit: freed slots are offered again and the clinic words its own messages. Source: brief
- P-3: Policies. Includes: F-6. Exit: owners see the cancellation window when they book. Source: brief

## Assumptions

- ASSUMPTION-1: Every clinic works in one time zone. Safe because: the brief names clinics in one city.

## Open questions

- OPEN-1: May an owner join the waitlist of a vet they have not seen before? Blocks: F-8. Recommended: yes, for any vet of the clinic, because the clinic assigns the vet at the visit.

## Notes from the interviews

- Two clinics asked for a calendar-file export of an owner's booked visits (F-10, later, no phase yet).

## Readiness

- Ready for feature specs: yes for P-1; F-8 waits for OPEN-1
