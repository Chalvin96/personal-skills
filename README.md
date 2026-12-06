# Personal Skills

A personal engineering workflow combining Matt Pocock's Wayfinder, Grilling, and Triage with OpenSpec and mechanical Ume convention checks.

- **Wayfinder** maps large, uncertain work as local decision tickets (`plans/<effort>/` for product discovery, `openspec/changes/<change>/tickets/` for implementation planning).
- **OpenSpec** records the proposal, behavioral specs, TRD, cycle packets, progress, and dated archive.
- **Knowledge** receives only verified, durable current-state facts after implementation, excluding planning history.

Every rule that a machine can decide is enforced mechanically via `mechanical_check.py`, `changed_line_hooks.py`, `validate-wayfinder-change.py`, and `check_skills_repo.py`.

## Workflow

1. **Backlog.** Issues in the configured tracker carry a category, state, and priority label. `/triage` picks the next `ready-for-agent` issue by priority.
2. **Readiness.** `/triage` fills the agent-brief fields and routes on gaps:
   - every field filled: the brief is the spec;
   - empty fields only a human can answer: `grilling` on those fields;
   - OpenSpec-sized work: `wayfinder` → `grill-me` → `writing-plans`;
   - a bug: verified repro, no OpenSpec.
   UI work in a repository listed in `ume-design` is designed in Penpot.
3. **Build loop.** `ume-implement` (for scoped changes) or `openspec-apply-change` (for OpenSpec changes) works in a fresh branch/worktree, runs `mechanical_check.py` + `ume-review` + real-surface verification, and clears the proof gate. Bugs record failing output before the fix and passing output at final head.
4. **Ship.** `ume-pr` writes the labeled proof and closes the issue; for OpenSpec changes, `openspec-to-knowledge` and `openspec-archive-change` fold verified facts into canonical knowledge.

## Install

Install every skill globally with `npx skills`:

```bash
npx skills add Chalvin96/personal-skills --global --all
```

If you use OpenSpec and the `wayfinder-driven` schema, run `./setup.sh` from a clone of this repo to install `@fission-ai/openspec`, the `wayfinder-driven` schema (`~/.local/share/openspec/schemas/wayfinder-driven`), and `wayfinder-validate` (`~/.local/bin/wayfinder-validate`).

## Enforcing mechanical checks automatically

Prose instructions alone can be skipped by agents. Enforce `mechanical_check.py` deterministically using [mechanical_hook.py](skills/ume-conventions/scripts/mechanical_hook.py):

**1. Git `pre-commit` hook (blocks every agent — Claude, Codex, Antigravity, human):**
Add to a repo's `.pre-commit-config.yaml` (or wire into a global `git config --global core.hooksPath` `pre-commit` script):

```yaml
- repo: local
  hooks:
    - id: ume-mechanical
      name: Ume mechanical conventions
      entry: python3 /path/to/personal-skills/skills/ume-conventions/scripts/mechanical_hook.py --mode git-pre-commit
      language: system
      pass_filenames: false
```

**2. Claude Code hooks (instant feedback after every edit + commit gate):**
Add to `~/.claude/settings.json`:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit",
        "hooks": [
          {
            "type": "command",
            "command": "python3 /path/to/personal-skills/skills/ume-conventions/scripts/mechanical_hook.py --mode claude-post-edit"
          }
        ]
      }
    ],
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "python3 /path/to/personal-skills/skills/ume-conventions/scripts/mechanical_hook.py --mode claude-pre-commit"
          }
        ]
      }
    ]
  }
}
```

## Skills

| Skill | Invocation | Dependency | Purpose |
| --- | --- | --- | --- |
| `grilling` | Automatic | None | Relentless design-tree interview worked in rounds. |
| `grill-me` | Automatic | OpenSpec, `grilling` | Resolve OpenSpec, Wayfinder, or UI decisions with Penpot or browser companion support. |
| `writing-plans` | Automatic | OpenSpec, `wayfinder-validate` | Turn agreed intent into `wayfinder-driven` OpenSpec specs, tickets, TRD, and cycles. |
| `wayfinder` | Explicit command | OpenSpec (`wayfinder-driven`), `wayfinder-validate` | Chart large uncertain product discovery or implementation efforts as local decision tickets. |
| `setup-matt-pocock-skills` | Explicit command | `gh` / `glab` optional | Configure a repo's issue tracker, triage label vocabulary, and domain docs. |
| `triage` | Explicit command | Configured tracker | Categorize, verify, route planning by readiness, write agent briefs, and pick the next issue. |
| `openspec-apply-change` | Explicit command | OpenSpec, `wayfinder-validate` | Implement tasks or Wayfinder cycles from an OpenSpec change. |
| `openspec-to-knowledge` | Explicit command | OpenSpec | Distill verified OpenSpec changes into canonical current-state knowledge. |
| `openspec-archive-change` | Explicit command | OpenSpec, `wayfinder-validate` | Archive a completed OpenSpec change after knowledge distillation without syncing `openspec/specs/`. |
| `ume-conventions` | Automatic | Python 3 | Canonical Python, FastAPI, Django, TypeScript, React, CSS, testing, simplicity (zero-comment), naming, security, reliability, and data-modeling rules plus `mechanical_check.py`. |
| `ume-review` | Automatic | Python 3, `gh` for PR posting | Review PRs, branches, commit ranges, and working trees with mechanical checks, changed-line pre-commit hooks, and model passes; post PR reviews only after explicit authorization. |
| `ume-ui-review` | Automatic | Screenshots | Judge task clarity, truthful claims, minimal content, grouping, and accessibility with explicit state coverage and evidence limits. |
| `visual-proof` | Automatic | Node, Playwright | Capture and diff real-app or Storybook UI changes and serve a local review page. |
| `ume-implement` | Automatic | git, pstack optional | Execute scoped features, bug fixes, refactors, and performance changes in a worktree with mechanical self-gates and per-kind proof. |
| `ume-handover` | Automatic | None | Carry work to another session, place, or receiver with a durable brief and explicit evidence. |
| `ume-pr` | Explicit command | `gh` to publish, pstack optional | Draft and publish PR descriptions with labeled proof; update safely; split or squash-merge on request. |
| `ume-verification` | Automatic | pstack optional | Create and maintain runtime verification recipes in the target repo's knowledge area with Draft/Verified status. |
| `ume-design` | Automatic | Node, Playwright, Penpot MCP | Route repository UI design work to self-hosted Penpot with keepalive preflight. |
| `ume-skill-authoring` | Explicit command | Python 3, pytest, Node | Change or add skills in this repository behind a confirmed five-line brief and hygiene validation. |

## With pstack

`ume-implement`, `ume-verification`, and `ume-pr` layer on [pstack](https://github.com/michael-denyer/pstack-claude) when installed (`poteto-mode`, `how`, `why`, `blast-radius`, `tdd`, verification, and PR-tidying skills). Without pstack, each skill works standalone.

## Agents

`npx skills` installs skills only; it does not install agents. To link the read-only source-lookup agent from a clone of this repository:

```bash
mkdir -p ~/.claude/agents ~/.codex/agents
ln -s "$PWD/agents/claude/ume-source-reader.md" ~/.claude/agents/
ln -s "$PWD/agents/codex/ume-source-reader.toml" ~/.codex/agents/
```

## Attribution

- `skills/wayfinder`, `skills/grilling`, `skills/triage`, `skills/setup-matt-pocock-skills`, and `skills/ume-handover` draw from Matt Pocock's MIT-licensed [mattpocock/skills](https://github.com/mattpocock/skills).
- `skills/openspec-*` are derived from [OpenSpec](https://github.com/Fission-AI/OpenSpec) workflow skills (MIT).
- The UI visual-companion behavior in `skills/grill-me` is adapted from [Superpowers brainstorming](https://github.com/obra/superpowers/tree/main/skills/brainstorming).
- `skills/visual-proof` includes vendored `pngjs` and draws inspiration from `dzhng/skills` (see [skills/visual-proof/NOTICE](skills/visual-proof/NOTICE)).
