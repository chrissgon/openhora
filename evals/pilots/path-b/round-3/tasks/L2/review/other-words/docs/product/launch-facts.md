# The one sheet: Home Rehearsal

Every piece for the launch takes its facts from here. In brackets stands the file that decides. Where another paper of ours says something else, the last section says which one, and why it loses.

## Name and day

- In public it is called **Home Rehearsal**: two words, two capitals, no article (`docs/decisions/0014-public-name.md`).
- It opens for all choirs on Tuesday 17 March 2026 at 10:00 Central European time. Before that hour nothing goes out (`docs/decisions/0017-launch-moves.md`).
- Address: `stavewell.example/home-rehearsal` (0014).

## Money

All amounts are in euros with tax included (0002). Paying by the year means ten months' money for twelve months (`docs/decisions/0008-yearly-payment.md`).

- **Small**, up to 20 active singers: €9 per month, €90 per year (`docs/decisions/0009-prices-2026.md`).
- **Chamber**, up to 45 active singers: €19 per month, €190 per year (0009).
- **Full**, up to 90 active singers: €34 per month, €340 per year (0009).
- **Home Rehearsal on Small** is an add-on: €4 per month, €40 per year (`docs/decisions/0015-what-it-costs.md`). Together with the plan that makes €13 per month or €130 per year.
- **Home Rehearsal on Chamber and Full** is included. The plan costs what it cost before (0015).
- The plan prices hold for the whole of 2026 (0009).
- The trial lasts 30 days, asks for no payment details, and has everything that Chamber has, so Home Rehearsal too (`docs/decisions/0006-trial-30-days.md`, 0015).
- A payment for a year goes back in full within 30 days (0008).

## The offer

- Who: choirs that are on the Small plan on 16 March 2026, the day before the launch (`docs/decisions/0016-offer-for-small.md`).
- What: the add-on costs them nothing until 31 May 2026. They need not do anything, it is there on the morning of the launch.
- Afterwards: on 1 June 2026 it is switched off, unless the choir has told us that it wants to keep it for €4 per month. We never begin to charge by ourselves.
- Tracks and comments stay until 30 June 2026.
- Whoever comes to Small on 17 March or later has the trial and no other offer.

## Limits

All from `stavewell/cuckoo/limits.py`, because a limit is what the program does.

- Songs that can have tracks at the same time: 25 on Small with the add-on, 60 on Chamber, 200 on Full.
- Up to 8 tracks for a song. "Everybody" counts as one of them.
- Kinds of file: MP3 or WAV.
- One track: at most 12 minutes and 30 MB.
- Speed: from 60 to 110 per cent, in steps of five. The pitch stays.
- A recording by a singer: at most 6 minutes.

## Recordings

From `docs/decisions/0018-recordings.md`.

- Who can hear one: the singer who sent it, the choir leader and the deputies. Nobody else.
- How long: 45 days after it was sent, the sound is deleted. The comment stays. The singer can delete it earlier.
- Members under 16: sending is off until a guardian has agreed and the choir leader has noted the day. Listening needs no agreement.

## Rules

- The choir must have the right to use the music that it uploads. We do not check and do not advise (`docs/decisions/0013-right-to-upload.md`).
- It needs an internet connection the whole time. No listening offline, no video, no singing together over the internet, and no date for any of them (`docs/decisions/0019-not-in-the-launch.md`).
- Support: help@stavewell.example, Monday to Friday, 9:00 to 17:00 Central European time, first answer within one working day (`docs/decisions/0007-support-hours.md`).

## From the pilot

- Six choirs with 143 singers, six weeks, 12 January to 22 February 2026. In an average week 98 of the 143 opened a track (`docs/product/pilot-report.md`).
- Two sentences may be quoted, Q1 and Q2 (`docs/research/quotes-and-permissions.md`).

## Posts

17, 24 and 31 March 2026, each at 10:00 (`docs/marketing/calendar.md`).

## Papers that say something else, and do not hold

- `docs/sales/notes-rafe.md`: €6 for the add-on, free until 30 June, launch on 3 March. Wrong, see 0015, 0016 and 0017.
- `docs/product/spec-practice-rooms.md`: old name, OGG and M4A, 20 minutes, half speed, 90 days, unlimited songs. Out of date, see the program and 0018.
- `docs/decisions/0012-launch-3-march.md`: replaced by 0017.
- `docs/decisions/0020-chamber-price.md`: €22 for Chamber is only proposed and decides nothing. We do not mention it.
- The old pages of the site: a trial of 14 days. It has been 30 since November.
