---
type: Guide
title: Optional search MCP servers
description: Opt-in setup for the fff file-search and Graphify knowledge-graph MCP servers.
resource: optional-search-mcp.md
tags: [docs, mcp, search]
timestamp: 2026-12-18T00:00:00Z
okf_version: 0.1
---

# Optional search MCP servers

Nothing in this repository needs these servers.

## fff file-search MCP

[fff](https://github.com/dmtrKovalenko/fff) provides fast indexed repo search via MCP (`ffgrep`, `fffind`, `fff-multi-grep`). **Opt-in** — clones work without it.

1. Install `fff-mcp` from fff releases (Windows: `%LOCALAPPDATA%\fff-mcp\bin\fff-mcp.exe`; add to PATH).
2. Copy the `fff-mcp` entry from [`.cursor/mcp.example.json`](../.cursor/mcp.example.json) `_examples` into gitignored `.cursor/mcp.json`, or register at user level as `fff`.
3. Rename server key to `llmwiki-fff` in bootstrapped projects if desired.
4. Reload MCP in Cursor (Settings → MCP, or restart IDE).
5. Agents: prefer fff for repeated repo-wide search when connected; one-off probes may still use `rg`/`fd` (see `search-tool-selection` skill).

## Graphify knowledge-graph MCP

[Graphify](https://github.com/Graphify-Labs/graphify) turns a repo into a queryable local knowledge graph (`graphify-out/`). **Opt-in** — clones work without it. PyPI package is `graphifyy`; CLI is `graphify`.

1. `uv tool install graphifyy` (for MCP: `uv tool install "graphifyy[mcp]"`).
2. Build a graph in the project: `graphify .` (writes `graphify-out/`, gitignored in this scaffold).
3. Copy `_examples.proj-ro-graphify` from [`.cursor/mcp.example.json`](../.cursor/mcp.example.json) / [`.mcp.json`](../.mcp.json) into gitignored `.cursor/mcp.json` (or Claude `.mcp.json` `mcpServers`).
4. Reload MCP in Cursor (Settings → MCP, or restart IDE).
5. Agents: prefer Graphify for architecture / path / community questions when connected; keep text search on rg/fff (see `graphify-knowledge-graph` skill).
6. **Do not** run bare `graphify cursor install` or `graphify install --project` here — those fight `.claude/` → sync SoT. Prefer this docs + MCP path, or a user-global install outside the repo.
