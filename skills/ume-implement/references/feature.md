# Feature playbook

Before calling the work done, answer every question below — from the source,
not from the ticket.

- **Who invokes the change?** Every caller: API routers, background jobs,
  admin tooling, frontend code, anything else that reaches it.
- **What does each caller see afterwards?** The response, the output, the
  screen: one line per caller.
- **What is written where?** New or changed persisted records, and the
  fields each one gains.
- **What if it stops halfway?** Which writes survive a failure between two
  steps, and what a retry then does to them.
- **Who shares it now?** For each resource that callers running at the same
  time now share, new or merged from per-caller ones, list those callers and
  name what serializes them, per
  [state written by more than one writer](../../ume-conventions/references/reliability.md#state-written-by-more-than-one-writer).
- **What does each caught error hand on?** A failure, visible to the last
  consumer, per
  [failures the caller must see](../../ume-conventions/references/reliability.md#failures-the-caller-must-see).
- **Which permission rules govern it?** The authorization each caller
  already passed must still hold on the new path.
- **What proves each caller?** A real scenario per caller: pytest on the
  backend, Vitest on frontend units, Playwright end to end, and and
  before/after captures per the [proof gate](proof-gate.md#visual-proof). Proof on one caller says nothing about the rest.

Several callers, or a new kind of persisted record: post the
[change summary](change-summary.md) and wait for the reply before editing.
