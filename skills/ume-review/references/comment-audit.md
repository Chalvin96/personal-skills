# Comment audit

Load this reference for every changed production file. Read
[simplicity.md#comments-and-suppressions](../../ume-conventions/references/simplicity.md#comments-and-suppressions)
as the policy authority.

`UME-CMT001` (all code comments prohibited) and `UME-SUP001` (bare suppressions
prohibited) handle inline and block comments mechanically in Pass 1 — do not
repeat confirmed mechanical hits here.

In this pass, check only what remains for judgment:
- added or modified docstrings that narrate implementation instead of a caller contract;
- rule-coded suppressions whose justification is missing, overly broad, or hiding a real defect;
- durable rationale deleted from comments that should be recorded in `knowledge/`.

Cite [simplicity.md](../../ume-conventions/references/simplicity.md) and the
changed line. Use `suggestion` for cleanup or knowledge placement, and `warning`
when a misleading docstring or unjustified suppression hides a real defect.
