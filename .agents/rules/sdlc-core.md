---
trigger: always_on
description: "Core SDLC conventions \u2014 backlog discipline, minimal diffs, canonical sources."
---

# SDLC core (always on)

- **Work from the backlog provider.** Pick/claim ready work via `/task-claim <item-ref>`; don't invent work or
  skip provider status transitions. See [`docs/project/00-backlog-workflow.md`](../../docs/project/00-backlog-workflow.md).
- **Minimal diffs.** Targeted edits over rewrites; no drive-by refactors; touch one module per task.
- **Tests for behavior changes.** Run lint + the narrowest test scope (per [`AGENTS.md`](../../AGENTS.md)).
- **Don't invent contracts.** Check [`docs/CANONICAL_SOURCES.md`](../../docs/CANONICAL_SOURCES.md)
  before using an API path, config key, schema name, or status value.
- **PRs reference the item** the way the provider expects (`Refs <ID>` or `Closes #<N>`); keep the written contract and code in agreement.
- **Unclear requests first.** Name what is ambiguous, and the simpler option if there is one, before coding.
- **Change only what was asked.** Mention unrelated problems or dead code instead of fixing them.
- **Define the check first.** Turn the task into something you can verify, such as a failing test, before looping.
- **Loop:** `/spec → /plan → /implement → /test-and-fix → /pr-ready`.
