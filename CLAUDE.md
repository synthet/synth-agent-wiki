# LLM Wiki

Local-first, evidence-bound LLM Wiki knowledge compiler with CLI and MCP interfaces.

@AGENTS.md

## Claude Code only

- Put shared instructions in `AGENTS.md`, which Codex and other agents also read. Keep this file for
  Claude-specific lines.
- `.claude/rules/*.md` load by themselves. Give a rule `paths:` when it concerns only some files.
