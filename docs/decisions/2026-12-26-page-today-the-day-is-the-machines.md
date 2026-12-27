## 2026-12-26: the day of the page is the local day of the machine that runs openhora (PAGE-TODAY; #1522)

**Decision.** `clock` says the day and the moments it began and ends, by the machine that runs openhora and its zone's rules on that day. What was done today is what has `done_at` inside that day. `status` carries `done_at` for the page alone, only on a task whose last change is inside the day, so no answer of the terminal, a messaging app or the MCP mode changes.

**Why.** The work and its records are of that machine, and one board must show one day wherever it is opened.

**Rejected.** The browser's day (a phone in another zone would show another day); a history read for each done task (one request a task); a guessed end for a task on a task board.
