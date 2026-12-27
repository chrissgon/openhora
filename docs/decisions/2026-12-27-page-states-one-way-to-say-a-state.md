## 2026-12-27: a panel that cannot be drawn says why, in one way (PAGE-STATES; #1511)

One pure model (`interface/js/app/models/panel-state.js`) answers why a panel cannot be drawn, from the state of the service for the project and from the reads the panel cannot do without: loading, closed (the project cannot be read, or its settings wait to be accepted), gone, newer (the service lacks the read), refused or failed. One panel (`interface/js/app/waiting.js`) says it under the title of what was opened, so the panel opened before never stays under another address. The service's own words of a read that failed are drawn for a 403 only, since any other may hold a path or a command of the machine; a failed read says "This could not be read." (written once, in `interface/js/format.js`), and Try again is offered only when asking again may help. The panel moves the focus only from what opened it or from within its own place, never from who types or stands elsewhere. A loading line is shown after 300 ms, in CSS, so that a quick read shows no sign.

Part 1 covers a task, a request, a chain, the instructions, the held files, the routines and the videos, and the messages between agents take their words from the model. Parts 2, 3 and 6 bring the lists (a building, the agent drawer, the inbox, the setup guide), the control room and the decision card to it.

Rejected: a state in each panel's own block (that is how they came to differ); a loading sign at once (it blinks on most reads); a least time for the sign (it would hold back an answer); hiding what no service reads yet.

Limits: a panel with an answer keeps it when a later read fails, with no sign, as before. The read times behind 300 ms were measured on one machine; a phone far from the service sees the sign more often.
