# Penpot 2.15 traps

- Open the page (`penpot.openPage`) before building on it. Text built off-page stays 1×1.
- Build in batches of 5–10 shapes. On a 30 s timeout, re-read the state before redoing anything, because the work usually landed.
- Shadow tokens are broken. Set `shape.shadows` directly.
- `font.applyToText` corrupts `fontId`. Set `fontId`, `fontFamily`, `fontVariantId`, and `fontWeight` directly.
- Shapes inside a variant set ignore writes. Move the main out, edit it, move it back, then re-set its variant props.
- Library components and pages cannot be deleted through the API. Delete them through the UI.
- `export_shape` can drop fresh text. For visual proof, select the shape, press Shift+2, and take a screenshot instead.
- The plugin API cannot move shapes between pages, and clipboard paste fails in a headless tab. To split a page:
  1. Duplicate the page in the UI.
  2. Open the copy with `penpot.openPage`.
  3. `remove()` the boards you don't want (duplicated pages share shape IDs, and `remove()` acts on the current page).
