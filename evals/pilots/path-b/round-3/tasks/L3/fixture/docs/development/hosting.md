# Where it runs

## The computer of the desk

A small computer under the desk, behind the box with gloves. The application is in `/srv/toollib`, the state in `/srv/toollib-state/library.json`. The screen program of the desk calls the commands and shows their answers in large letters.

| When | What |
|---|---|
| 08:00 | `notices`, the messages of the day |
| 09:00 | the mail program sends them |
| closing | copy of the state to the computer of the school |
| Sunday | copy of the state on the stick that Piet takes home |

If the messages of a day were not made, make them later with `--today` and that day. The mail program does not send the same message twice.

## The interface

A small web server in front of `toollib.api` runs on the same computer. It is not in this repository, because it knows only one thing: pass on the request and pass back the answer. It has a word of its own by which it recognises the platform; Piet and Renske know it.

## When something does not work

1. The screen of the desk is black: the plug. The vacuum cleaner needs one, and people take this one.
2. "no_library": the state is not where it should be. **Do not start with `init`.** Call Piet.
3. The application says something strange about one member: open the state file with an editor and look, do not write. Then call Piet.
4. Nothing works, and there are nine people in the queue: paper. Name, number of the tool, day. The binder has a page for it. In the evening somebody types it in with `--today`.

## Getting back a copy

Copy the file from the computer of the school. What was done since then is on the paper receipts: the second page of each stays with us, exactly for this day.
