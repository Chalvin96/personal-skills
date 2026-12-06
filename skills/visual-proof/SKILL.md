---
name: visual-proof
description: Visual proof. Use for UI changes, baseline updates, or requested screenshots and comparisons.
---

# Visual proof

`<skill>` below is the directory holding this file.

Choose the capture source before starting. For a running app, follow
[real-app capture](references/real-app.md). For Storybook, use the steps below.
Both paths reuse this skill's diff and review page; neither a pixel diff nor an
unchanged image establishes UI quality. Pair captures with observed actions and
outcomes, and hand captures to [ume-ui-review](../ume-ui-review/SKILL.md) when
UI quality review is in scope.

1. Once per machine, install the capture browser: `pnpm install --dir <skill>`.
2. From the target repository, capture, diff, and serve the review page (pass
   `--app-dir <dir>` if Storybook lives in a subdirectory, and any repo-specific
   `--env` flags documented in the target repo's `AGENTS.md`):

   ```bash
   node <skill>/scripts/visual-proof.mjs \
     --stories story-id,another-story --widths 320,768 \
     --env KEY=VALUE --out visual-proof --serve
   ```

3. Open the printed URL. Give every **change** capture a verdict (intended or
   not) using **Judging a change**, then scan the noise list.
4. Send the owner the page link with those verdicts before asking them to choose.

## Judging a change

Establish the intended target before judging. Confirm both captures are
comparable in viewport, DPR, route, state, data, fonts, and assets. Inspect the
boundaries of each changed effect before judging the whole frame. Metrics locate
differences; they never decide correctness.

## Running one step

Run one step alone with `scripts/capture.mjs`, `scripts/diff.mjs`, or
`scripts/page.mjs` when the preceding artifacts already exist. Name real-app
captures `<scenario>@<width>.png` so the review page displays the width. The
page server defaults to `127.0.0.1:8790`.
