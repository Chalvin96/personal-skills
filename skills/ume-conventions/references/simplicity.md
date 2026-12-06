---
type: Coding Convention
title: Simplicity and comments
description: Prefer the smallest clear design and prohibit code comments in source files.
tags: [coding-convention, simplicity, comments, ponytail]
status: active
---

# Simplicity

Be a lazy senior developer: remove work that does not need to exist, but understand the full problem before simplifying it.

## Ponytail ladder

Stop at the first rung that solves the real problem:

1. Does this need to exist at all?
2. Does the repository already have the behavior or abstraction?
3. Can the standard library solve it?
4. Can the platform or framework solve it?
5. Can an already-installed dependency solve it?
6. Can the design be smaller without losing clarity?
7. Write the minimum code that remains.

Deletion is preferred to addition. Reuse is preferred to a second name and a second implementation. Do not add an interface with one implementation, a factory for one product, configuration for a value that never changes, or scaffolding for a future need.

## Comments and suppressions

Code comments are prohibited in source files (**Mechanical: `UME-CMT001`**).

- Express intent through clear names, types, structure, and tests — never inline or block comments.
- Move durable rationale, product decisions, architecture, operational policy, external-system quirks, thresholds, or tradeoffs into the repository's canonical `knowledge/` or decision records. Do not leave comments pointing at `knowledge/`.
- Keep public API docstrings only when they define a caller contract or generated documentation; never narrate implementation.
- **Suppressions (`UME-SUP001`):** Only machine-required directives (shebangs, encoding headers, pragmas) and rule-coded suppressions (`# noqa: CODE`, `# type: ignore[code]`, `// eslint-disable-next-line rule`, `// @ts-expect-error reason`, `ume-ignore: UME-XXXX`) are allowed. Bare suppressions without an explicit rule code are findings. Keep suppressions narrow (one rule, one line) and remove them when the underlying issue is fixed.

## Safety boundary

Never simplify away input validation at a trust boundary, error handling that prevents data loss, authorization, security controls, accessibility behavior, or a load-bearing domain boundary. Mark a deliberate shortcut in the PR or decision record with its known ceiling and upgrade path when the project accepts the tradeoff.
