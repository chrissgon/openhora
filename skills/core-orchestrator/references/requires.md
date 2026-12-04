# Writing the requirements

Read this at step 5 when the routed skill declares `metadata.requires`, or when it is not installed and the request implies a class.

For each class in `metadata.requires`, look at the integrations and tools available in this session and at what the project's `AGENTS.md` or state file says is connected, and write the class with one status word: `satisfied by <connector or provider>`, `missing → <what replaces it, for example the user pastes the ticket>`, or `unknown` when you cannot tell. Copy each class name exactly as [requirement-classes.md](requirement-classes.md) spells it; never compose one, and never write the four old bare names (`mailer`, `mailbox`, `scheduler`, `store`), which only the provider resolver still reads as aliases. When the skill is not installed, infer the classes from the request with that table (a post on a social network needs `publisher:<platform>`, with the platform the request names; a ticket needs `integration:issue-tracker`).
