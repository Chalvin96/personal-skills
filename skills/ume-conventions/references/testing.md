---
type: Coding Convention
title: Test design and review
description: Evaluate test evidence, independent oracles, isolation, boundary coverage, and AI-assisted testing.
tags: [coding-convention, testing, ai]
status: active
---

# Testing

Treat a test as evidence about a behavior: the scenario must matter, the oracle must be independent, and the test must fail when the behavior breaks. Review production code and tests as one diff. Do not demand tests for trivial renames; require evidence when behavior, contracts, trust boundaries, state, persistence, external effects, or failure modes change.

## Review sequence

1. **Define behavior first** from the issue, contract, bug report, or `knowledge/` — never from the implementation alone.
2. **Scenario matrix** (check only applicable rows):
   - **Normal:** valid input produces intended result.
   - **Boundary:** empty, null, min/max, duplicate, expired, malformed values.
   - **Permission:** unauthenticated, unauthorized, cross-tenant, wrong-owner callers.
   - **Failure:** timeout, dependency failure, invalid state, partial work, retry.
   - **State:** transactions, concurrency, idempotency, cache, queue delivery.
   - **UX:** loading, empty, error, keyboard, focus, accessible-name states.
3. **Independent oracle:** derive expected values from requirements, trusted fixtures, or invariants — never by repeating implementation logic. Assert returned values and persisted/user-visible effects, not merely that a helper was called. Mock only external boundaries, never the branch under test.
4. **Isolation & repeatability:** no order dependence, shared mutable data, real clocks, randomness, real network, or local credentials. Clean up rows, files, queues, and patches.
5. **Smallest real boundary:** pure logic → unit/property tests; DB/queues/clients → integration tests with controlled dependencies; HTTP routes → request/auth/status/response/side-effect tests; browser → interaction & accessibility tests.

## Low-value and flaky patterns

`UME-TEST001`–`003` and `UME-DS004` catch syntactic sleeps, wall-clock budgets, `EXPLAIN`/SQL capture, and feature-test class assertions mechanically. Flag these remaining judgment patterns in changed tests and never produce them:

| Pattern | Examples | Instead |
| --- | --- | --- |
| Asserts internals | markup structure, `data-state` without ARIA state, exact SQL/query counts, log lines, ORM loading strategy, export inventories | Assert response, persisted data, visible text, role, or accessible state |
| Mocks first-party code | spying on own API client, cache keys, child components; call order between own modules | Mock only external boundaries (third-party HTTP, clock, model provider) |
| Measures the machine | polling with real timers, layout/scroll bounding-box arithmetic | Fake timers, observable condition, viewport/visibility assertions |
| Improbable scenario | child mock firing in unreachable UI state; input already rejected upstream | Test the boundary that rejects it once |
| Padding | same behavior repeated with 1 vs 3 attempts, default-value checks, same-branch parametrization | One test per behavior; parametrize across branches |
| Repeated expensive setup | rebuilding corpus or reseeding DB per case | Build once per module; isolate cases with savepoints/transactions |

A test that fails and passes on the same commit is flaky: fix the root cause or delete it (confirm with owner before deleting the sole E2E/security coverage); never hide flakiness behind retries.

## Stronger evidence & AI-assisted tests

Coverage shows execution, not assertion strength. For risky changes or weak oracles, use regression-first reproduction, negative-implementation checks, mutation inspection, property-based laws, or contract tests.

Treat AI-generated tests as drafts (correlated evidence when the same agent wrote code and tests). Check for test gaming: disabled assertions, test-only production branches, copied expected values, or tests that pass without exercising the change. Require exact commands and raw results, re-run after edits, and keep fixtures free of secrets/PII.

For AI features, evaluate with explicit model/prompt versions, fixed + adversarial cases, schema/latency/cost/fallback checks, and deterministic assertions (never an LLM judge as the sole binary oracle).
