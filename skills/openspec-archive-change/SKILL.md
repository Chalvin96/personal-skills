---
name: openspec-archive-change
description: Archive a completed OpenSpec change after distilling verified behavior into canonical repository knowledge. Retains dated process evidence without copying delta specs into openspec/specs/.
disable-model-invocation: true
---

# OpenSpec Archive Change

Archive a completed OpenSpec change after durable behavior is consolidated into canonical repository knowledge. If the work is in a registered OpenSpec store, run `openspec store list --json`, pick the store, and pass `--store <id>` on every OpenSpec command; otherwise use the nearest local `openspec/` root.

## Steps

1. **Select the change.** If no name was given, run `openspec list --json` and ask the user to choose (never auto-select).
2. **Validate completion and traceability.**
   - Run `openspec status --change "<name>" --json`.
   - For `wayfinder-driven`, run `wayfinder-validate <change-dir>`. **Hard refuse** archive if a blocking ticket is unresolved or unintegrated, a cycle is incomplete, or traceability fails.
   - For non-`wayfinder-driven` schemas, warn and ask confirmation if optional artifacts or tasks remain incomplete.
3. **Run the knowledge gate.**
   - Follow [openspec-to-knowledge](../openspec-to-knowledge/SKILL.md) to distill every durable behavior and rationale into the repository's canonical knowledge system and pass its validator.
   - **Hard refuse** archive while durable behavior is missing from canonical knowledge or validation fails (if the repository has no canonical knowledge system, state that explicitly and confirm with the user before archiving).
4. **Archive without syncing `openspec/specs/`.**
   - Run `openspec archive "<name>" --skip-specs` to keep the dated directory under `openspec/changes/archive/` as process evidence.
   - Remove any matching capability directory under `openspec/specs/` once its full current behavior lives in canonical knowledge, then revalidate OpenSpec and knowledge.
5. **Report summary:** change name, schema, dated archive path, updated knowledge concepts, removed `openspec/specs/` entries, and any confirmed warnings.

## Guardrails

- Never sync completed change specs into `openspec/specs/`; canonical knowledge is the sole current-state truth.
- Hard gates (unresolved Wayfinder blockers, invalid traceability, failing knowledge/OpenSpec validation) cannot be bypassed as warnings.
