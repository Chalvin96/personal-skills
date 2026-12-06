---
type: Coding Convention
title: Mechanical convention checks
description: Deterministic checks for Ume rules that can be proven from source syntax or file layout.
tags: [coding-convention, mechanical, ast, regex]
status: active
---

# Mechanical checks

Run [mechanical_check.py](../scripts/mechanical_check.py) before model review and before reporting an implementation complete. The checker reads CSS, JS/TS source text, and Python ASTs without importing or executing the target project.

To enforce the checker mechanically outside model discretion, wire [mechanical_hook.py](../scripts/mechanical_hook.py) into git `pre-commit` (`--mode git-pre-commit`) or Claude Code hooks (`--mode claude-post-edit` / `--mode claude-pre-commit`).

Pass changed lines via `--diff-stdin`. Report a finding only when its rule ID and line are in the changed diff. Accepted suppressions require an explicit matching rule ID (`# noqa: UME-XXXX` or `ume-ignore: UME-XXXX` on the same or preceding line). Bare suppressions fail `UME-SUP001`. Keep the rule ID in checks/evidence and the finding body; keep the summary plain language.

## Rules enforced by the checker

| Rule | Mechanical check |
| --- | --- |
| `UME-CMT001` | Code comments in Python, JS/TS, or CSS source (exempt: shebangs, encoding cookies, rule-coded tool directives). |
| `UME-SUP001` | Bare tool suppression (`# noqa`, `# type: ignore`, `// eslint-disable`, `// @ts-ignore`, bare `ume-ignore`) without an explicit rule code. |
| `UME-DBG001` | Debug statements (`breakpoint()`, `pdb.set_trace()`, `debugger`, `console.log()`) left in non-test source. |
| `UME-PY001` | Mutable Python default values (`[]`, `{}`, `set()`, comprehensions, `list()`/`dict()`/`set()`). |
| `UME-PY002` | Cross-module import, export, or access of a single-leading-underscore Python name. |
| `UME-PY003` | Public Python module functions or class methods placed after private helpers. |
| `UME-PY004` | Python identifier shape: `snake_case` functions and `PascalCase` classes (leading `_` allowed for file-local classes). |
| `UME-PY005` | Blocking calls (`requests.*`, `httpx.*`, `urlopen`, `subprocess.run`, `time.sleep`) directly inside `async def` (nested sync helpers exempt). |
| `UME-PY006` | Direct module-level Python constants in production code and `tests/integration` must start with `K_` (`TypeVar`/`ParamSpec`, unit tests, class attributes, enums, migrations exempt). |
| `UME-PY007` | Bare `except:` or silent `except Exception: pass` / `...`. |
| `UME-PY008` | Python boolean callable (`-> bool`) prefixed with `should_`, `can_`, `supports_`, or `needs_` instead of `is_`/`has_`. |
| `UME-SA001` | Legacy SQLAlchemy `.query()` usage. |
| `UME-SA002` | Legacy SQLAlchemy `Column` or `declarative_base()` outside migrations. |
| `UME-SA003` | SQLAlchemy `relationship()` missing explicit `lazy=` outside migrations. |
| `UME-FAPI001` | Database mutation/transaction calls directly inside a FastAPI route function. |
| `UME-FAPI002` | `clients/<vendor>/` folder missing `api.py`, `manager.py`, or `config.py`. |
| `UME-FAPI003` | HTTP/SDK transport imports inside `clients/<vendor>/manager.py`. |
| `UME-FAPI004` | Local DB transaction calls inside `clients/<vendor>/manager.py`. |
| `UME-DJ001` | Direct Django settings-module imports (use `django.conf.settings`). |
| `UME-DJ002` | Django `mark_safe`, `.raw()`, `.extra()`, or interpolated `.execute()` SQL. |
| `UME-MIG001` | Destructive or locking migration operations (`drop_table`, `drop_column`, `DeleteModel`, `RemoveField`, `alter_column(..., nullable=False)` without `server_default`). |
| `UME-NET001` | Direct external HTTP calls or clients without an explicit `timeout=`. |
| `UME-SEC001` | Direct `eval`, `exec`, unsafe pickle/dill loading, or unsafe `yaml.load`. |
| `UME-SEC002` | Hard-coded literal credentials assigned to Python credential-like names. |
| `UME-SEC003` | Hard-coded literal credentials in JS/TS source. |
| `UME-SEC004` | Known secret token or private-key prefixes (`ghp_`, `github_pat_`, `sk-`, `AKIA`, `BEGIN ... PRIVATE KEY`). |
| `UME-TS001` | Explicit TypeScript `any`. |
| `UME-TS002` | TypeScript non-null assertions (`!`). |
| `UME-TS003` | JS/TS function names containing underscores. |
| `UME-TS004` | JS/TS class, interface, or type names not in `PascalCase`. |
| `UME-TS005` | Double type assertion (`as unknown as`). |
| `UME-REACT001` | Hook call passed directly as another function's argument. |
| `UME-REACT002` | `createContext` with a usable non-nullish default outside tests/stories. |
| `UME-REACT003` | `dangerouslySetInnerHTML` or `eslint-disable` of `react-hooks/exhaustive-deps`. |
| `UME-DS001` | `!`-forced Tailwind utility inside a `className`. |
| `UME-DS002` | `eslint-disable` of `no-restricted-syntax` or `no-restricted-imports`. |
| `UME-DS003` | Cast (`as any`/`never`/`unknown`) inside a JSX `className` or `style` prop. |
| `UME-DS004` | `toHaveClass`, `className`, or `classList` assertion in a test/spec/story outside design-system package tests (`packages/ui/`). |
| `UME-DS005` | Raw literal in a Tailwind arbitrary value/property or `@apply`. |
| `UME-DS006` | Arbitrary `var(--token)` class with an equivalent named utility, role mismatch, or undefined token. |
| `UME-DS007` | Raw colour or non-scale length in CSS outside token definitions. |
| `UME-DS008` | Palette variable or utility read outside the theme layer. |
| `UME-TEST001` | Non-zero real sleeps in tests (`time.sleep`/`asyncio.sleep`/`waitForTimeout`/`setTimeout`). |
| `UME-TEST002` | Wall-clock measurements (`perf_counter`, `performance.now`) in tests. |
| `UME-TEST003` | `EXPLAIN` plans or SQLAlchemy cursor-capture listeners in Python tests. |
| `UME-TOOL001` | Unparseable Python syntax. |

Framework-specific checks activate only on repository dependency/import evidence. Do not repeat a confirmed mechanical finding in the model pass; use model review only for rules requiring runtime context, architecture, or human intent.

## Design tokens

`UME-DS005`–`UME-DS008` index tokens from all hand-written repository CSS (even unchanged files during a diff review). Read [design-token-allowances.md](design-token-allowances.md) before reporting or suppressing a hit that looks legitimate.

## Component API escapes

`UME-DS001`–`UME-DS003` flag candidate escapes from closed component surfaces; confirm the component's API and repo policy before reporting. `UME-DS004` flags class-string assertions in feature tests: replace with ARIA state, role, or accessible name when the user can perceive the state, or delete when nothing perceptible changes.
