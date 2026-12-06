---
type: Coding Convention
title: Mechanical convention checks
description: How to run mechanical_check.py, inspect its live rule catalog and token allowances, and handle suppressions.
tags: [coding-convention, mechanical, ast, regex]
status: active
---

# Mechanical checks

Run [mechanical_check.py](../scripts/mechanical_check.py) before model review and before reporting an implementation complete. The checker reads CSS, JS/TS, and Python ASTs without executing project code.

- **Live rule catalog (single source of truth):** `python3 <ume-conventions>/scripts/mechanical_check.py --list-rules`
- **Design-token scales & allowances:** `python3 <ume-conventions>/scripts/mechanical_check.py --list-allowances`
- **Automatic enforcement:** wire [mechanical_hook.py](../scripts/mechanical_hook.py) into git `pre-commit` (`--mode git-pre-commit`) or Claude Code hooks (`--mode claude-post-edit`, `--mode claude-pre-commit`).

Pass changed lines via `--diff-stdin`. Report a finding only when its rule ID and line are in the changed diff. Accepted suppressions require an explicit matching rule ID (`# noqa: UME-XXXX` or `ume-ignore: UME-XXXX` on the same or preceding line); bare suppressions fail `UME-SUP001`. Keep the rule ID in checks/evidence and the finding body; keep the summary plain language. Do not repeat confirmed mechanical findings in the model pass.

## Design tokens

`UME-DS005`–`UME-DS008` index tokens from all hand-written repository CSS (including unchanged files). Run `--list-allowances` before reporting or suppressing a borderline hit.

## Component API escapes

`UME-DS001`–`UME-DS003` flag candidate escapes from closed component surfaces; confirm the component API and repo policy before reporting. `UME-DS004` flags class-string assertions in feature tests: assert ARIA state, role, or accessible name when perceptible, or delete the assertion.
