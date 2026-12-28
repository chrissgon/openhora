## 2026-12-28: a list position names its item, and what goes out is shown again (1381; limits L54, L64, L65)

**Decision (the maintainer).** A position of the numbered list of cards goes on deciding at once, and the reply says which item was taken, so that a wrong one can be cancelled. An e-mail, a post, a page other people read and a pull request are not approved by a position: the card is shown again and goes only with its button or a "yes". The sentences were approved word for word.

**What was built.**
- The list and the reply name the item (`runtime/item_name.py`). A plan and an acceptance are "request 12: <title>", because cancelling by message takes the number of the request. "Ask me to cancel it" is said only for a plan, or an acceptance of new tasks, only to a sender who may cancel, and only for the chat's current project, where the next line goes.
- A position approves at once a plan, an acceptance and an effect whose word is in a closed list (`calendar`, `files`, `mailbox`, `tasks`, `deliver`, `topics`). The word is the effect document's. Any other word, and no word, has the card shown again, after every refusal of the approval.
- A card the person named is decided by the next word also when other cards wait. Without this, "shown again, then yes" brought the list back for ever.
- "reject 3" and "release 3" for a plan, an acceptance, an effect or a review send the card again. No "yes" releases.

**Rejected.** Reading "cancel" alone as the last thing approved (the word already rejects the card in view, and it could stop the wrong work). A list of what cannot be undone (a new kind of effect would run at once until someone remembered to add it). Showing every effect again (the maintainer decided otherwise).

**Known limits.** After a position decided, "approve 2" is read as decision number 2, not as the second row; it only sends a card. Cancelling a plan does not take back what was already made or spent. What was archived, trashed, replaced or removed has its way back by hand, and no reply promises to cancel it. Nothing was run against a real service.
