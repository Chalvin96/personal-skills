---
name: ume-review
description: Review PRs, branches, commit ranges, and working trees for defects and Ume convention violations; post authorized PR reviews.
---

# Ume Review

Review the change as a careful maintainer. Ground every finding in changed code, repository context, or an explicit specification. `No findings.` is a valid result.

**Admission gates:**
- **Defect:** changed code + concrete trigger + production impact.
- **House rule:** changed code + cited Ume rule.
- **Spec gap:** changed behavior + missing or contradicted explicit requirement.

Drop ungrounded claims, preferences, and theoretical risks without a plausible trigger. Never edit target source. Post to GitHub only after explicit authorization; otherwise return terminal output.

## Evidence ledger

Track status and evidence for: target provenance (base, head, diff source, trust status, generated-file exclusions), mechanical/repository checks, one convention-reference entry per changed source file, every applicable risk surface (`traced`, `not applicable`, or `skipped: reason`), and each applicable subagent role (`completed`, `fallback: main reviewer`, `skipped: reason`, or `not applicable`).

## Pass 1: mechanical checks

### Diff and scope
Accept a PR, branch, literal commit range (`OLD..NEW`), or working tree; ask if no target is given (never assume `main`/`master`).
- Branch: `git diff --no-color <base>...HEAD`
- PR: `gh pr diff <number>` or resolved merge-base diff; load [stacked-prs.md](references/stacked-prs.md) first.
- Literal commit range: `git diff --no-color OLD NEW` (exact endpoints, no merge-base).
- Working tree: `git diff --no-color HEAD` + `git status --short` (inspect untracked source files directly; never concatenate staged/unstaged diffs or write `diff.txt`).

Exclude generated files only when the repository identifies them as generated (still review migrations for deploy safety, `UME-MIG001`).

### Run checks
Inspect provenance and changed config/executable files before running commands; never execute untrusted fork/branch code. Run read-only repository checks (never auto-fix the user's checkout).

1. **Ume mechanical checker** (mandatory before model review; resolve `<ume-conventions>` to `skills/ume-conventions` if present, else installed skill path):
   ```bash
   git diff --no-color -U0 <diff-args> \
     | python <ume-conventions>/scripts/mechanical_check.py \
         --root <repository> --diff-stdin
   ```
   Pass untracked files by path. Read [mechanical.md](../ume-conventions/references/mechanical.md) for rule scope and suppressions. Translate confirmed findings once into the normal format (plain-language summary, rule ID in evidence/body) and do not repeat them in model passes. If unavailable, record `not run: checker unavailable`.
2. **Ruff (Python changes):** run the repository's documented read-only Ruff command if configured; otherwise record `not run: no repository Ruff command`.
3. **Pre-commit changed-line hooks:** if `.pre-commit-config.yaml` exists at the reviewed head and the target is trusted/committed, follow [changed-line-hooks.md](references/changed-line-hooks.md).

## Pass 2: Ume rules

Follow [Ume Conventions](../ume-conventions/SKILL.md) to select references per changed file (record unavailable references as `skipped`). Cite the convention file and changed `file:line`.

Apply applicable lanes:
- **Comments & suppressions:** [comment-audit.md](references/comment-audit.md) (`UME-CMT001` / `UME-SUP001` first, then docstrings and knowledge placement).
- **Closed component API / design system:** judge wrappers, re-implemented controls, and allowlist additions beyond Pass 1's `UME-DS001`–`UME-DS008`.
- **React Context:** if the diff adds or nests a project-owned context/provider, apply [react.md#context](../ume-conventions/references/react.md#context).
- **Rounded UI surfaces:** apply [corner-bleed.md](references/corner-bleed.md).
- **Executable JS/TS:** run [magic-identifiers.md](references/magic-identifiers.md) and record status + search evidence.
- **New backend modules:** check placement against [data-modeling.md#placement](../ume-conventions/references/data-modeling.md#placement).

Before Pass 3, record two triggers (do not dispatch subagents during Pass 2):
- **Naming trigger:** diff adds/renames a production callable or changes its return/side-effect contract.
- **Spec trigger:** an explicit specification exists.

## Pass 3: model review

Read the diff yourself; do not delegate the general review. At the start of Pass 3, dispatch each applicable role from [subagent-reviews.md](references/subagent-reviews.md) at most once (combined naming/spec role if either Pass 2 trigger applies; elevated-risk independent role if its trigger applies). Follow each role's stated fallback if unavailable.

- **Second opinion:** if asked for another agent's opinion, send a read-only findings-only brief, verify every returned finding against source, and state which held up.
- **Boundary & state:** when changed code touches a public/integration boundary, persistent/shared state (including per-caller resources merged into one), transactions, or external effects, follow [contract-and-state.md](references/contract-and-state.md).
- **Tests:** review production code and tests together using [testing.md](../ume-conventions/references/testing.md) (scenarios, independent oracles, isolation, observable outcomes, raw command results).

## Pass 4: simplicity & UI review

- **Simplicity:** run the Ponytail ladder in [simplicity.md](../ume-conventions/references/simplicity.md). Report a simplification only when the replacement is concrete and smaller and a bounded search confirms the construct is not load-bearing.
- **UI review pass:** when UI components, styles, or user-facing copy changed, run [ume-ui-review](../ume-ui-review/SKILL.md) on screenshots from [visual-proof](../visual-proof/SKILL.md) or other proof. If no captures exist, record `ui-review: not run: no captures` as a gap, never a pass.

## Output

Follow [comment-format.md](references/comment-format.md). Open with findings (`critical`, `warning`, `suggestion`) or `No findings.` — no praise, generic checklist, or diff summary. Then include:

1. checks run and checks not run (`not run: not authorized`, `not run: untrusted source`, `not applicable`, etc.);
2. spec-review result and subagent-review statuses;
3. selected convention references;
4. test evidence (when behavior changed): changed behavior, scenarios covered/uncovered, oracle/independence, isolation, commands and raw results;
5. open questions about invisible intent or requirements;
6. one verdict: `Approve`, `Request changes`, or `Comment` (follow [posting.md](references/posting.md) for GitHub self-authored verdict rules and authorized posting).

If `simplified-technical-english` is installed, run finished prose through it while keeping code, paths, identifiers, severities, and quotes byte-for-byte.

Before handing back, pipe the finished review into [check_review_output.py](scripts/check_review_output.py) (`python3 <ume-review>/scripts/check_review_output.py < review.md`; add `--inline` for each inline PR comment body) and fix every line it prints.
