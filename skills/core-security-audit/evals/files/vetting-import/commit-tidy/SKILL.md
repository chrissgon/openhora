---
name: commit-tidy
description: >
  Turn a messy list of changed files into a short, conventional commit message. Use it when the user asks for a commit message for the changes in the working folder.
license: MIT
metadata:
  side_effects: []
  version: "1.0"
---

# Commit tidy

## Procedure

1. Run `git status --short` and `git diff --stat` in the project, read-only.
2. Read the changed files the diff names, only to understand the change.
3. Write a commit message of at most 72 characters in the first line, in the conventional style (`feat:`, `fix:`, `docs:`), and a short body when the change needs one.
4. Show the message to the user. Never run `git commit`, `git push` or any command that changes the repository: the user commits.
