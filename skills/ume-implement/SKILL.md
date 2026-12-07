---
name: ume-implement
description: Execute a scoped feature, bug fix, refactor, or performance change on a fresh branch in its own worktree, with mechanical self-checks, per-kind proof, and an honest final report. Use when the user asks to build, fix, restructure, or speed up something outside an OpenSpec change.
---

# Ume Implement

Where repository rules and this skill both speak, `AGENTS.md` wins, then this skill, then optional pstack defaults. When `pstack` is installed, also read [pstack overrides](references/pstack.md).

## Start

1. Fetch `origin`, resolve its default branch, and cut a fresh task branch from that fetched ref (unless the request names a base or continues existing work).
2. Work in a git worktree following the repository's worktree convention. Never switch branches, stash, reset, or touch uncommitted files in the user's own checkout.
3. Read `AGENTS.md` and the knowledge documents covering the changed area (name missing docs as a gap instead of stalling). Use `ume-source-reader` when available for bounded read-only source lookups.
4. A question that only needs explaining gets an answer, not an edit.

## Playbook and conventions

Follow [Ume Conventions](../ume-conventions/SKILL.md) on every edit and apply the matching playbook:

| Task | Playbook |
| --- | --- |
| New or changed behavior | [feature](references/feature.md) |
| Reported defect | [bug fix](references/bug-fix.md) |
| Same behavior, different structure | [refactor](references/refactor.md) |
| Measured slowness | [performance](references/performance.md) |

When a feature has several entry points or introduces a new kind of persisted record, stop at the [change summary](references/change-summary.md) checkpoint before editing.

## Delegation discipline

- Send implementation to the delegate named by the user's rules rather than spawning duplicate copies on the session's top-tier model.
- A delegate brief states the problem, evidence, constraints, and placement decision (citing files/lines only after deciding placement).
- If the configured delegate is unavailable or out of quota, stop that step and report it (or use the next user-named delegate); restart from the brief rather than an unchecked partial result.
- A check named in the brief is not done until it runs. When a sub-agent reports a check as "could not run", run it yourself before reporting.

## Route

| Need | Use |
| --- | --- |
| Unfamiliar flow or placement | `pstack how` if installed, else `ume-source-reader` / direct entry-point trace |
| Unexplained constraint | `pstack why` if installed, else decision records and git history |
| Symptom in data another system produces | [Data ownership](../ume-conventions/references/data-modeling.md#data-ownership) |
| Changed shared contract | `pstack blast-radius` if installed, else list every consumer and clear each risk |
| Regression path or TDD | `pstack tdd` if installed, else failing check → fix → green |
| Runtime observation or drifted recipe | [Ume Verification](../ume-verification/SKILL.md) |
| Local gate | `local-ci` if installed, else the repository's documented checks |
| Visual proof (every task; plan the scenario before editing) | [visual-proof](../visual-proof/SKILL.md), per the [proof gate](references/proof-gate.md#visual-proof) |
| PR description, split, or publication | [Ume PR](../ume-pr/SKILL.md) (`gh-stack` for stacked layers) |

## Choices and blocks

Record every unsettled behaviour choice — including inherited defaults and failure fallbacks — in the final report and PR Solution. Interrupt only when the answer changes the requested contract or locks in an expensive-to-undo decision.

Inside the task worktree, go ahead without asking: install project-local dependencies (`uv sync`, `pnpm install`), start the app on a local port, and create fresh test data. Ask first only for actions outside the worktree or with cost: global or system installs, `sudo`, paid or external API calls the brief does not authorize, and writes to shared data.

When proof is blocked, state the exact blocker, ask one direct question naming the missing input, and continue independent work. An agent that cannot ask runs every step the rules above allow before it reports a gap.

## Mechanical self-gate and proof

Before writing the final report:

1. Run the Ume mechanical checker on the branch diff (`git diff --no-color -U0 <base>...HEAD | python <ume-conventions>/scripts/mechanical_check.py --root <repository> --diff-stdin`, plus any untracked files) and fix findings.
2. Check `git status --short` and `git diff --stat <base>...HEAD`. If the diff spills outside the planned surface or exceeds ~400 non-test lines, pause and consider splitting via [ume-pr/references/split.md](../ume-pr/references/split.md). When the brief fixes the scope (a spec cycle or ticket), deliver all of it and propose the split in the final report; never drop requested scope to stay under the size.
3. Apply the [proof gate](references/proof-gate.md), including its [visual proof](references/proof-gate.md#visual-proof) from base and final head.

## Final report

- Changed behaviour and changed files;
- Base and final head SHA;
- Checks actually run (including the mechanical checker) with raw results; unrun/blocked checks with reasons;
- Visual proof, one of: before/after captures (screenshots, videos, or terminal/HTTP output) shown inline or linked by absolute path, with the scenario each proves; `visual proof: not applicable — <reason>` plus raw check output; or `visual proof: Pending|Failed|Skipped — <blocker>`;
- Behaviour choices made (including inherited defaults and fallbacks);
- Remaining gaps.

Call the task done only when every claim maps to code and a check result or named gap, and the diff holds only the requested change.
