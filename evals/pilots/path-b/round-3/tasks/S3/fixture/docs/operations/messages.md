# Mails and short messages

Which message goes out when. The words are in `templates/`, the program fills in the blanks. Kept by Mirela Kosta.

## The messages

| Message | Template | When |
|---|---|---|
| confirmation | `confirmation.txt` | at once after paying |
| trip moved | `changed.txt` | at once after a change |
| reminder | `reminder.txt`, as a short message `reminder-short.txt` | see below |
| cancelled in time | `cancelled-free.txt` | at once |
| cancelled late | `cancelled-late.txt` | at once |
| we do not sail | `stopped.txt` | as soon as the master has decided |

The part about cancelling is a file of its own for each kind of booking (`terms-passenger.txt`, `terms-vehicle.txt` and so on). It is used in the confirmation, after a change and on the ticket.

## The reminder

It is there for one thing: that people who cannot come tell us while it still costs them nothing. So it goes out **12 hours before free cancellation ends**. Half a day is long enough to find out and short enough not to forget it again.

| Kind of booking | Free cancellation ends | The reminder goes out |
|---|---|---|
| passengers, islanders | 24 hours before the departure | 36 hours before the departure |
| with a vehicle | 72 hours before | 84 hours before |
| groups | 14 days before | no mail, Mirela telephones a week before the trip |
| through a partner | as agreed there | none, the partner does it |

Whoever books after this moment gets no reminder. The confirmation is young enough.

## How we write

- The name, then the thing itself in the first line.
- Every limit as a day and a time of day, not only as a number of hours. Nobody likes to count back from 9:00.
- An amount always with the sign: €14.80.
- We say why when somebody loses money. One sentence.
- We are sorry when we have done something wrong, and not when somebody else has.
- No pictures, no advertising, no "do not reply to this mail". They may reply.

## Changing a text

The files are plain text. A word with a dollar sign in front of it is a blank; leave it as it is. On the ticket and on the screen of the machine lines are short: 46 characters on paper, 48 on the screen.

Read a changed text aloud, to somebody who has never been on a ship.

## Which address

help@tarskline.example. It is read every day from 6:30 to 20:30.
