## 2026-12-28: The page lists the versions of a source and downloads one, also on another device (#1523)

**What was wrong.** The source panel had the versions and a button for the file, and the service had neither route.

**Decided.**

- The original file of a version is given to the page, also to the page opened on another device of the network (the maintainer, 2026-12-26). Not to a messaging app nor the MCP mode.
- It is compared with its record before the first byte is sent, and the bytes compared are the ones sent. A changed file is not sent.
- It is always saved, never shown: the button says "Download". A file of a source can be a web page, and shown from the page it would run with the page's rights.
- The file of a mailbox's version also needs the right to read the text of an e-mail. Where the settings give neither that right nor the file, no button is drawn.
- Of a refusal, the page draws the sentences written for these two reads and the service's words for a 403; anything else is "This could not be read.", since it may hold a path of the computer.
- Versions that could not be read are said, and never drawn as one version or as none.

**Rejected.** An address with the token in it: it stays in the history of the browser. Showing the types that look harmless: a second rule to keep right, for little.
