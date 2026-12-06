# Review finding format

Use one finding per block. Keep three blocks in this order: header, assessment,
and fix. Separate the blocks with --- and keep a blank line on both sides of
each separator.

For terminal output, include the file and line in the header. For an inline PR
comment, omit the location because GitHub shows the file and line beside the
comment.

~~~~markdown
**warning** · security.md · app/routes.py:42 → missing authorization at the route boundary

The new route accepts an object ID but does not apply the dependency that checks the caller's access to that object. The endpoint can return another user's data when the caller knows the ID.

---

Apply the existing authorization dependency or document the public audience.

~~~suggestion
@router.get("/{item_id}", dependencies=[Depends(require_item_access)])
~~~
~~~~

Use these origins:

- [security.md](../../ume-conventions/references/security.md) for security or data-exposure rules;
- [simplicity.md](../../ume-conventions/references/simplicity.md) for verified simplifications or comment/suppression/knowledge-placement rules;
- [naming.md](../../ume-conventions/references/naming.md) for naming or glossary rules;
- [reliability.md](../../ume-conventions/references/reliability.md) for retries, idempotency, concurrency, or interface removal;
- [data-modeling.md](../../ume-conventions/references/data-modeling.md) for domain shape, data ownership, boundary validation, placement, or effect ownership;
- [mechanical.md](../../ume-conventions/references/mechanical.md) for mechanical Ume convention rules;
- [python.md](../../ume-conventions/references/python.md), [fastapi.md](../../ume-conventions/references/fastapi.md), [django.md](../../ume-conventions/references/django.md), [typescript.md](../../ume-conventions/references/typescript.md), or [react.md](../../ume-conventions/references/react.md) for language/framework rules;
- [testing.md](../../ume-conventions/references/testing.md) for test-evidence, oracle, isolation, or boundary rules;
- `ui-review / <rule>` for UI review pass findings;
- state trace for a behavior finding;
- tooling for an exact formatter, linter, test, or pre-commit hook result.

Rules:

- Use exactly one severity: critical, warning, or suggestion.
- After the arrow, write a plain-language summary that states the concrete
  problem. Never use a mechanical rule ID, linter code, test name, or other
  tooling identifier as the finding summary. Such identifiers are internal
  metadata and may be recorded in the checks/evidence section.
- Include a changed file and line when the finding has a location. Use a general finding only when no line can carry it.
- Quote only the minimum changed code needed to identify the issue. Keep quoted
  code, identifiers, paths, commands, URLs, and raw excerpts byte-for-byte
  unchanged. Mask secret-shaped values before output or posting.
- Severity means: critical for an exploitable issue, data loss, or production break; warning for a probable defect or security/framework rule with concrete impact; suggestion for a convention or simplification with no direct impact.
- Only confirmed critical and warning findings force Request changes. Keep unresolved candidates as questions.
- In the assessment, explain why the code is wrong, why the convention applies,
  and why it matters. Do not write a vague “consider” suggestion.
- Give a concrete fix when one is known. Use prose when the fix requires an architecture or product decision.
- Keep a question as a question. Do not assign severity to an unresolved intent question.
- Do not add praise, a generic checklist, or a diff summary before the findings.
