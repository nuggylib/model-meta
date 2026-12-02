# model_meta/tui/widgets/

Reusable Textual widgets — the parts screens are assembled from. A widget earns
a place here once a *second* screen needs it, or once it carries behavior
(focus, bindings, messages) rather than just layout. One-off layout stays inline
in the screen that owns it.

## Contents
- `section_card.py` — `SectionCard(Vertical, can_focus=True,
  can_focus_children=False)`, one focusable section of a hub screen. Holds
  arbitrary children (the dashboard passes `Static` rows), binds `enter` to an
  action that posts `SectionCard.Opened(target)`, and takes `target` — a name
  registered in `ModelMetaApp.SCREENS`, not a screen instance.
  `can_focus_children=False` is load-bearing: it keeps the hub's focus chain at
  exactly **one stop per section**, so a `Button` added inside a card later
  cannot become a stop of its own and break the "arrow keys step through
  sections" contract.
- `selectable_row.py` — `SelectableRow(Static, can_focus=True)`, one row a
  screen lists for the user to pick: a spec
  on the Specs screen (`key` is its `SpecEntry`, `label` its `model_type`,
  `marker` the unreadable / mismatched note). `enter` posts
  `SelectableRow.Selected`, whose `row` (also `control`) carries `key`. It
  carries a key rather than a screen name because what a selection does is
  the screen's call. `render` builds a Rich `Text`: `▸ <label>` as plain text,
  so a `sedan[wip].blend` or `[L]` can't be read as markup, then `marker` as
  markup. `label` is a reactive, so a screen can retitle a row in place.
  Styled once in `app.tcss` by type (`SelectableRow`, `SelectableRow:focus`).
- `fix_panel.py` — `FixPanel(Vertical)`, the "How to fix issues" block on a
  page whose content scrolls. Assign `steps` (rendered strings); an empty tuple
  hides it. Two constraints worth keeping:
  - Children come from `compose` via a `recompose=True` reactive, **not**
    `mount_all`. Children mounted into an already-laid-out `height: auto`
    container don't re-measure it.
  - It is **not** `dock: bottom`. A docked container with `height: auto`
    renders at one row, clipping all but its heading. It sits as a plain
    sibling of the `1fr` scroller instead, which gets the same result with the
    variable height on the side that can report it.

- `labeled_field.py` — `LabeledField(HorizontalGroup)`, one `Label: value`
  line: a bold `.field-label` `Static` (the `label` is escaped, the colon
  added) and a `Static` of `val`, which is markup or `Content` the caller
  styles. `val_id` sets the value's id, so a screen can `update` it later
  (`#file-path`). Display-only. Used on the model report heading.
- `editable_field.py` — `EditableField(HorizontalGroup)`, `LabeledField`'s
  shape with an `Input` (`.fill-width`) for the value. `validators` are
  Textual's, so an invalid value gets Input's own `-invalid` class. A value
  differing from the last saved one sets `has_edits` and `-unsaved` on the
  Input, and each flip posts `EditableField.EditsChanged`. It never writes:
  the screen saves, then calls `mark_saved(value)`; `revert()` restores the
  saved value. `disabled` passes through, for a screen's edit mode. Styled in `app.tcss` by
  type. Used on `SpecScreen`.
- `described_button.py` — `DescribedButton(HorizontalGroup)`, a `Button` with
  a `.fill-width` `Static` description (markup or `Content`) beside it. The
  button carries `.field-label` for its width and gap, plus the caller's
  `button_classes` (a sequence, e.g. `["secondary"]` for the `$secondary`
  button primitive). It posts the `Button`'s own `Pressed`; a screen matches
  it by the group's id, `@on(Button.Pressed, "#sync-bones Button")`. Used on
  `SpecScreen`.
- `button_input.py` — `ButtonInput(HorizontalGroup)`, `EditableField`'s
  layout with a `Button` (`.field-label`) in place of the label, beside a
  `.fill-width` `Input` showing `placeholder`. `variant` is the button's
  Textual variant. With `unlock_text`, the button stays disabled until the
  Input matches it exactly. It posts the `Button`'s
  own `Pressed`, so a screen matches it by an ancestor's id (`#override
  Button`). Used in `OverrideConfirmModal`.

- `split_row_option_list.py` — `SplitRowOptionList(OptionList)`, an
  `OptionList` built from `ListOption(label, value, detail, detail_style,
  label_style, row_style)` entries: a separator between rows, the option id is
  `value`, and a `detail` renders `(detail)` in `detail_style` (default
  `$secondary`) against the right edge while the label truncates to fit.
  `label_style` styles the label. `row_style` (e.g. a background) sits under
  both across the full row, so a row with one is a single truncated line even
  without a detail. `delimiter` colors each label's text after its last occurrence
  `$primary`. `set_entries` replaces every row. Shows `enter Select` and
  `↑↓/jk Move` in the footer. `readonly` (a reactive, also a constructor
  arg) makes it unfocusable (blurring it if focused) and ignores clicks, but
  keeps mouse-wheel scrolling, which `disabled` would block. Used by `OptionListContainer`, one per tab, and
  by `SpecScreen`'s `#required-bones`. Given no tabs, `OptionListContainer`
  shows one `+` tab. When its config sets `empty_text`, that tab holds one
  `readonly` row of it in `$secondary`. `.text-center` centers the row,
  because an option's text follows its list's `text-align`, and `.muted`
  dims it.
- `diffs_list.py` — `DiffsList(SplitRowOptionList)`, an always-`readonly`
  git-style diff built from `Diff(added, label, detail, detail_style)`
  entries; `set_diffs` replaces them. It shows only what changed, as
  `ListOption`s. An addition is `+ label` in bold `$primary` with its detail
  in `detail_style` (default `$secondary`), on `$success 50%`. A removal is
  `- label` in bold `$text-muted` with its detail always in `$text-muted`, on
  `$error 50%`. Option ids are `+label` / `-label`, so a bone can be both.
  Used in `SpecScreen`'s Sync Bones `ConfirmModal`.
- `app_footer.py` — `AppFooter(Footer)`, the footer `Layout` composes: the
  bindings, then a `BlenderStatusLabel` that `watch`es the app's
  `blender_status`. `Footer` recomposes on every bindings change, so the label
  is rebuilt each time and must read app state on mount, never hold its own.
  `blender_label(status)` renders `○ Blender` (probing), `✗ Blender` (not
  detected), or a dot plus `Blender <version>`: `$success` running,
  `grey` not running, the version always `grey`. While running it's followed
  by a `grey` `(bridge v<version>)` or, with no `bridge_version`, an `$error`
  `(bridge not found)`; not running shows no bridge part. Not `$text-muted`: that's
  `auto 60%`, a fade that doesn't stand out against the footer.
  `BlenderStatus(version, running, bridge_version)` is the app's state;
  `version` `None` means not detected, `bridge_version` `None` that the
  add-on didn't report one (the app asks it via `fetch_version` only while
  Blender is running). No styling of its own: colors are theme variables in
  markup, and the `.align-right` primitive puts it against the command
  palette key (a second `dock: right` would overlap that key).

## Conventions
- **A widget never navigates.** It names where it leads (`target`) and posts a
  message; the hub screen handling that message owns `push_screen`. This is what
  keeps a card reusable by any future hub screen and keeps the pushes in one
  place.
- Messages are nested classes on the widget, so Textual derives the handler name
  from the qualname (`SectionCard.Opened` → `on_section_card_opened`).
- Styling lives in `app.tcss` keyed off the classes the screen assigns, not in
  `DEFAULT_CSS` here — a reusable widget shouldn't dictate how each screen
  wants it to look.
