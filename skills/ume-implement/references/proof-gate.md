# Proof gate

List every material claim about what the change fixes or adds. Each needs an
observed result from a test, mechanical check, recipe run, or UI proof tied to
the final head revision. Record the command or scenario, result, revision, and
evidence path. Source inspection and planned checks do not verify behaviour.
After a head change, rerun the affected proof and required gates; evidence from
an earlier head remains historical until the final-head run establishes the
claim.

## Visual proof

Every task ends with visual proof of the changed behaviour, not only UI work.
Capture base and final head through [visual-proof](../../visual-proof/SKILL.md)
(real-app path): before/after screenshots of each changed state, or a video
when the change is a flow or animation. Backend, build, or config changes
still have a visible effect: a page that now loads, an error that now shows,
a container that now serves the UI. Capture that effect.

UI changes also need one capture set per applicable state at mobile and
desktop widths, plus an [ume-ui-review](../../ume-ui-review/SKILL.md) pass.
Record exclusions and missing states. Captures show the rendered result;
observed actions and outcomes support behaviour claims. A pixel diff alone
proves neither correctness nor quality.

Only a change with no runtime surface at all (docs, comments, pure type
changes) may state `visual proof: not applicable — <reason>`; it then
attaches a terminal or HTTP capture of the checks that ran. Never omit the
line silently.

Use [ume-verification](../../ume-verification/SKILL.md) for reusable runtime
recipes in `knowledge/runtime.md` and `knowledge/scenarios/`. A small one-off
check needs no recipe. Blocked proof may ship in a draft with its exact gap
labelled `Pending`, `Failed`, or `Skipped` (never `Proven`). Do not clear a
merge gate with a named gap.
