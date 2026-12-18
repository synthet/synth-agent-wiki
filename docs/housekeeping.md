---
type: Guide
title: Housekeeping commands
description: How `llmwiki housekeep` archives stale transcripts and reports secrets or machine-local data in project folders.
resource: housekeeping.md
tags: [docs, housekeeping, cli]
timestamp: 2026-12-18T00:00:00Z
okf_version: 0.1
---

# Housekeeping commands

## Stale session transcripts

`llmwiki housekeep transcripts` implements the shared housekeeping protocol
(synth-agent-framework `docs/housekeeping-protocol.md`). Keep plans and staging dirs in a scratch folder.

```bash
llmwiki housekeep transcripts scan --scan-root <projects-root> --out <scratch>/plan.json   # read-only, bounded
llmwiki housekeep transcripts describe --plan <scratch>/plan.json --swarm <synthet-agent-swarm>/agent-orchestrator/dist/index.js
llmwiki housekeep transcripts jev --plan <scratch>/plan.json      # payload for one jev_system_one batch
llmwiki housekeep transcripts decide --plan <scratch>/plan.json --answers <scratch>/answers.json
llmwiki housekeep transcripts apply --plan <scratch>/plan.json [--apply] [--compile]
llmwiki housekeep transcripts verify|restore --manifest <manifest>
llmwiki housekeep transcripts purge --manifest <manifest> --approve T0003 --approval-note "<owner's words>" [--apply]
```

- Everything sent to the describe agent, written to the plan, the Jev payload or a note is redacted (credentials, key
  blocks, env-style assignments, high-entropy tokens, home path, local user/host/git identity, emails, private IPs)
  and re-checked; a residual hit holds the item. Add private identifiers through `HK_REDACT_TERMS=a,b`.
- Notes go to the git-ignored `wiki/notes/_local/session-archives/<project>/` with a stable source id; originals
  move to `<scan-root>/_backup/housekeeping-<date>/transcripts/`. Git-tracked or younger-than-7-day exports are held.
- Full-transcript notes (`scan --allow-full`) and claim compilation (`apply --compile`) are opt-in: ingested claim
  text can reach the TypeSafe reranker at query time. Permanent deletion is only `purge` with approved ids.
- Exit codes inside `housekeep`: 0 ok, 1 some items failed, 2 bad input, 3 missing prerequisite (no swarm).

## Secrets and machine-local data in project folders

```bash
llmwiki housekeep sanitize scan --scan-root <projects-root> --out <scratch>/plan.json [--owner login] [--allow-full]
llmwiki housekeep sanitize describe|jev|decide|apply|verify|restore|purge ...   # same steps as transcripts
```

- Scans the user's own primary checkouts (not upstream clones, forks, linked worktrees or junction aliases):
  tracked files with credentials or secret assignments (`tracked_secret`) or this machine's home path, user or host
  name, or private IPs (`tracked_local`); untracked, not-ignored secret-named files (`untracked_secret_file`); and
  untracked notes older than 30 days outside tool folders (`loose_note`). Transcripts are left to `transcripts`.
- Tracked findings are reported by type and line only and never reach the describe agent or Jev. `apply
  --write-redacted` writes a copy with the flagged lines redacted to the backup folder; the repo is never edited and
  no diff carrying the original values is written. Rotate any credential it reports.
- Loose notes: Jev chooses `wiki` (summary note under `wiki/notes/_local/audit/`), `wiki_full` (with `--allow-full`),
  `keep` or `discard` (quarantine). Secret-named files: `exclude` adds an anchored line to `.git/info/exclude`.
