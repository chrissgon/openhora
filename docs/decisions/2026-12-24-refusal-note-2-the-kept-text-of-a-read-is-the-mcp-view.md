## 2026-12-24: What the conversation keeps of a decision read in plain words is what the MCP mode may read (REFUSAL-NOTE-2; #1391, #1426)

**What was wrong.** A decision asked for in plain words was stored in the conversation as it was answered, cut at 120 characters. The MCP mode reads the conversation. For a trash asked for by a part of the file's name, the whole name and the folder were in that text; for the save of a file somebody sent, the first letters of its name. The same held for a messaging sender who asks for the card of the file they sent and holds no group for private lines.

**Decided.**

- When the read shows the card of an effect, the conversation keeps the same read as the MCP mode's own call gets it (`ops_natural.run`, for `pending` and `task`). The private text of the card never enters the conversation, so no later reader has to remember to hide it.
- When a line was left out, the kept text says so in the person's language and names the decision that shows it whole (`NAT_KEPT_CUT`).
- Any other decision is kept as it was said: the review of a refused pull request stays in the person's language.
- A messaging sender who holds a group for private lines keeps the neutral word, as before.
- Rejected: the neutral word everywhere, because the conversation would no longer say which decision was read. Rejected too: the whole text kept and hidden from the other readers, because every reader of the conversation, those to come included, would have to hide it.

**What a person sees.** At the terminal the answer is whole. On the page, a decision asked for in plain words is answered without the private lines, the first time too, because the page's chat is drawn from the conversation; a line that waited in the queue is the same. The card on the page still shows every line.

**What stays.** The page has no link from that answer to the card; it comes after the interface's final pull request. An answer stored before this change keeps its text. A typed `/pending <id>` is stored whole and hidden from the other readers when the conversation is shown (`ops_reads._private_card`), as before.
