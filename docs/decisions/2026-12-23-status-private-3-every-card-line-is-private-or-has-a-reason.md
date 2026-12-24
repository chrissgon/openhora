## 2026-12-23: every line of a card is private or is shown for a written reason (STATUS-PRIVATE-3; #1426)

**What was found.** The card of a file moved to the trash showed the file's name and folder, as the service holds them, to every reader, the MCP mode and any messaging sender included. Its lines used the keys of the card that creates a file, whose name is the person's own words, so they were not in `phrases.CARD_PRIVATE`. The builders of the other cards of the person's accounts (calendar, mailbox, e-mail, files, to-do list) were read line by line. One more line could show a text the service holds: the new title or place of a changed event, because a card revised with "add this to the title" writes the title the calendar holds with the person's words added.

**Decision.**

- The trash has keys of its own for the name and the folder (`CARD_FILE_TRASH_NAME`, `CARD_FILE_TRASH_FOLDER`), and they are private with `CARD_FILE_FOUND`.
- The group that shows them is `read-files`, not `ask-mail`: a sender must hold it to ask for a trash, and finds the same names with `file-read`. With `ask-mail` such a sender would have lost the approval on their phone, because a card with a line left out is not approved there.
- `CARD_CAL_AFTER_TITLE` and `CARD_CAL_AFTER_WHERE` are private with `ask-mail`. Nobody loses an approval: the card of a change always carries the event's current title, which was private already. The price is that who may not read the calendar does not see the new title of a change, not even when it is only the person's words.
- A test (`runtime/tests/test_card_private_lines.py`) reads the table of card lines. A line that carries a value is private, or is in the test's list with the reason it is shown to all. A new line is in neither, and the test fails until somebody decides.

**What is shown to all, by reason.** The account's own address; a place by the name the project's configuration or its source list gives it; what the request asks to write that is new, or a file of the project; times, counts, sizes, ids and check codes; the platform's own command; the card of a video, which is the project's work.

**What stays.** A card of a trash made before this change keeps its old lines with the name and the folder, which every reader sees; only its question "is this the one?" is hidden. A decision asked for in plain words at the terminal is still stored as text cut at 120 characters, which the MCP mode reads in the conversation: for a trash asked for by a part of the name, the whole name and folder fit, because they are on the first line. The place to close it is `ops_natural.py`: it is held by other work, and the fix goes with the second slice of #1391.
