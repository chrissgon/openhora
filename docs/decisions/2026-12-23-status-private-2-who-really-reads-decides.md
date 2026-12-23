## 2026-12-23: who really reads decides, not the word of the channel (STATUS-PRIVATE-2; #1421)

**What was found.** Three places still gave a reader who may not read the person's mail what the rule of STATUS-PRIVATE takes away, each shown by a test that failed first.

1. A line typed through the MCP mode is done as the channel `chat`. `private_view` and `task_view` compared that word, so `/pending <id>` gave the MCP mode a card with the lines its own call hides.
2. The conversation keeps the answer of a `/pending <id>` the person typed, and the MCP mode reads the conversation.
3. The mirror on the task board wrote the whole note of a failed write to the person's own accounts.

**Decision.**

- `private_view` and `task_view` follow the rules of the MCP mode for a line it carried (`ops_actor.label`). A line the terminal or the page carried is read as before.
- An answer of the conversation that is a decision whose card has a private line, or a card that cannot be read as one, is the neutral line of STATUS-PRIVATE for every reader but the terminal, the page and the conversation. A card with no private line is shown as it is.
- The board gets the note as a reader nobody named gets it: the step, the code and the field. The note of any other task is written whole. An item written before gets the reduced note at the next sync, because its text changed; the board's own history of the item is not in our hands.

**What it costs.** A person who reads their failures only on the board sees the code there, and the sentence in the terminal or on the page.
