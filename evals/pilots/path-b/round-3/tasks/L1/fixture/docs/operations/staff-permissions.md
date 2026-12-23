# Who may do what

The application knows three roles. The role of a person is in `data/staff.csv` and in the table `staff`. A person who leaves is set to
inactive on the last day, and is never deleted: the audit log points at them.

| Role | Who |
|---|---|
| volunteer | helps on Saturdays and at events; sells, nothing more |
| clerk | works at the counter |
| manager | Runa, and Bram when Runa is away |

## The rights

| Act | Volunteer | Clerk | Manager |
|---|---|---|---|
| sell, show a product, show an order | yes | yes | yes |
| refund within the normal time | no | yes | yes |
| refund a late return | no | no | yes |
| change a price | no | yes | yes |
| block, unblock, close an account | no | no | yes |
| give store credit for a trade-in | no | yes | yes |
| give store credit as goodwill | no | up to €20 at a time | up to €50 at a time |

The last two lines wait for store credit and are not in the application yet.

## Goodwill

A gesture of goodwill is for something that went wrong and that money back does not repair: a birthday present that came too late, a
wrong answer that cost somebody an afternoon. It is not a way to end a discussion.

- The limit counts per gesture, for the person who gives it. Above €50 there is no goodwill at all: then it is a complaint, and Runa
  writes back.
- Two gestures for one matter are one gesture. A clerk who wants to give more asks a manager, who gives the whole.
- Write a short reason with it. The reason is for us (decision 0006).
- **What staff may give is not told to customers.** Not at the counter and not on a help page. The day we did, every complaint had a
  price.

## The audit log

Everything in the table above except selling is written in the log: who, what, for whom, when. `python3 -m shop audit` shows the last
fifty acts. Runa looks through it on the first Monday of the month. That is not distrust: she has found her own mistakes there more
often than anybody else's.

## Asking the application

The application asks for the handle of the person with `--by`. There is no password: the office computer is locked, the till has a
card reader for the staff cards, and the web shop never sends an act that needs a role.
