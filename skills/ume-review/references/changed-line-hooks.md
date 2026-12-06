# Changed-line hook findings

Run `python <ume-review>/scripts/changed_line_hooks.py <base> --repo <repository>` (see script docstring/`--help` for worktree isolation, JSON output fields, and exit codes `0`/`1`/`2`) **only** on trusted, committed, checked-out targets with `.pre-commit-config.yaml` at HEAD.

- Untrusted source/fork: `not run: untrusted source` (never run repo hooks).
- No `.pre-commit-config.yaml` at HEAD: `not applicable: no pre-commit configuration` (do not invoke script).
- Working-tree-only target: `not applicable: uncommitted lines are not reachable from a committed head`.
- Literal commit range where `OLD` is not an ancestor of `NEW`: `not applicable: reporter uses merge-base semantics`.

Reporting rules:
- Confirm each changed-line finding against source and report once in plain language (hook/rule in evidence).
- Record `dropped_unchanged_findings` / `dropped_unchanged_rewrites` without reporting them.
- Report changed-line formatter rewrites as `suggestion` with `before`/`after`.
- Record exit `2` as `not run: <reason>`. Note that `repo: local` hooks relying on uncommitted `node_modules`/`.venv` may fail in the clean detached worktree.
