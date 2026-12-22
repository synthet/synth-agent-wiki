# Wiki activity log

Append-only. One line per wiki restructure, newest under the current month.
Format: `- YYYY-MM-DD: <verb> — <details and paths>` (verbs: `created`, `updated`, `ingested`,
`lint-fixed`, `reorganized`).

## 2026-12

- 2026-12-19: ingested — Synth Mux TourBox preset note (private `wiki/notes/`, revision `a584a393`) into 19 candidate claims under `Synth Mux` and `Synth Mux TourBox preset`. Validation found zero errors; rendering completed for 293 pages.
- 2026-12-18: ingested — note on reaching Herdr sessions from a phone and other PCs (private `wiki/notes/`, revision `f1ca023e`) into 27 candidate claims under `Tailscale network of the owner's PCs`, `Herdr phone app`, `Windows OpenSSH administrator keys`, `Moving a Claude Code session between PCs` and `Herdr peer machines`. Validation found zero errors; rendering completed for 292 pages.
- 2026-12-18: ingested — Synth Mux fork note (private `wiki/notes/`, revision `872d8233`) into 22 candidate claims under `Synth Mux`, and Claude Code language server note (revision `1ab897d4`) into 6 under `Claude Code language server plugins`. Refreshed the Herdr desktop note (revision `021a6aea`): 19 candidate claims replace the 23 from revision `65a5143c`, which are now stale. Validation found zero errors; rendering completed for 288 pages.
- 2026-12-18: ingested — Herdr desktop setup and fork note (private `wiki/notes/`, revision `65a5143c`) into 23 candidate claims under `Herdr desktop app`, `Herdr peer machines`, `Herdr themes` and `synthet/herdr-app fork`. Validation found zero errors; rendering completed for 286 pages.
- 2026-12-12: ingested — Codex hook and MCP startup failures note (private `wiki/notes/`, revision `a4bb88c9`) into 23 candidate claims under `Codex hooks on Windows`, `agent-mail Codex hook template`, `Codex desktop app paths` and `image-scoring-pipeline Codex hooks`. Validation found zero errors; rendering completed for 184 pages.

## 2026-11

- 2026-11-05: updated — `docs/ecosystems/image-scoring/operations-runbook.md` (new section 7, updating a remote GPU runner).
- 2026-11-03: updated — refreshed the Vexlum MCP and UI E2E note (revision `07117353`) after PRs #784, #768 and #794 merged, adding the headless defaults and the #785 run results; 34 candidate claims replace the 29 from revision `4f4efbe6`, which are now stale. Validation found zero errors; rendering completed for 149 pages.
- 2026-11-03: updated — ingested the Vexlum MCP and UI E2E session note (`wiki/notes/vexlum-mcp-and-ui-e2e-2026-11-03.md`, revision `4f4efbe6`) into 29 candidate claims under `Vexlum MCP entry point` and `Vexlum UI E2E suite`; PR #784 and #768 were open at compile time. Validation found zero errors; rendering completed for 149 pages.

## 2026-10

- 2026-10-18: ingested — Antigravity (37 articles), Codex (95 articles), Claude Code (528 articles), and deep-research-report (2).md; backed up .llmwiki/wiki.db and objects/ to the off-repo backup root ($LLMWIKI_DB_BACKUP_ROOT)/2026-10-18_014459/.
- 2026-10-10: ingested — 80 sanitized historical session notes; complete originals privately archived with SHA-256 receipts; immutable revisions verified; validate/render completed. Private indexes are kept with the ignored source notes.
- 2026-10-05: ingested — `/consume` markdown from the user and secondary Downloads folders (13 files, reused revisions, SHA-256 verified cleanup); backed up `.llmwiki/wiki.db` to `the off-repo backup root ($LLMWIKI_DB_BACKUP_ROOT)/2026-10-05_193357/`.

## 2026-09

- 2026-09-27: created — comprehensive OKF bundle `docs/ecosystems/image-scoring/` (13 pages: canonical sources, products, hub, MCP/Jev, operations, infrastructure); `scripts/ingest_image_scoring_ecosystem.py`; hub `image-scoring/scripts/llmwiki-sync-ecosystem.ps1`; added `<projects-root>/image-scoring` to `.llmwiki` allowed_roots.
- 2026-09-24: ingested — `/consume` batch from Downloads (53 files scanned, 49 ingested, 42 candidate claims compiled, 115 pages rendered); 4 encrypted personal PDFs skipped; validated store clean; Downloads not cleaned up.
- 2026-09-24: maintained — `/consume --cleanup` on Downloads: SHA-256 verified and removed 49 ingested files from disk; 4 encrypted PDFs left in Downloads.
- 2026-09-21: reorganized — private knowledge remote [synthet/my-docs](https://github.com/synthet/my-docs) is now checked out as `wiki/` (no nested `my-docs/` folder); parent gitignores `wiki/`; public `docs/private-docs.md` updated with clone instructions.
- 2026-09-20: maintained — docs INDEX/README already pointed at `private-docs.md`; fixed `WIKI_SCHEMA.md` folder taxonomy to match this checkout (cleared OKF broken-folder warnings); indexed `wiki/notes/README.md`; added `/wiki-maintain` and enriched `llm-wiki` skill with post-ingest evidence/locator and candidate-retract guardrails.
- 2026-09-20: ingested — photo burst eye-sharpness culling notes (`wiki/notes/photo-burst-eye-sharpness-culling-2026-09-20.md`); compiled 32 candidate claims into entities `Vexlum image scoring database`, `Vexlum image quality models`, `Nikon NEF embedded preview extraction`, `Photo burst eye-sharpness culling`, and `OpenCV sharpness measurement pitfalls`; validated and rendered with `--include-unreviewed`. Three claims still carry loosely-bounded evidence quotes and need retract-and-recompile by a reviewer.
- 2026-09-19: reorganized — moved workstation-wiki-storage.md, workstation-rollout.md, and install_llmwiki_workstation.py into private nested `my-docs/` (`synthet/my-docs`); added public private-docs.md pointer; gitignore `my-docs/`.
- 2026-09-19: created — workstation-wiki-storage.md capturing shared-root vs per-project storage (later moved to private my-docs).
- 2026-09-18: ingested — Ghidra Windows build notes plus local `README.md` / `application.properties`; added `D:/Projects/ghidra` to allowed_roots; compiled 8 candidate claims into entities `Ghidra` and `Ghidra workstation build`; validated and rendered with `--include-unreviewed`.
- 2026-09-15: created — workstation-rollout.md recording the LLM Wiki MCP/skill audit across D:\Projects; fixed .mcp.json `${workspaceFolder}` breakage and reconciled mcp-and-editors.md.

## 2026-07

- 2026-07-14: updated — regenerated agent-asset-inventory after skill consolidation (removed diagnosing-bugs/tdd duplicates; added karpathy-guidelines).

## 2026-06

- 2026-06-16: created — initial framework docs (README, INDEX, CANONICAL_SOURCES, OKF_ADOPTION, WIKI_SCHEMA, ai-workflow, security, project).
