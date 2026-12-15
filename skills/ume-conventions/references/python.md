---
type: Coding Convention
title: Python conventions
description: Language-level rules for readable, typed, safe Python code.
tags: [coding-convention, python]
status: active
---

# Python

These rules apply to Python regardless of web framework.

## Boundaries and errors

- Type public function inputs and outputs; do not use `Any` to hide an unclear boundary.
- Raise or translate errors at a clear boundary with logging and a deliberate recovery path (`UME-PY007` catches bare/silent `except`; `UME-PY010` catches an unlogged handler that turns a caught failure into `None`, an empty value, `False`, or exit code 0).
- Use context managers for files, locks, and resources needing cleanup; compute one timezone-aware UTC instant per flow (`UME-PY009` catches naive `datetime.now()`/`utcnow()`).
- Use a bare `*` for keyword-only parameters when positional order is unclear; avoid `*args`/`**kwargs` unless arbitrary arguments are part of the contract.
- Represent expected domain outcomes with explicit typed values; reserve exceptions for failure paths instead of boolean/`None` sentinels.
- Syntactic rules (`UME-PY001`–`010`, `UME-NET001`) are enforced by `mechanical_check.py --list-rules`.

## Structure and naming

- Follow callable verb, effect, and failure-visible naming in [naming.md](naming.md) (`UME-PY003`, `UME-PY004`, `UME-PY006`, `UME-PY008` run mechanically).
- Keep one responsibility per function; prefer stdlib and existing repo utilities.

## Tests

- Name tests by behavior: `test_<case>_given_<state>_expect_<outcome>` when the project uses this convention.
- Test behavior and failure modes, not private implementation details.
- Use factories or fixtures for setup when the project provides them. Keep scenario-specific mutation close to the test.
- Cover authorization, invalid input, retries, concurrency, and external-call failures when the code changes those boundaries.
