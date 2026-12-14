---
name: ume-design
description: Route repository design work to Ume's self-hosted Penpot — workspace placement, connection preflight, and handoff to penpot-* skills. Use before any penpot-* skill runs or when designing screens in Penpot.
---

# Ume Design

`<skill>` below is the directory holding this file. This skill says where a design lives in Ume's Penpot and how to connect, then hands off to `penpot-*` skills.

## Environment setup

Read hosts, URLs, and credential paths from the environment (exported in `~/.bashrc` or `~/.zshrc`; `preflight.sh` loads missing `PENPOT_*` lines safely without `eval`):

| Variable | Meaning |
| --- | --- |
| `PENPOT_URL` | Penpot UI base URL |
| `PENPOT_AGENT_ENV` | Path to agent credentials file (`PENPOT_EMAIL`, `PENPOT_PASSWORD`) |
| `PENPOT_FLYT_FILE` | Workspace URL of Flyt's Design System file |
| `PENPOT_MCP_URL` (optional) | Override MCP URL (defaults to `PENPOT_MCP_CONFIG` or the `penpot` entry across standard MCP client configs: `~/.claude.json`, `~/.codex/config.toml`, `~/.gemini/config/mcp_config.json`, `${XDG_CONFIG_HOME:-~/.config}/opencode/opencode.json`, `~/.cursor/mcp.json`) |
| `PENPOT_FILE_TITLE` (optional) | Expected page title prefix for keepalive health check |

Once per machine, install Playwright in the script folder: `npm ci --prefix <skill>/scripts`. Keepalive pid and log live in `${XDG_STATE_HOME:-$HOME/.local/state}/penpot-bot/`. Never print, log, commit, or screenshot credentials or MCP tokens.

## Where the design goes

| Repo / Scope | Team | File | Pages |
| --- | --- | --- | --- |
| Shared design system (`packages/ui`) | Flyt | `Design System` (published shared library) | `Foundations` (tokens), `Components` |
| `flyt-dev` / `norsk` (Flyt app & extension) | Flyt | `Flyt Screens` (linked to `Design System`) | `Flyt · Home`, `Flyt · Lessons`, `Flyt · Practice`, `Flyt · Reading`, `Flyt · Search`, `Flyt · Ask Flyt`, `Flyt · Account`, `Flyt · Extension` |
| `norsk-lesson-factory` (Workbench) | Flyt | `Workbench Screens` (linked to `Design System`) | `Workbench · Curriculum`, `Workbench · Lesson`, `Workbench · Lesson dialogs`, `Workbench · Settings & system` |

- Penpot 2.19+ syncs design tokens live through shared libraries (`Design System` → **Set as Tokens Source**). Other repos create their own screen file in the Flyt team, link `Design System`, and set it as the Tokens Source. Add a row above once a repo has a home.

## How to connect

The MCP acts on whichever file is open and focused in the connected browser tab.

1. **Agent keepalive (default for Flyt):** Run `<skill>/scripts/preflight.sh` before Penpot work or delegating Penpot work. It probes `execute_code` over MCP and restarts `keepalive.mjs` if the plugin disconnected. Ask before repointing it from `$PENPOT_FLYT_FILE`.
2. **Human tab (any other file):** Open the file in a browser, choose File → MCP Server → Connect, and keep that tab visible.

Always start with `high_level_overview` and confirm the open file's name before writing.

## Hand off

1. Read and follow `~/.penpot-ai-kit/AGENTS.md`.
2. Use `penpot-router` to pick one `penpot-*` skill (`penpot-build-from-code` or `penpot-build-screen`).
3. For Flyt designs, `norsk` frontend CSS custom properties are the token source of truth; snap values to the nearest existing token.
4. Consult [Penpot 2.15 traps](references/penpot-2-15-traps.md) before writing shapes, text, shadows, or variants.
