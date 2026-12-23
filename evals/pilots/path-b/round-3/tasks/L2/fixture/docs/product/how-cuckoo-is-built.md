# How the thing with the tracks is built

*Cormac Teale, 12 February 2026. For the next person who has to repair it on a Sunday, probably me.*

## The parts

| File | What it knows |
|---|---|
| `stavewell/cuckoo/limits.py` | Every number. If you look for a number somewhere else, you are in the wrong file |
| `stavewell/cuckoo/tracks.py` | Files that leaders add: what we accept, how many, which one a singer gets |
| `stavewell/cuckoo/player.py` | Speed and repeating. No sound, only sums |
| `stavewell/cuckoo/recordings.py` | What singers send, who can hear it, when it is deleted |
| `stavewell/plans.py` | Whether a choir has all this at all |

The web part and the store are somewhere else, and call these. They know no numbers of their own. If a sentence with a number stands on the screen, it comes from the error or from the table of limits.

## Four things that look strange, and why they are as they are

**We read the first bytes of a file and not its name.** In the pilot there was an `alto_final.mp3` that was a WAV, and a `tenor.wav` that was a photograph.

**We do not convert.** Converting sounds helpful. It would need a program of somebody else, on our servers, that eats files from strangers. I have seen what comes of that. A clear sentence at the time of adding is cheaper for everybody.

**A new track for the same part replaces the old one at once.** No history. Leaders asked for exactly one version. Whoever wants to keep the old one has it on their own computer.

**The slowest speed is 60.** The stretching is done by the browser. Below 60 it sounds like a bath running empty, in every browser that I have. The first specification said half speed. I have tried it out on Oda.

## The round at night

At 3:00 the round goes through all recordings and deletes the sound of those that are older than the limit. The comment stays. The round writes down how many it has deleted and not which ones. If it has not run by 6:00, I get a message, and so does Signe.

A recording that was sent on 17 March in the evening is therefore gone in the night after 1 May.

## The fault with the end that is missing

Two old browsers send the last piece of a long recording only when the page is closed. If the telephone is locked first, nothing comes any more. The repair: we ask for a piece every five seconds instead of at the end, count them, and say "sent" only when all of them have arrived. Planned for 2 to 6 March, then a week in which it only runs.

## What is not there

- Keeping tracks on the telephone. The browser can do it in principle, but then a deleted track would no longer be deleted, and I do not want to explain that to Signe.
- Knowing who has listened to what. Deliberately. There is a count for the whole choir and the week, for the costs, and nothing for a person.
