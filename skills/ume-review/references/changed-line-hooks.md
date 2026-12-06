# Changed-line hook findings

Run `scripts/changed_line_hooks.py` only on trusted, committed targets (a same-repository branch the user owns or asked to check, with the reviewed head checked out) when `.pre-commit-config.yaml` exists at the reviewed head.

- Untrusted source or fork: record `not run: untrusted source` and do not execute repository hooks.
- Missing `.pre-commit-config.yaml` at reviewed head: record `not applicable: no pre-commit configuration` without invoking the script.
- Working-tree-only target: record `not applicable: uncommitted lines are not reachable from a committed head`.
- Literal commit range `OLD NEW` where `OLD` is not an ancestor of `NEW`: record `not applicable: reporter uses merge-base semantics`.

```bash
python <ume-review>/scripts/changed_line_hooks.py <base> --repo <repository>
```

## Interpreting the JSON report

- Exit `0`: `clean` or `not applicable` (when `pre-commit` prints no hook summaries, record `not applicable` with the reported reason, never `clean`).
- Exit `1`: `findings` — changed lines carry hook findings or formatter rewrites.
- Exit `2`: `could-not-run` — record `not run: <reason from the report>` (includes missing `pre-commit`, failed hook without parseable diagnostics/rewrites, or cleanup failure on an otherwise clean run).

Reporting rules:
- Confirm each changed-line finding against source and report it once in the normal finding format (plain-language summary; hook name and rule in evidence).
- Record `dropped_unchanged_findings` and `dropped_unchanged_rewrites` as pre-existing without reporting them.
- Report a changed-line formatter rewrite as a `suggestion`, showing the reported `before` and `after` as the fix.
- Note: the reporter uses a clean detached worktree (`git clean -fdx` between isolated hooks), so `repo: local` hooks that depend on uncommitted `node_modules`/`.venv` may return exit `2` (`could-not-run`).
