---
type: Guide
title: MCP and Editor Setup
description: Stdio MCP setup for Claude Code, Cursor, Codex, and thin Gemini CLI compatibility.
resource: mcp-and-editors.md
tags: [docs, mcp, claude, cursor, codex, gemini]
timestamp: 2026-09-07T00:00:00Z
okf_version: 0.1
---

# MCP and editor setup

Install the project first (`pip install -e .` or `uv sync`). Verify with:

```bash
llmwiki mcp --root /absolute/path/to/wiki
```

The default server is read/search oriented. Add `--allow-writes` only for ingestion, compilation,
refresh, rendering, migration, or cache operations. Add `--allow-review` separately for review
state changes. Do not store credentials in project MCP files.

## Checkout-based

| Editor | Config | Agent skill / commands |
|--------|--------|-------------------------|
| Claude Code | `.mcp.json` + enable `llmwiki-ro-dev` locally | `wiki-operations` skill; `/wiki-*` commands |
| Cursor | `.cursor/mcp.example.json` → `.cursor/mcp.json` | Generated mirror of Claude skills/commands |
| Codex | `.codex/config.toml` after trust | `.agents/skills/wiki-operations/` |
| Gemini CLI | User MCP + `.gemini/commands/wiki/*.toml` | `GEMINI.md`; same `llmwiki` CLI |

Claude Code uses `.mcp.json`; Cursor copies `.cursor/mcp.example.json` to its ignored
`.cursor/mcp.json`; Codex reads `.codex/config.toml` after trust. These project entries invoke
`scripts/run_llmwiki_mcp.py`, whose location determines the repository root, so the server does not
depend on the integration client's working directory. `.mcp.json` uses paths relative to the checkout
root, which Claude Code resolves because it launches stdio servers with the working directory set to
the project root; Claude Code does **not** expand `${workspaceFolder}`. Cursor does expand it, so
`.cursor/mcp.example.json` keeps it. In any other client that does not expand it, substitute an
absolute checkout path.

These project files name the server `llmwiki-ro-dev`. The usual user-level entry is `llmwiki-ro-core`. With one name for both,
Codex rejects a `url` and a `command` together, and Claude Code uses the project entry.

Windows installed-command example:

```json
{"command":"llmwiki.exe","args":["--root","D:\\Knowledge\\wiki","mcp"]}
```

Unix installed-command example:

```json
{"command":"llmwiki","args":["--root","/srv/knowledge/wiki","mcp"]}
```

For a write-capable server add `--allow-writes`; for a review-only server add `--allow-review`.
Prefer separate named entries so authority is visible.

Every tool answers with `{ok: true, result}` or `{ok: false, error: {code, message, ...}}`. A failed call also has
`isError: true` in the MCP result.

## HTTP mode

By default each client starts its own server over stdio. With `LLMWIKI_MCP_TRANSPORT=http` the same command
serves any number of clients on this machine with one process. It is meant for a local gateway that starts it.

| Variable | Meaning |
|----------|---------|
| `LLMWIKI_MCP_TRANSPORT` | `stdio` (default) or `http` |
| `LLMWIKI_MCP_PORT` | Port on `127.0.0.1`; required |
| `LLMWIKI_MCP_TOKEN` | Bearer that every request must carry; required |
| `LLMWIKI_MCP_HOST` | Optional; only `127.0.0.1` is accepted |

- The variables must be in the environment of the process. The wiki's `.env` file cannot set them.
- The MCP path is `/mcp`. `/healthCheck` answers `ok` without a bearer.
- A request with a foreign `Host` or `Origin` or a wrong bearer is refused before its body is read.
- An `Origin` must be `http://127.0.0.1:<port>` or `http://localhost:<port>`, with any port. This is stricter than a
  gateway that also lets `https`, `[::1]` or an origin without a port through: such a request gets 403 here. A client
  that is not a web page sends no `Origin`.
- With `retrieval.semantic: typesafe`, `search` and `ask` read `.env` again, so a new or deleted API key counts without
  a restart. A value from the environment of the process always wins. While the file cannot be read, its last values stay
  in use.
- There are no sessions and no event stream. The tools and the `--allow-*` flags are the same as over stdio.
- After a stop signal, open requests get 2 seconds, and the process ends after 4 seconds at the latest.

`mcp-gateway.json` in the root of the repository tells such a gateway how to start this server. It expects the package in
`.venv` and uses the checkout as the wiki root. For an install elsewhere or another root, give the gateway your own start
command.

`llmwiki --version` prints the installed version.

## Gemini compatibility

`GEMINI.md` and `.gemini/commands/wiki/*.toml` are thin, manually owned adapters. They call the same
`llmwiki` CLI and do not define another store, schema, or workflow. Claude assets under `.claude/`
are canonical for the framework; Cursor/Codex mirrors are regenerated, while Gemini files are
covered by a contract test.

