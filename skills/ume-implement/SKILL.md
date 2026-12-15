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

When a feature has several entry points or introduces a new kind of persisted record, stop at the [change summary](references/change-summary.md) checkpoint before editing (skip it when the brief fixes the scope or you cannot ask).

## Delegation discipline

- When orchestrating, send implementation to the delegate named by the user's rules rather than spawning duplicate copies on the session's top-tier model.
- When this session is itself a delegate or sub-agent (sent by another agent, briefed as a delegate or sub-agent, or told by user or `AGENTS.md` rules to write code inline), do not spawn code-writing subagents: own the diff and finish every required check yourself. Read-only lookups (`ume-source-reader`) stay allowed.
- A delegate brief states the problem, evidence, constraints, and placement decision (citing files/lines only after deciding placement).
- If the configured delegate is unavailable or out of quota, stop that step and report it (or use the next user-named delegate); restart from the brief rather than an unchecked partial result.
- Every required check (from the brief, `AGENTS.md`, or the proof gate) must run and pass. When a sub-agent leaves a check unrun or reports it could not run, run it yourself after allowed local setup and fix any failure, or record the raw blocker, before reporting.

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

For local setup and proof, including a temporary base worktree for before/after capture, go ahead without asking: install declared project-local dependencies (`uv sync`, `pnpm install`), start the app and repo-defined backing services on local ports, and create isolated test data. Stop services you started before reporting. Still ask first before actions with host or external impact: global or system installs, `sudo`, new dependencies, paid or external API calls the brief does not authorize, and writes to shared or existing non-test data.

When proof is blocked, state the exact blocker, ask one direct question naming the missing input, and continue independent work. An agent that cannot ask skips ask-first actions, runs every allowed step, and reports each remaining gap.

## Mechanical self-gate and proof

Before writing the final report:

1. Run the Ume mechanical checker on the branch diff (`git diff --no-color -U0 <base>...HEAD | python <ume-conventions>/scripts/mechanical_check.py --root <repository> --diff-stdin`, plus any untracked files) and fix findings.
2. Check `git status --short` and `git diff --stat <base>...HEAD`. Remove edits outside the requested surface. Deliver the full requested scope; never cut it to stay under ~400 non-test lines. If the requested diff exceeds that, leave the commits intact and propose a split in the final report via [ume-pr/references/split.md](../ume-pr/references/split.md).
3. Apply the [proof gate](references/proof-gate.md), including its [visual proof](references/proof-gate.md#visual-proof) from base and final head.

## Final report

- Changed behaviour and changed files;
- Base and final head SHA;
- Checks actually run (including the mechanical checker) with raw results; unrun/blocked checks with reasons;
- Visual proof, one of: before/after captures (screenshots, videos, or terminal/HTTP output) shown inline or linked by absolute path, with the scenario each proves; `visual proof: not applicable — <reason>` plus raw check output; or `visual proof: Pending|Failed|Skipped — <blocker>`;
- Behaviour choices made (including inherited defaults and fallbacks);
- Remaining gaps.

Before sending, pipe the report into [check_final_report.py](scripts/check_final_report.py) (`python3 <ume-implement>/scripts/check_final_report.py --repo <worktree> < report.md`) and fix every line it prints.

Call the task done only when every claim maps to code and a check result or named gap, and the diff holds only the requested change.
