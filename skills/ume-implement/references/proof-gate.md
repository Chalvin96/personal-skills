# Proof gate

List every material claim about what the change fixes or adds. Each needs an
observed result from a test, mechanical check, recipe run, or UI proof tied to
the final head revision. Record the command or scenario, result, revision, and
evidence path. Source inspection and planned checks do not verify behaviour.
After a head change, rerun the affected proof and required gates; evidence from
an earlier head remains historical until the final-head run establishes the
claim.

## Visual proof

Every task ends with before/after proof of the changed behaviour from base and
final head, captured under the same conditions. Pick the form by surface:

- **Rendered UI** (app pages, Storybook components): screenshots of each changed
  state through [visual-proof](../../visual-proof/SKILL.md) (real-app or
  Storybook path), or matched base and final-head videos when the change is a
  flow or animation. Videos follow the same revision-isolation and
  comparability rules as [real-app capture](../../visual-proof/references/real-app.md).
- **Indirect UI effect** (backend, build, or config change that alters what a
  page shows: a page that now loads, an error that now appears, a container
  that now serves the UI): screenshots of that effect at one representative
  width. The full state/width matrix and `ume-ui-review` pass are not needed.
- **Headless runtime** (CLI, API, worker, library): raw before/after terminal or
  HTTP request/response output from the same command against base and final
  head, kept as evidence files.

For a new flow with no base equivalent, capture the actual base outcome at the
same entry point beside the final-head capture.

UI changes also need one capture set per applicable state at mobile and
desktop widths, plus an [ume-ui-review](../../ume-ui-review/SKILL.md) pass.
Record exclusions and missing states. Captures show the rendered result;
observed actions and outcomes support behaviour claims. A pixel diff alone
proves neither correctness nor quality.

Only a change with nothing to run (docs, comments, type-only edits) may state
`visual proof: not applicable — <reason>`, followed by the raw output of the
checks that ran. When capture is blocked by environment, credentials, or setup
that needs approval under [ume-implement](../SKILL.md#choices-and-blocks) (local
installs, a local app run, and isolated test data need none), never use `not applicable`: label the gap
`Pending`, `Failed`, or `Skipped` as below. Never omit the line.

Use [ume-verification](../../ume-verification/SKILL.md) for reusable runtime
recipes in `knowledge/runtime.md` and `knowledge/scenarios/`. A small one-off
check needs no recipe. Blocked proof may ship in a draft with its exact gap
labelled `Pending`, `Failed`, or `Skipped` (never `Proven`). Do not clear a
merge gate with a named gap.
