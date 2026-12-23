## 2026-12-23: a routine's language (L2; issue #899)

A routine may have a language of its own (`routine-create --language`, `routine-change --language`; `contracts/runtime.md`, "Routines").

- **A column of its own** (`routines.language`, migration 24, the CHECK of migration 16). Rejected: inside `schedule` or `params`, which are drawn as something else; a cursor, which is not written in one transaction with the approval it must clear.
- **In the approved content only when set**, so `CONTENT_VERSION` stays 2 and every routine approved before keeps its hash. The project's `language` stays outside the hash: a routine with none follows the project.
- **Not from a messaging app.** A messaging channel can hold `routine-edit`, and a language argument there would be a new power; a change from it keeps the language there.
- **The page approves no language it does not show** (`language_shown` of `routine-approve`, closed by default): today's page sends nothing and draws no language line, so it refuses a routine with a language until it does. The terminal's preview prints the content, so it needs no argument. Rejected: letting the page approve it unseen.
- At a fire the language comes from the content just compared with the approved hash, never from a second read.
