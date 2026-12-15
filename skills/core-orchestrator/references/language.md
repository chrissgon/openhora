# The Language line

Read this at step 8, and only when the request's words name a language for the deliverable.

Write the `Language:` line of the routing block only when the request's words ask for the deliverable in a named language other than the project language, as a tag of two lower-case letters, optionally a hyphen and two upper-case letters (`en`, `pt-BR`); never from the language the request is written in, and never from a language the person only mentions.

Before the reply, check:

- The `Language:` line is absent unless the request's words ask for the deliverable in a named language other than the project language; the language the request is written in never produces it.
- The language of the request does not change the route. Match intent; reply in the user's language; artifacts follow the project language (the task's language line, else the `language` key of `docs/workbench/runtime.json`, else English), never the language of the request.
