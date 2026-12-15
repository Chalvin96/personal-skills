---
name: ume-conventions
description: Route implementation and review work to Ume's canonical coding-convention references and mechanical checker for Python, FastAPI, Django, TypeScript, React, and CSS.
---

# Ume Conventions

Thin router to the canonical references under `references/`. Link to these files instead of copying their rules into other skills. Findings must cite changed code and either a concrete impact or a named rule.

Run [the mechanical checker](scripts/mechanical_check.py) and consult [mechanical.md](references/mechanical.md) on every implementation self-check and every code review before the model-based pass. Do not repeat confirmed mechanical findings in the model pass.

## Load the rules

Always read:

- [testing](references/testing.md)
- [simplicity](references/simplicity.md)
- [naming](references/naming.md)
- [security](references/security.md)

Read `testing.md` even when no test file changed to verify whether changed behavior has sufficient evidence.

By changed file type (matching package/repository evidence — never by filename alone):

- **Python:** [python](references/python.md), plus [FastAPI](references/fastapi.md) and/or [Django](references/django.md) where package evidence matches.
- **JavaScript / TypeScript:** [TypeScript](references/typescript.md), plus [React](references/react.md) where package/import evidence matches.
- **CSS:** [React design tokens](references/react.md#design-tokens) and `mechanical_check.py --list-allowances`.
- **Other file types:** apply the always-read set and state that the type-specific lane is not covered.

## Shared concerns

Match the behavior being changed and read only the named section (bounded read to the next equal-or-higher heading):

| Change kind | Section |
| --- | --- |
| Duplicate delivery, retries, or partial failure around external effects | [Work that can arrive twice or stop midway](references/reliability.md#work-that-can-arrive-twice-or-stop-midway) |
| Concurrent writers, per-caller resources merged into one, stale ORM objects, partial-field writes | [State written by more than one writer](references/reliability.md#state-written-by-more-than-one-writer) |
| Catching a failure and carrying on | [Failures the caller must see](references/reliability.md#failures-the-caller-must-see) |
| Deleting or replacing a shared interface | [Removing a shared interface](references/reliability.md#removing-a-shared-interface) |
| New status, flag, or second representation of domain state | [Domain shape](references/data-modeling.md#domain-shape) |
| Producer vs consumer data ownership | [Data ownership](references/data-modeling.md#data-ownership) |
| Input crossing a trust boundary | [Boundary validation](references/data-modeling.md#boundary-validation) |
| Compound service inputs or partial-update semantics | [Service inputs](references/data-modeling.md#service-inputs) |
| Where new code or a moved function should live | [Placement](references/data-modeling.md#placement) |
| Side effects of a business operation | [Effect ownership](references/data-modeling.md#effect-ownership) |
| Project-defined React Context | [Context](references/react.md#context) |
| Comments or lint/type suppressions | [Comments and suppressions](references/simplicity.md#comments-and-suppressions) |

## Precedence

1. Security and data-loss protection.
2. Framework behavior and repository-local contracts.
3. Language rules.
4. Naming and simplicity.

An explicit repository rule overrides this bundle; report conflicts instead of choosing silently.
