# model_meta/tui/

The Textual UI layer: everything the user sees and interacts with.

## Contents
- `screens/` — full-page views (`Screen` subclasses). The app navigates by
  pushing/popping screens on the stack.
- `widgets/` — reusable widgets screens are assembled from (`SectionCard`, the
  focusable dashboard section; `SelectableRow`, the focusable row the Specs
  screen lists specs in; `FixPanel`, the "how to fix
  issues" block).
- `theme.py` — `MCNUGGIES`, the app's Textual `Theme`, registered and set in
  `ModelMetaApp.on_mount`. Only `primary` (`#C003FF`, the studio color) is set.
  The other colors are listed commented out until each is picked against the
  contrast rules; until then Textual derives them from `primary`.
  `MODEL_META` and `MODEL_META_BRIDGE` are markup snippets that show the app's
  and the add-on's names in `$secondary`. Use them in every UI-text mention
  (an f-string into markup), since a TCSS class can't style one word.
- `bindings.py` — `MOVE`, the `↑↓` / `j` / `k` focus bindings every screen
  with a list of focus stops spreads into its `BINDINGS`.

## Conventions
- Screens go in `screens/`; reusable widgets go in `widgets/`. A widget belongs
  there once a second screen needs it, or once it carries behavior (focus,
  bindings, messages) rather than just layout — otherwise it stays inline in
  its screen.
- Keep presentation here; validation logic and Blender I/O live in their own
  categories and are surfaced to screens via app-level state.
- Styling lives in `app.tcss` (loaded via `App.CSS_PATH`). Classes shared across
  screens — `.section-title`, `.config-value`, `.config-detail` — are styled
  once at the top level there rather than copied per screen, as are the
  shared widgets `SelectableRow` and `FixPanel`, by type.
