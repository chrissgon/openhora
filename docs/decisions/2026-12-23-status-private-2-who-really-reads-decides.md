## 2026-12-23: who really reads decides, not the word of the channel (STATUS-PRIVATE-2; #1421)

**What was found.** Three places still gave a reader who may not read the person's mail what the rule of STATUS-PRIVATE takes away, each shown by a test that failed first.

1. A line typed through the MCP mode is done as the channel `chat`. `private_view` and `task_view` compared that word, so `/pending <id>` gave the MCP mode a card with the lines its own call hides.
2. The conversation keeps the answer of a `/pending <id>` the person typed, and the MCP mode reads the conversation.
3. The mirror on the task board wrote the whole note of a failed write to the person's own accounts.

**Decision.**

- `private_view` and `task_view` follow the rules of the MCP mode for a line it carried (`ops_actor.label`). A line the terminal or the page carried is read as before.
- An answer of the conversation that is a decision with a private line on its card, a card that cannot be read as one, or the messaging sender who asked (`result.asker`) is the neutral line of STATUS-PRIVATE for every reader but the terminal, the page and the conversation. Any other decision is shown as it is, one with no card (a post, a write-back) too.
- The board gets the note as a reader nobody named gets it: the step, the code and the field. The note of any other task is written whole. An item written before gets the reduced note at the next sync, because its text changed; the board's own history of the item is not in our hands.

**What stays.** A decision asked for in plain words at the terminal is stored as text whose body is cut at 120 characters: on the card that saves a file somebody sent, the first letters of the file's name can fit. The place to close it is `runtime/ops_natural.py`, held by other work. The card of a file moved to the trash shows the file's name and folder to every reader, because its lines are not in `phrases.CARD_PRIVATE`.

**What it costs.** A person who reads their failures only on the board sees the code there, and the sentence in the terminal or on the page.
