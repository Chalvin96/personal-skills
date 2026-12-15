---
name: ume-pr
description: Draft and publish pull-request descriptions from the full commit range with labeled proof and local-first evidence; update existing PRs without clobbering human edits; split changes or squash-merge PRs on request. Use when the user asks to write, publish, update, or merge a PR.
---

# Ume PR

Turn the finished change into a PR description whose claims match observed
evidence, and publish it only on request.

pstack's `make-pr-easy-to-review` can tidy commit history and add reviewer
notes first. When it touches the description, the format below replaces its
own.

## Authorization

A request to publish authorizes the push and draft-PR creation for that
branch; the prepared body needs no second approval. With a prepare-only
request, hand back the drafted text and the plan for publishing, and touch
nothing on the remote. Updating an existing PR follows
[publishing](references/publishing.md).

## Read the whole range first

Fetch, then read the entire `origin/<base>...HEAD` diff and every commit in
the range before writing. Summarize all commits, not just the latest. Inspect
changed filenames first. Decide whether the range is one independently
verifiable change; when it is large or mixed, follow [split](references/split.md)
and wait for confirmation before dividing anything.

## Write the body

Follow [the PR body format](references/pr-body.md). When the work came from an
issue, end the body with `Closes #<issue>` so the merge closes it.

Before publishing, run [check_final_report.py](../ume-implement/scripts/check_final_report.py)
(`python3 <ume-implement>/scripts/check_final_report.py --pr-body --repo <worktree> < body.md`)
and fix every line it prints.

## Proof gate

Apply the [proof gate](../ume-implement/references/proof-gate.md) before publication or merge.

## Publish

Follow [publishing](references/publishing.md) for draft creation, safe updates, and Proof-only edits. The commit message convention lives in the user's rules; this skill does not restate it.

## Merge

Merge only when asked, using `gh pr merge --squash`; never use a merge commit
or rebase merge. Fix review findings, then run [ume-review](../ume-review/SKILL.md)
again on the new head. Require passing gate evidence for the head being merged.
When CI cannot run, local checks count, using `local-ci` when installed. State
which evidence cleared the gates. Follow the user's commit convention for the
squash title; summarize the whole PR range in its body.

After merging, delete the remote branch and remove the local worktree only
if each was created for this PR. For "merge all", merge in dependency order,
rebase the remaining PRs onto the new base, and rerun their gates before each
merge. Review any changed head again before merging it.
