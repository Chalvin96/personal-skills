# Out-of-Scope Knowledge Base

`.out-of-scope/<concept>.md` stores durable records of rejected **enhancement** requests (one kebab-case file per concept, grouping duplicate requests) so triage surfaces prior rejections instead of re-litigating them.

## Format

```markdown
# Concept Name

One-sentence statement of what is out of scope.

## Why this is out of scope

Substantive, durable architectural or scope reason (not temporary bandwidth).

## Prior requests

- #<number>: "<issue or PR title>"
```

## Rules

- **Check in triage Step 1:** read `.out-of-scope/*.md` and match by concept similarity (not exact keyword). If matched, surface the file and ask the maintainer to confirm (append to `## Prior requests` and close `wontfix`), reconsider (delete/update file), or treat as distinct.
- **Write only for rejected enhancements** (issues or PRs closed `wontfix`). **Never** write for already-implemented `wontfix` items or rejected bugs.
- **Reversal:** delete the file if the maintainer changes their mind; do not reopen historical issues.
