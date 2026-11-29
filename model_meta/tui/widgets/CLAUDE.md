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

- `field_summary.py` — `FieldSummary(Vertical)`, one spec root field on the
  spec detail screen: `title` becomes the `border_title`, `rows` (a tuple
  of `(label, value)`) render as `label: value` lines, a value of
  `(key, value)` pairs renders as `label:` with each pair indented beneath it
  (`.field-row-child`, for a nested JSON object), and `items` (a tuple of
  strings) are numbered `1). ` (right-aligned) and fill side-by-side
  `.field-column`s of `COLUMN_LENGTH` (10), top to bottom; `empty` shows when
  both are empty. Display-only — no
  focus, bindings, or messages. It earns its place by repeating once per root
  field on the same screen. `rows` is a `recompose=True` reactive for
  `FixPanel`'s reason, and rows use `markup=False` because values come from
  the spec file (`rich.markup.escape` misses uppercase tags like `[L]`).
- `field_list.py` — `FieldList(VerticalScroll, can_focus=True)`, one spec
  field's contents shown read-only on the armature, mesh-roles, mesh-role and
  modifiers forms.
  `title` becomes the `border_title`; `lines` (a tuple of `(text, depth)`)
  render as `.field-list-row`, depth 1 also `.field-list-child`; `empty` shows
  as `.field-list-empty` when there are none. `enter` or a click posts
  `FieldList.Selected` (`control` is the list), so the screen opens the
  editor. Arrow keys scroll. `lines` is a `recompose=True` reactive and rows
  use `markup=False`, both for `FieldSummary`'s reasons.
  **Opt-in cursor** (`cursor=True`): up/down move `highlighted` over the
  items (depth-0 lines; a depth-1 line belongs to the item above), clamped
  when `lines` change and kept in view; that row gets
  `.field-list-highlighted`, and a click highlights the clicked row's item.
  `Selected.index` is the highlighted item, `None` without a cursor or items.
  On: `#role-list`, `#bone-list`, `#role-fields` and `#modifier-fields`.
  **`marked`** (a frozenset of *line* indices, so a child line can be marked
  alone) adds `.field-list-marked` to those rows. Assigning `lines` clears it,
  so set it after them. On: `#parenting-list`, `#role-list` and
  `#role-fields`.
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

- `split_row_option_list.py` — `SplitRowOptionList(OptionList)`, an
  `OptionList` built from `ListOption(label, value, detail)` entries: a
  separator between rows, the option id is `value`, and a `detail` renders
  `(detail)` in `$secondary` against the right edge while the label truncates
  to fit. `delimiter` colors each label's text after its last occurrence
  `$primary`. `set_entries` replaces every row. Shows `enter Select` and
  `↑↓/jk Move` in the footer. Used by `OptionListContainer`, one per tab.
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
  wants it to look. (`SetupWizard`'s `DEFAULT_CSS` is screen-local layout, a
  different case.)
