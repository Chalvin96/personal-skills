---
type: Coding Convention
title: Django conventions
description: Django-specific rules for views, ORM, serializers, admin, transactions, and migrations.
tags: [coding-convention, django, python, backend]
status: active
---

# Django

Load this extension with `python.md`. These rules do not apply to FastAPI code.

## Views and services

- Keep views thin; put query composition and business rules in a service or domain boundary (see [data-modeling.md#placement](data-modeling.md#placement)).
- Serialize data before logging a success event; log exception class and identifiers, never raw request bodies or sensitive payloads.
- **Mechanical (`UME-DJ001`):** Use `django.conf.settings`, never direct settings-module imports.
- **Mechanical (`UME-DJ002`):** Avoid `mark_safe` (use `format_html`/templates) and unparameterized `.raw()`/`.extra()`/interpolated `.execute()`.

## ORM and concurrency

- Follow [reliability.md](reliability.md) for concurrent writers (`transaction.atomic` alone does not prevent races — use row locking, conditional updates, or idempotent transitions), post-commit side effects (`transaction.on_commit`), narrow updates, and passing stable IDs to workers.
- Eager-load relations (`select_related` / `prefetch_related`) on list, admin, and serializer paths to avoid N+1 queries; in tests, assert returned/persisted results rather than brittle query-count assertions (`UME-TEST003`).

## Models, admin, and migrations

- Give status fields explicit choices and preserve model metadata the project relies on.
- Review serializer fields as disclosure decisions across every legacy, versioned, staff, vendor, and customer path.
- Protect custom admin URLs with the admin authorization wrapper and log material changes through the project audit path.
- Treat migrations as deployable behavior (`UME-MIG001` flags destructive ops): review backward compatibility, locking, and rollout order; avoid hand-editing generated migration bodies without a documented reason.

## Tests

Use the Django test client for route behavior; cover permission scope, serializer disclosure, transaction boundaries, concurrent transitions, and migration safety when the change touches those surfaces.
