# Mails to customers

The code is in `hall/messages.py`, the texts are the files `hall/templates/message-*.txt`. The application writes the text,
the tablet sends it.

| Kind | When it is sent | What it is for |
|---|---|---|
| `booked` | right after a rental was booked | what, from when to when, what it costs and what to bring |
| `late` | the morning after the last day, then every third day | asks for the gear, names the late fee for a day |
| `returned` | after the return | thanks, and says how the rental ended |
| course | right after a place was booked | dates, instructor, gear, how to cancel |

## Rules for the texts

- One subject for each mail. No advertising.
- Every amount is written out for this booking. We do not send people to a price list (decision 0011).
- The mail after the return says what it has cost: every amount that was charged or kept, and every amount that goes back.
- Plain words. We say "bring it back", not "effect the return".
- No threats. The mail about late gear asks whether something has happened.
- A sentence that would hold an amount of zero is left out.

## Who gets them

The address on the record. For climbers under 18, the address of the guardian. Whoever has no address on the record gets
the same text printed at the desk.

## Not decided

A reminder on the evening before the last day. Caspar wants it, Teodor fears it will be one mail too many. We will look at
it after the autumn season.
