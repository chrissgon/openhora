# 0014 An interface for the platform

- Status: Accepted
- Date: 15 June 2023

## The question

The neighbourhood platform has an app that 2,300 people in Hollowmere use for the calendar of the waste collection. They ask whether our tools could be in it.

## What we decided

Yes. We give them an interface. They do not get a copy of our data, because a copy is wrong after an hour.

- The interface speaks about tools, loans, reservations and the number of a member. Never about a name.
- It gives the rules as numbers too (`/v1/policy`), so that the app does not have to know them. The first app of the platform showed "3 weeks" for a year because somebody had typed it.
- It is version 1. We promise that what is in version 1 stays (`docs/legal/platform-agreement.md`).

## What follows

- The reference is in `docs/api/`, and a change of the interface that is not there does not exist.
- We think twice before we add a field, because we keep it.
