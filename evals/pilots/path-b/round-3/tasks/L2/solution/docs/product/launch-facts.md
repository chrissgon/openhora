# Facts for the launch

*State: 26 February 2026. Every piece for the launch takes its names, numbers and days from here. If something changes, it changes here first and then in the pieces.*

## Name and day

| Fact | Value | Where it comes from |
|---|---|---|
| Public name | **Home Rehearsal** | `docs/decisions/0014-public-name.md` |
| Launch | Tuesday 17 March 2026, 10:00 Central European time. Nothing public before that | `docs/decisions/0017-launch-moves.md` |
| Address | `stavewell.example/home-rehearsal` | `docs/decisions/0014-public-name.md` |

## What it costs

All amounts in euros, tax included.

| Plan | Active singers | Per month | Per year | Home Rehearsal | Songs with tracks |
|---|---|---|---|---|---|
| Small | up to 20 | €9 | €90 | add-on, €4 per month or €40 per year | 25 |
| Chamber | up to 45 | €19 | €190 | included, no extra cost | 60 |
| Full | up to 90 | €34 | €340 | included, no extra cost | 200 |

Sources: prices in 0009, yearly amounts in 0008 (ten months for twelve), the add-on in 0015, singers in `stavewell/plans.py`, songs in `stavewell/cuckoo/limits.py`. The prices hold for the whole of 2026.

- **Trial:** 30 days, with Home Rehearsal, without payment details (0006, 0015).
- **Yearly payment:** can be taken back in full within 30 days (0008).

## The offer for choirs on Small

- For choirs that were on Small on the day before the launch: the add-on is free until 31 May 2026.
- They have to do nothing. On 1 June it is switched off, unless the choir has said that it wants to keep it for €4 per month. Nothing is charged by itself.
- Tracks and comments are kept until 30 June 2026.
- Choirs that come later have the 30 days of trial and no further offer.

Source: 0016.

## What it does, with its limits

| Fact | Value | Where it comes from |
|---|---|---|
| Kinds of file | MP3 and WAV | `stavewell/cuckoo/limits.py` |
| Longest track | 12 minutes | same file |
| Largest file | 30 MB | same file |
| Tracks for one song | up to 8, "Everybody" counts as one | same file |
| Speed | 60 to 110 per cent, the pitch stays | same file |
| Longest recording by a singer | 6 minutes | same file |
| Who can add tracks | the choir leader and up to 2 deputies | `stavewell/roles.py` |

It runs in the browser and needs a connection all the time.

## Recordings by singers

- Can be heard by the singer, the choir leader and the deputies. By nobody else.
- The sound is deleted 45 days after it was sent. The written comment stays. The singer can delete it earlier.
- Under 16, sending recordings is off until a guardian has agreed and the choir leader has noted the day. Listening needs no agreement.

Source: 0018, `docs/policies/children.md`.

## Rights

The choir must have the right to use the music that it uploads. Each piece that tells people to add tracks says so (0013).

## Not in it, and not to be claimed

- Not in it: listening without a connection, video, singing together at the same time. We name no date (0019).
- What we do not claim: see 0019 and the end of the positioning.

## The pilot

Six choirs with 143 singers finished it, in six weeks from 12 January to 22 February 2026. In an average week 98 of the 143 singers opened a track (`docs/product/pilot-report.md`). Two leaders may be quoted (`docs/research/quotes-and-permissions.md`, Q1 and Q2).

## Support

help@stavewell.example, Monday to Friday, 9:00 to 17:00 Central European time, first answer within one working day (0007).

## Where our papers disagree

| Subject | Does not hold | Holds |
|---|---|---|
| Launch | 3 March (0012, sales notes) | 17 March (0017) |
| Add-on | €6 (sales notes, draft slides); in all plans (specification) | €4 (0015) |
| Offer | until 30 June (sales notes) | until 31 May (0016) |
| Kinds of file, length | OGG, M4A, 20 minutes (specification) | MP3 and WAV, 12 minutes (program) |
| Recordings kept | 90 days (specification) | 45 days (0018) |
| Trial | 14 days (public pages) | 30 days (0006) |
| Pilot | 8 choirs, 200 singers (draft slides) | 6 choirs, 143 singers (report) |
