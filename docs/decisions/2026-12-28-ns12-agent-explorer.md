## 2026-12-28: what "read-only" means for the agent `explorer` (NS12)

`agents/explorer.md` runs `eng-codebase-map` or `eng-impact-analysis`, one for each delegation. "Read-only" means what the map's skill already says of itself: it never changes code; it writes only the document of the one skill it runs. It keeps a shell, because both skills take their numbers from commands, and the tool that loads a skill: without it the built agent is given no list of skills (measured in review with a stand-in provider), so it has seven tools and not the six first planned. The limit on writing is in the agent's text and is not enforced.

Rejected: reading tools only (the skills could not run their scripts, so a map would hold no measured numbers); a shell without writing (both skills define their result as a file, which the next skills read); a cheaper model in the override (nobody asked for it, so the agent uses the conversation's model); making a skill call the agent (it would change a tested skill).

Not proven: no model was run through this agent, and how much context it saves the main conversation was not measured. The eval runner tests folders of `skills/` and has no test of an agent file.
