# Visual Companion Guide

Browser companion for visual UI decisions (mockups, layouts, diagrams, side-by-side comparisons). Use the terminal for text/tabular questions (requirements, scope, API/data modeling, tradeoffs).

## Design-system contract

Read the target repo's canonical design-system knowledge first and verify it against its token files and UI components (if the repository has no design system, state that before showing a wireframe). Write a disposable `screen_dir/design-system.css` adapter (never committed) using those tokens and patterns; bundled frame styles (`scripts/frame-template.html`) are fallback only.

## Session lifecycle

Run `<skill>/scripts/start-server.sh --project-dir <repo> --open` (add `--foreground` on environments that reap detached processes; for remote access, prefer SSH port forwarding or a TLS reverse proxy over `--host 0.0.0.0 --allow-insecure-remote --url-host <host>`; see `start-server.sh` for all flags).

1. Save `url`, `screen_dir`, and `state_dir` from stdout JSON (or `$STATE_DIR/server-info`). Always share the **complete** `url` including `?key=…`.
2. Before pushing each screen, confirm `$STATE_DIR/server-info` exists and `$STATE_DIR/server-stopped` does not; if stopped, restart with the same `--project-dir` to reuse the port.
3. Write **content fragments** (no `<html>`/`<script>`, auto-wrapped by `frame-template.html` unless starting with `<!DOCTYPE`/`<html`) to a **new** semantic filename (`layout.html`, `layout-v2.html`) via file tool (never heredoc). Check `scripts/frame-template.html` for helper classes (`.options`, `.cards`, `.mockup`, `.split`, `.pros-cons`, `data-choice`, `data-multiselect`, `onclick="toggleSelect(this)"`).
4. Share the URL, summarize what is on screen, and wait for terminal feedback.
5. On the next turn, read `$STATE_DIR/events` (JSONL click/choice events, cleared on each new screen) alongside the user's terminal reply.
6. When returning to terminal-only questions, push a minimal waiting fragment (`waiting.html`) so stale choices are cleared.
7. Stop with `<skill>/scripts/stop-server.sh <session-dir>` when done (add `.agent-skills/` to `.gitignore`).
