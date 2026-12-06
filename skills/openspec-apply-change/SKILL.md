---
name: openspec-apply-change
description: Implement tasks or Wayfinder cycles from an OpenSpec change. Requires the OpenSpec CLI. Use when explicitly executing an OpenSpec change.
disable-model-invocation: true
---

# OpenSpec Apply Change

Implement tasks from an OpenSpec change. If the work is in a registered OpenSpec store, run `openspec store list --json`, pick the store, and pass `--store <id>` on every OpenSpec command; otherwise use the nearest local `openspec/` root.

## Steps

1. **Select the change.** Use the given change name, infer from context, or auto-select if only one active change exists; otherwise run `openspec list --json` and ask. Announce `Using change: <name>`.
2. **Inspect schema and apply instructions.**
   ```bash
   openspec status --change "<name>" --json
   openspec instructions apply --change "<name>" --json
   ```
   - `state: "blocked"`: show missing artifacts and point to `writing-plans`.
   - `state: "all_done"`: report completion and point to `openspec-to-knowledge` / `openspec-archive-change`.
3. **Read context files.** Read every file in `contextFiles`.
   - For `wayfinder-driven`: first run `wayfinder-validate <change-dir>`. Read `tasks.md`, select the first incomplete dependency-ready cycle, then read `proposal.md`, `specs/`, `trd.md`, that cycle's `tasks/C-*.md`, and cited local tickets/artifacts. Implement **one cycle per invocation** unless the user explicitly asks to continue.
4. **Run the build loop.** Work the whole change on one branch and worktree per [ume-implement](../ume-implement/SKILL.md) Start rules. For each pending unit (for `wayfinder-driven`, the single selected cycle):
   - **Delegate** the unit to the delegate named by the user's rules with its scope, success criteria, and spec proof scenario.
   - **Check & review:** run `mechanical_check.py` on the changed lines (`ume-conventions`), then run [ume-review](../ume-review/SKILL.md); return defects to the delegate.
   - **Verify** the scenario on the surface named by the spec (comparing UI against the linked Penpot board via `visual-proof` + `ume-ui-review` when UI changed) and clear the [proof gate](../ume-implement/references/proof-gate.md); its visual proof covers what this unit changed (headless output for a backend-only unit).
   - **Commit** the unit, then mark its checkbox `- [x]` in `tasks.md`.
   - For `wayfinder-driven`, **stop after that one cycle**; for task-level schemas, continue until done or blocked.
5. **Pause on gaps or blockers:**
   - Unclear task or error → report and wait for guidance.
   - Design issue discovered: for `wayfinder-driven`, stop, create/reopen a local ticket (`wayfinder`), integrate into `trd.md`, and revalidate; for other schemas, return to `grill-me`.
6. **Report status:** completed units, overall `N/M` progress, raw check results, and next step (`openspec-to-knowledge` + `openspec-archive-change` when all done).

## Guardrails

- Read `contextFiles` from CLI output; never assume file names.
- Update a checkbox in `tasks.md` only after the unit's checks pass and it is committed.
- Never silently skip a failing verification or mechanical check.
