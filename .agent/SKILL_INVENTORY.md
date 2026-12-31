# Skill inventory — LLM Wiki

**Last reviewed:** 2026-10-17. Companion to [SKILL_CHANGE_AST10_REVIEW.md](SKILL_CHANGE_AST10_REVIEW.md)
and [SKILL_COMPILATION.md](SKILL_COMPILATION.md).
Update this file (new row or **Last reviewed** date) in the same PR as any skill change.

Risk tiers: **L1** = advisory/read-mostly (writes limited to docs/reports); **L2** = can run
commands or edit code/config as part of its procedure.

## Skills (`.claude/skills/`)

### SDLC and governance

| Skill | Purpose | Risk | Last reviewed |
|-------|---------|------|---------------|
| archive-session-transcripts | Session export conversion, sanitized Jev MCP decisions, verified local wiki ingestion and guarded export removal | L2 | 2026-10-10 |
| agent-memory | Log sessions, dream consolidation, promote memory, load context (bootloader over `scripts/agent-memory/`) | L2 | 2026-07-19 |
| autonomous-run-contract | Metric, full-route budget, subgoal deduplication, shared evidence, and stop conditions before an unattended or fanned-out run | L1 | 2026-09-27 |
| backlog-queue | Provider-oriented backlog queue; local markdown, GitHub Issues, optional GitHub Projects | L2 | 2026-07-01 |
| commit-conventions | Conventional Commits and PR title wording | L1 | 2026-07-01 |
| commit-and-push | Stage, commit, and push with git safety rules; pairs with release-bump (**compiled harness**) | L2 | 2026-07-19 |
| critical-commit-audit | Deep post-commit hunt for high-severity bugs | L2 | 2026-07-01 |
| eval | Capture task quality signals to agent memory (**compiled harness**) | L2 | 2026-07-21 |
| karpathy-guidelines | Deliberate coding checklist: assumptions, simplicity, surgical diffs, verifiable goals | L2 | 2026-07-14 |
| jev-mcp | Typed semantic judgments and coding-agent context/routing design; paid calls export data and require scoped authorization | L2 | 2026-09-27 |
| lesson-to-skill | Turn session corrections, mistakes, and repetitions into enriched or new agent assets | L2 | 2026-07-25 |
| mcp-server-design | Design MCP servers with safe transport, discoverable tools, pagination, and validation | L1 | 2026-07-14 |
| llm-wiki | Evidence-bound ingestion, search, compilation, review, freshness, validation, rendering, and post-ingest docs/index/log maintenance | L2 | 2026-10-17 |
| consume | Batch dry-run/ingest from Downloads via `/consume` and `scripts/wiki_ingest_pipeline.py`; ends cleanup runs with a `wiki-db-backup` snapshot | L2 | 2026-12-31 |
| wiki-db-backup | On-demand `.llmwiki/wiki.db` snapshot to Drive or `LLMWIKI_DB_BACKUP_ROOT` (**compiled harness**) | L2 | 2026-10-05 |
| release-bump | Semver bump, changelog promotion, release commit prep (**compiled harness**) | L2 | 2026-07-19 |
| security-review | Lightweight pre-merge security sanity check | L1 | 2026-07-01 |
| skill-authoring | Create and improve first-party skills with progressive disclosure and eval guidance | L2 | 2026-07-14 |
| subagent-review | Review-only external CLI orchestration via MCP | L1 | 2026-07-01 |
| systematic-debugging | Evidence-first root-cause debugging with reproduce/minimise/hypothesis/regression loop | L2 | 2026-07-14 |
| test-driven-development | Red-green-refactor workflow for behavior changes with practical test seams | L2 | 2026-07-14 |
| rust-testing | Cargo/nextest unit tests beside modules | L2 | 2026-08-14 |
| threat-modeling-agentic-tools | Threat-model MCP/tool abuse and injection | L1 | 2026-07-01 |
| validate-implementation | Per-AC Verified/Failed/Unknown verdicts with evidence (**compiled harness**) | L2 | 2026-07-19 |
| verification-before-completion | Evidence-backed completion claims with fresh command proof (**compiled harness**) | L1 | 2026-07-19 |

### CLI tooling ([cli-tools-skills-spec.md](cli-tools-skills-spec.md))

| Skill | Purpose | Risk | Last reviewed |
|-------|---------|------|---------------|
| search-tool-selection | Choose fd vs rg vs ast-grep vs fff MCP vs Graphify vs IDE search (**compiled harness**) | L1 | 2026-07-21 |
| safe-command-patterns | Bounded output, inspect-before-edit, confirmation gates | L1 | 2026-07-03 |
| search-and-navigation | Bounded search, query-specific context selection, and retrieval reuse with source revisions | L1 | 2026-09-27 |
| git-and-diff-workflows | git, gh, bounded diffs | L1 | 2026-07-03 |
| cli-tools-overview | Router for CLI skills + shared references (install-tiers, agent-environment) | L1 | 2026-07-04 |
| task-env-package-tools | Task runners, sync/frontmatter/pytest gates (**compiled harness**) | L1 | 2026-07-21 |
| structural-code-search | ast-grep, semgrep, ctags | L1 | 2026-07-03 |
| data-config-tools | jq, yq, curl, sqlite | L1 | 2026-07-03 |
| install-checklist | Human workstation provisioning (not agent-automated) | L2 | 2026-07-03 |
| lint-format-security | ruff, eslint, clippy, trivy, shellcheck (**compiled harness**) | L2 | 2026-08-14 |
| mcp-code-intelligence | MCP tiers; fff, Graphify, Serena, Zoekt, embeddings | L2 | 2026-07-21 |
| graphify-knowledge-graph | Query/refresh Graphify MCP or CLI for architecture paths and communities | L2 | 2026-07-21 |
| windows-agent-tooling | Native Windows agent workflows and sandbox execution rules | L2 | 2026-10-17 |
| export-chat | Render Cursor or Antigravity agent transcript to Markdown or clipboard | L1 | 2026-10-17 |
| wsl2-agent-tooling | WSL2 build/test/MCP workflows | L2 | 2026-07-03 |

## Subagents (`.claude/agents/`)

| Agent | Purpose | Risk | Last reviewed |
|-------|---------|------|---------------|
| critical-commit-audit | High-severity post-commit bug hunt with minimal fixes | L2 | 2026-07-01 |
| external-cli-reviewer | Coordinate review-only Codex + Gemini panel | L1 | 2026-07-01 |
| external-codex-review | Codex-only external review | L1 | 2026-07-01 |
| external-gemini-review | Gemini-only external review | L1 | 2026-07-01 |
| pr-ready-hygiene | Definition-of-done checks and paste-ready PR text | L2 | 2026-07-01 |

Commands (`.claude/commands/`) and rules (`.claude/rules/`) are catalogued in
[AGENT_INFRA_INVENTORY.md](AGENT_INFRA_INVENTORY.md); they follow the same review process.

## Frontmatter invariants (CI-enforced)

`scripts/ci/check_agent_frontmatter.py` enforces these on every PR:

- **Skills:** YAML frontmatter required; `name` is the **first** key and matches the directory
  name; `description` is non-empty; skill names are unique across the tree.
- **Agents:** frontmatter required; `name` matches the file stem; `description` non-empty; names unique.
- **Commands:** YAML frontmatter required and H1 heading of the form `# /<file-stem> …`.
- **Rules:** frontmatter required with non-empty `description`.
- **Commands, skills, and agents:** frontmatter must include the metadata contract fields below
  wherever the field applies to the asset:
  - `capability` — short user-facing statement of what the asset enables.
  - `side_effect_level` — one of `read_only`, `local_write`, `remote_write`,
    `external_export`. Use `external_export` when repository context or task data leaves the
    local workspace, and `remote_write` for GitHub PR/issue/project mutations.
  - `approval_required` — boolean `true` or `false`. Use `true` for high-risk external export
    assets and remote mutations that require explicit human approval.
  - `requires_tools` — compact scalar summary of required CLIs, MCP tools, or platform APIs.
  - `output_schema` — compact scalar summary of the expected response/report shape.
  - `risk_class` — one of `low`, `medium`, `high`.
- **High-risk external review assets:** `risk_class: high` external Codex/Gemini/subagent review
  assets must also set `side_effect_level: external_export` and `approval_required: true`.
- **PR/issue/project mutation commands:** commands that mutate GitHub PRs, issues, or Project
  boards must set `side_effect_level: remote_write`.
- **Model pins:** if a command/skill/agent frontmatter sets `model`, the value must be a bare tier
  alias (`opus`, `sonnet`, `haiku`, `fable`) — never a pinned version ID or a `[1m]`-suffixed ID.
  Aliases resolve at dispatch so one definition follows the asset across model generations and
  providers; a pinned ID silently keeps pointing at its generation after a switch, and a suffixed ID
  cannot be inherited by subagents. Only enforced when a `model` key is present.
- **All files:** plain scalar frontmatter keys only — no exotic YAML tags (`!!`).

Use `python scripts/migrate_agent_frontmatter.py` to populate missing command, skill, and agent
metadata defaults before hand-tuning values. Use `--check` in CI or review workflows to report
assets that still need migration without rewriting files.

Violations fail CI; fix the asset rather than the checker. If the contract itself must change,
update the checker, this file, and [SKILL_CHANGE_AST10_REVIEW.md](SKILL_CHANGE_AST10_REVIEW.md)
in the same PR.

CLI skill structure is additionally checked by `scripts/validate_cli_skills.py`.
