# Events

The list `events` says what has happened and when. We answer three questions with it: what came and went in a month, what happened to one piece, and what we have to tell a family that asks.

## Rules

1. A line is never changed and never deleted.
2. A line holds **only numbers, days, rooms and codes**. No names, no addresses, no sentence that a person has typed. The list outlives the families in it (decision 0005).
3. Every change of the state of a piece writes a line, in the function that makes the change.
4. A new kind is entered in `KINDS` in `smallcoat/events.py` and in the table below. A test compares the two.

## Kinds

| Kind | When | Numbers |
|---|---|---|
| `family-joined` | a new family | family, room |
| `family-changed` | a child or a size was entered | family, child |
| `family-left` | the family was deleted | family, room |
| `item-came` | a piece came in or came back | item, room, family |
| `item-taken` | a family took it | item, room, family |
| `item-removed` | the team took it off the rail | item, room, why |
| `item-put-aside` | it lies on the shelf for a wish | item, room, family, wish |
| `item-nobody-came` | its last day is over, and nobody came for it | item, room, family, wish |
| `item-given-up` | the wish was withdrawn, or the family has left | item, room |
| `wish-left` | a family has left a wish | wish, family |
| `wish-done` | the wish is fulfilled, withdrawn or closed | wish, family, how |

## Reading them

`events.of_item` gives the life of one piece. `events.between` gives a span of days, with the first and the last day in it. The month's report counts by kind and room.
