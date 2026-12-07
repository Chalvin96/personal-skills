# pstack overrides

Load this reference only when `pstack` is installed.

- Run `poteto-mode` for the task kind (Feature, Bug fix, Refactoring, Perf issue), applying `ume-implement`'s Start, Delegation discipline, Mechanical self-gate, Route, Choices, Proof gate, and Final report rules on top. Repository playbooks under `.agents/playbooks/` override defaults.
- When Delegation discipline has this session own the diff, skip `poteto-mode` code delegation and `arena` runners; this satisfies Feature step 4's clause for a subagent that may not spawn. Read-only lookups (`ume-source-reader`) stay allowed.
- Keep Ume playbook checks (`references/feature.md`, `bug-fix.md`, `refactor.md`, `performance.md`) active alongside `poteto-mode`.
- Throttle pstack fan-out skills so subagents are spent only where they change the outcome:
  - Do a step inline when the session can; spawn at most one subagent per step on the cheapest adequate model (prefer `ume-source-reader` for read-only lookups).
  - Run panels (`architect`, `interrogate`, `arena`) single-runner unless the user asks for a panel.
  - `how`: single-agent path; parallelize only when flow crosses services or packages.
  - `why`: search git history, PRs, and issues; widen only on request.
  - `architect`, `interrogate`, `arena`, `swarm`: only for a new module, changed cross-package interface, or explicit request.
  - Principles: read only leaf skills that change a decision, and name only those.
