---
type: Coding Convention
title: Security conventions
description: Review trust boundaries, authorization, sensitive data, and secure failure behavior.
tags: [coding-convention, security]
status: active
---

# Security

Security findings have priority over style findings. Pursue a narrow trigger when the impact is high, but verify the trigger in the repository before reporting it.

## Review the boundary

- Identify who can call the endpoint, command, job, or tool. Authentication proves identity; authorization limits action.
- Check object-level access, tenant/account scope, ownership checks, and sibling paths exposing the same data.
- Validate untrusted input at the boundary: path traversal, SQL/command injection, SSRF, open redirects, unsafe file handling, and untrusted origins (`UME-SEC001`/`005`/`006`/`DJ002` catch the syntactic sinks mechanically; trace data flow and impact in review).
- Keep secrets in environment variables or a secret manager; never place credentials in browser-delivered code or treat frontend configuration as private; never log tokens, passwords, raw request bodies, or unnecessary personal data (`UME-SEC002`/`003`/`004` catch literal secrets mechanically).
- Use approved cryptography. Do not add a custom hash, encryption scheme, token format, or random-number source.
- Do not turn security or data failures into success responses or empty values.
- Bound external work with timeouts (`UME-NET001`), size/rate limits, cancellation, and safe retries.
- Review new dependencies for necessity, provenance, version constraints, and exposure.

## Evidence rule

Do not report “this may be exposed” without tracing the consumer or permission path. Cite the changed line and the repository file that proves the audience, data flow, or missing control. If the repository cannot answer the question, state the exact missing artifact and ask.

Never remove validation, authorization, logging needed for incident response, or secure defaults for the sake of simplicity.
