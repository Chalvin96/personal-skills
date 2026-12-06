---
name: grill-me
description: Resolve open product, architecture, or UI decisions for an OpenSpec change, Wayfinder ticket, or triage agent brief using the grilling interview engine and Penpot or visual-companion support. Use for OpenSpec/Wayfinder decision sessions (for standalone general grilling, use grilling).
---

# OpenSpec & Wayfinder Grill

`<skill>` below is the directory holding this file.

Resolve open decisions before implementation. Do not edit production code or canonical current-state knowledge while facts remain provisional.

Run the interview itself with `grilling` — the design tree, rounds, frontier, and question format come from there. This skill adds OpenSpec, Wayfinder, agent-brief, and UI-companion framing around it.

## Workflow

1. Read canonical knowledge and inspect code first. Finding facts is your job, never the user's: dispatch a read-only lookup (`ume-source-reader` if installed) rather than asking for discoverable facts.
2. Decide whether the work needs OpenSpec (**OpenSpec-sized** per `triage` step 4).
3. For OpenSpec work, locate an active change with `openspec list --json` (pass `--store <id>` if in a registered store). If creating a new change, wait until the goal is clear and use the canonical schema:
   ```bash
   openspec new change <name> --schema wayfinder-driven
   ```
4. Start the frontier at any empty agent-brief fields left by triage, and run rounds per `grilling`.
5. Once settled, write only `proposal.md` (via `openspec instructions proposal --change <name> --json`) with accepted decisions — leave behavioral specs, Wayfinder `tickets/`, `trd.md`, and `tasks/` for `writing-plans`.
6. End by naming the OpenSpec change and handing off to `writing-plans` to make it apply-ready.

When the work is **not** OpenSpec-sized, skip steps 3, 5, and 6: update the issue's agent brief, move it to `ready-for-agent`, and point to `ume-implement`.

## UI design

- **Repo listed in `ume-design`:** Design each materially visual decision as a Penpot board through `ume-design`, and link the board from the proposal/ticket and the issue's **Design** field.
- **Repo not listed in `ume-design`:** For UI decisions (mandatory for UI Wayfinder tickets), offer the browser visual companion in its own message before opening it:
  > This next decision may be clearer visually. I can show mockups, diagrams, or comparisons as we go. Want to use the visual companion?

  If accepted and the host supports a browser companion, read [visual-companion.md](visual-companion.md) and start `<skill>/scripts/start-server.sh --project-dir <repo> --open`. Always verify against the target project's design system, tokens, and existing components first. If declined, stay text-only and do not re-offer.

## Guardrails

- Record accepted decisions in the OpenSpec proposal/ticket or issue agent brief; update canonical knowledge only after implementation and verification.
- Keep rejected-change rationale only when it prevents the same design from being re-proposed later.
