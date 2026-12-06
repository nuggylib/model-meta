# model_meta/tui/widgets/spec_screen/

The root sections of `SpecScreen` (`../../screens/spec_screen.py`), one widget
per spec category. Each one composes its own `SectionDescription`, controls,
writes and confirmation modals.

## Contents
- `spec_section.py` — `SpecSection(VerticalGroup)`, the base every section
  extends. It takes the spec's `path` and has an `editing` reactive, which
  `SpecScreen` binds to its own with
  `data_bind(editing=SpecScreen.editing)`. Subclasses implement:
  - `watch_editing` enables their controls only in edit mode.
  - `async save()` writes their edits and returns `False` after an error notice.
    The screen awaits each section's `save()` in page order and stops at the
    first `False`.
  - `revert()` discards their unsaved edits.

  A section posts `SpecSection.EditsChanged` after a write that changes its
  edits without a field or list posting its own message (`mark_saved` posts
  nothing), so the screen recomputes `has_edits`. `_load()` is `Spec.load`,
  or `None` after an error notice.
- `modifiers_section.py` — `ModifiersSection(path, modifiers_spec)`, the
  Modifiers section. `modifiers_spec` is the spec as the screen read it, used
  only to compose. Every later read loads the file again. See the Modifiers
  and Reset to Defaults parts of `SpecScreen` in `../../screens/CLAUDE.md`.

## Conventions
- A section opens its own value-returning modals with `push_screen_wait`
  from a `@work` worker. Only page navigation stays with the screen.
- Like the spec screens, a section reads with `Spec.load(self.path)` and
  writes through `specs.store`. It never holds a `Spec` to save later.
