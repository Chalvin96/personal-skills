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

- Type public function inputs and outputs when the project supports typing. Keep types honest; do not use `Any` to hide an unclear boundary.
- Raise or translate errors at a clear boundary. **Mechanical (`UME-PY007`):**
  Do not write bare `except:` or silent `except Exception: pass`. Catch specific
  exceptions with logging and a deliberate recovery path.
- Use context managers for files, locks, and resources that need cleanup.
- Use timezone-aware UTC values for instants. Compute one current time per flow and reuse it when consistency matters.
- **Mechanical (`UME-NET001`):** Give known direct external network calls an
  explicit timeout. Keep retry behavior bounded and review it for context.
- **Mechanical (`UME-PY005`):** Do not make known blocking HTTP, sleep, or
  subprocess calls inside `async def`; use an async client or explicit thread
  boundary.
- **Mechanical (`UME-PY001`):** Do not use mutable default arguments. Use a
  sentinel or factory when a default collection is required.
- Use a bare `*` in a function signature when parameters should be keyword-only, especially when positional order would be unclear or future optional parameters should not break callers. Use `*args` or `**kwargs` only when arbitrary arguments are part of the contract; prefer explicit parameters otherwise.
- **Mechanical (`UME-PY002`):** Treat a single leading underscore as file-local
  implementation detail. Do not import or call `_private` functions or methods
  from another module. If code needs a cross-module caller, give it a public
  name without the underscore. Dunder protocol methods such as `__init__` are
  language or framework exceptions.
- Represent expected domain outcomes with explicit typed values when callers must
  distinguish them. Reserve exceptions for failure paths, and use a typed
  project exception hierarchy instead of several boolean or `None` sentinels.

## Structure and naming

- **Mechanical (`UME-PY003`):** Put public module functions before private
  helpers. Inside a class, put the constructor and public methods before
  `_private` helpers. Keep private helpers at the bottom unless a framework
  lifecycle requires another order.
- **Mechanical (`UME-PY004`):** Use `snake_case` for Python function names and
  `PascalCase` for class names (`_PascalCase` allowed for file-local classes).
- Follow the callable behavior, Boolean-prefix (`UME-PY008`), effect, and
  failure-visible naming rules in [naming.md](naming.md).
- Prefer small composable functions, unabbreviated names, and clear control
  flow over cleverness or needless mutation.
- Keep one responsibility per function. Extract only when the new boundary makes behavior easier to understand or test.
- Prefer the standard library and existing project utilities before adding a dependency.

## Tests

- Name tests by behavior: `test_<case>_given_<state>_expect_<outcome>` when the project uses this convention.
- Test behavior and failure modes, not private implementation details.
- Use factories or fixtures for setup when the project provides them. Keep scenario-specific mutation close to the test.
- Cover authorization, invalid input, retries, concurrency, and external-call failures when the code changes those boundaries.
