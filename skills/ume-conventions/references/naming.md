---
type: Coding Convention
title: Naming and glossary
description: Use informative, stable names and one approved vocabulary across the codebase.
tags: [coding-convention, naming, glossary]
status: active
---

# Naming and Glossary

Use names that reduce the next reader's memory load for systems, modules, services, shared helpers, queues, and constants. Do not rename unrelated code or local loop variables for taste.

## Principles

1. Reuse an existing name when the concept already exists; use one term per concept.
2. Prefer descriptive, unabbreviated names (keep established domain abbreviations only when consistent across the repository).
3. Spend longer names on rare or distant concepts; short locals are fine when clear at the call site.
4. Make every ordinary callable begin (after any visibility marker like `_`) with a behavior verb from the table below. Avoid vague verbs (`handle_`, `process_`, `manage_`, `do_`) and noun-only function names (reserved for properties, fields, and externally constrained entry points).
5. Make failure behavior visible: `find_` for optional results (`None`), `_or_raise` when absence raises.

### Callable verbs

| Contract | Preferred verb | Caller-visible meaning |
| --- | --- | --- |
| Direct in-memory read | `get_` | Return an already-held or directly indexed value. |
| Optional lookup | `find_` | Search and return `None` when absent; use `_or_raise` when absence raises. |
| Traversal or aggregation | `collect_` | Gather existing values into a collection/summary without mutating inputs. |
| In-process derivation | `build_`, `parse_`, `render_`, `project_` | Return a value derived from supplied data. |
| Persistent or external read | `load_`, `fetch_` | Read from storage, file, database, or network. |
| Validation | `validate_`, `check_` | Check an invariant and return findings, a result, or raise. |
| Fill an existing target | `populate_` | Mutate an incomplete caller-owned target. |
| Change existing state | `update_`, `set_` | Modify an established object or state value. |
| Persistent or external write | `write_`, `save_`, `publish_` | Emit or persist data to an external sink. |

### Boolean callables

Every callable returning a boolean starts (after any `_`) with `is_` or `has_`, including async callables. Do not use `should_`, `can_`, `supports_`, or `needs_` (**Mechanical in Python: `UME-PY008`**). Externally constrained protocol/entry-point names are exceptions.

## Language rules

| Language | Convention |
| --- | --- |
| Python | `snake_case` values/functions (`UME-PY004`); `PascalCase` classes (`_PascalCase` allowed for file-local helpers); single-leading-underscore helpers are file-local (`UME-PY002`); `K_` + `UPPER_SNAKE_CASE` for module constants (`UME-PY006`, diff-aware ratchet). |
| TypeScript | `camelCase` values/functions (`UME-TS003`); `PascalCase` classes/components/types (`UME-TS004`); `UPPER_SNAKE_CASE` for true constants. |
| React | Component names are nouns; event props `on<Event>`; handlers `handle<Event>`. |
| Collections | Plural nouns for collections; `valuesByKey` / `values_by_key` for maps. |
| Ordering | Public functions/methods before private helpers (`UME-PY003`). |

## Glossary

Single source of truth for approved personal/domain terms (add rows only with explicit approval):

| Term | Meaning | Preferred form | Avoid | Scope | Status |
| --- | --- | --- | --- | --- | --- |
| ASD-STE100 | Simplified Technical English standard | `ASD-STE100` | `ASD STE`, `STE100` | Documentation and agent output | approved |
| knowledge | Durable repository context | `knowledge` | storing durable facts in comments | Repository documentation | approved |
