# model_meta/tui/screens/

Full-page Textual `Screen` subclasses. Each screen is one landing view or page
in the app (analogous to a route in a web app).

## Contents
- `dashboard.py` — `DashboardScreen`, the landing view **and navigation hub**.
  Renders three stacked sections — **Specs → Models → Godot**. Blender is not
  a section: its status lives in the app footer. The
  two configured anchors each carry a live existence/validity marker; **Specs
  is config-free** — it reads no settings and renders a muted `#specs-value`
  line with no `✓`/`✗`, because its location is a path convention
  (`app.specs_dir`) rather than a configured anchor, so there is nothing to
  validate. That line is a live count (`No specs yet` / `N specs`) from
  `specs.store.count` — a single-directory glob with no parsing, so it runs
  inline in `compose` like the other cards' `is_dir()`. `on_screen_resume`
  rebuilds `#specs-list` (`_refresh_specs`) and rescans the models: a screen
  or modal above may have deleted a spec or cleared links, a pop does not
  recompose, and a full `recompose` would re-trigger the Godot scan on every
  `escape`. The Models section renders **one row per configured directory**, in
  stored order, each with its own independent marker. With no directories it
  shows one unfocusable `Add a model directory` row (the container's
  `empty_text`), leaves out the new-spec controls (a spec needs a directory's
  namespace), and `_active_directory` is `None`. A blank Godot root skips the
  Godot scan, since `Path("")` is the cwd. It reads
  `self.app.settings` (app-level state) and never touches TOML or the filesystem
  beyond cheap stats: Models existence via `is_dir` and the Godot root via
  `settings.godot.state()`, both inline. The one
  filesystem *walk* — the Godot project count — runs in a `@work` worker
  (`asyncio.to_thread(godot.find_projects)`) showing "Scanning…" until it
  returns (zero projects is a valid `0`). It `watch`es the app's `settings`
  reactive and `recompose`s on change, so a config change refreshes the view
  without a restart. When `self.app.settings is None` (corrupt config) it
  shows a `#setup-prompt` (`Config unreadable.`) in place of the two
  config-derived sections — prompt first, with the Specs card below it.
  **Navigation:** each section is a focusable `SectionCard` (see
  `../widgets/CLAUDE.md`); `down`/`j` → `app.focus_next` and `up`/`k` →
  `app.focus_previous` step through them (wrapping at both ends), and `enter` on
  a card posts `SectionCard.Opened`, which `on_section_card_opened` turns into a
  `push_screen(target)`. The cards are the screen's **only** focus stops — a
  test asserts the chain is exactly the three sections, because anything else
  focusable here is a widget the user has to arrow past. `_focus_section()`
  focuses the first section on mount and, critically, **re-focuses the same
  section after `recompose()`**: a config edit tears down every widget, so
  without the save-and-restore the user's highlight silently jumps to the top
  after saving. With no valid config Specs is the only card, so the navigation
  keys act on it alone and the footer still advertises `enter Open`. Future
  work adds live validation results from a Blender-polling worker.
  **`x` (Clear link):** `check_action` shows it only while a linked
  `#models-list` row (one in `_linked_models`, filled by `_scan_models`) is
  highlighted in a focused `OptionList` (`_focused_path`);
  `OptionHighlighted` on either list refreshes the bindings. `action_clear_link` runs a
  `@work(exclusive=True, group="clear-link")` worker that loads the model's
  results file (an unreadable one is an error notice) and `push_screen_wait`s a
  `ConfirmModal` asking `Clear spec for <model>?`. Its details are one `$accent`
  "reversible" note. Yes runs `delete_spec_modal.clear_links` on it and
  rescans the models. A results file with no
  `spec` counts as unlinked: `results.linked_specs` leaves it out, and `_open_model`
  asks for a spec (`LinkSpecModal`) and saves it on the reloaded file, so the
  overrides stay.
  **New spec:** inside `#config-panel`, under the lists, `#new-spec-hint` names
  the active `#specs-list` tab's namespace (its models directory's name),
  updated on `TabActivated`. `#add-spec` is disabled while
  `#new-spec-name-input` is blank. Add checks `naming.validate`, writes
  `specs_store.create` with the normalized name, clears the Input and rebuilds
  `#specs-list` (`_refresh_specs`). It never opens the spec. A bad name, a
  duplicate or an `OSError` is an error notice and keeps the text.
  **Namespaces:** each `#specs-list` tab lists `_specs_dir(models_dir)`
  (`app.specs_dir / naming.namespace(models_dir)`). Add writes into the
  active tab's folder, `enter` opens `SpecScreen` with that tab's models
  directory, and opening a model lists and resolves specs from the
  `#models-list` tab's namespace (`_active_directory`). Results files live
  in `_results_dir(models_dir)`, the same folder name under
  `app.results_dir`: the models scan, `x`, `d` and opening a model all use
  the namespace of the tab they act on.
  **`d` (Delete spec):** shown only while a `#specs-list` row is highlighted
  in a focused `OptionList`. A `@work(exclusive=True, group="delete-spec")`
  worker runs `confirm_delete_spec` (see `delete_spec_modal.py`) with the
  active `#specs-list` tab's models directory, then refreshes `#specs-list`
  when the spec is gone.
- `spec_screen.py` — `SpecScreen(path, models_dir)`, a `Layout` page for one
  spec, pushed by `enter` on a row of the dashboard's `#specs-list`, with
  that tab's models directory (the spec's namespace). Not in `SCREENS`.
  Titled `Spec > <stem>`. `compose_body` reads the spec once via `Spec.load`
  and hands each section its part. **Armature Configuration:** an
  `ArmatureSection` (`../widgets/spec_screen/`), bound to `editing`,
  `bridge_connected`, `open_file` and `scene_armatures`. It holds the
  `#armature-name` `EditableField`, then, under a Required Bones
  `SubSectionHeading`, a `#required-bones` `SplitRowOptionList` listing every
  `required_bones` bone in file order with its parent on the right, or
  `(none)` in `$text-muted` for a root. With a blank armature name it's one
  bold `$error` `No armature set` row instead. It's rebuilt after each save
  and sync. `.max-five-rows` caps it at five rows, and more rows scroll. It is
  `readonly` outside edit mode. Selecting a bone does nothing yet. Each root category (Armature
  Configuration, Mesh Roles, Materials, Modifiers) starts with a
  `SectionDescription`, and the sections sit one line apart (see
  `../widgets/spec_screen/CLAUDE.md`). **Mesh Roles:** a `MeshRolesSection`, bound to
  `editing`, `bridge_connected`, `open_file` and `scene_meshes`. It holds an
  `#add-role` `ButtonInput` (enabled only in edit mode), then a `.gap-between`
  `#mesh-roles` with one `RoleGroup` per role in file order, a line apart.
  **Add Role** trims the name and checks
  `mesh_roles.validate_name` against a fresh load, then refuses a name whose
  `naming.kebab` matches an existing role's (their tables would share an
  id). A problem is an error toast and keeps the text. Otherwise it writes
  an empty role through `store.add_mesh_role`, mounts its group at the end
  of `#mesh-roles` and clears the Input. Each group is a heading row (a `.role-name` `Role` `EditableField`
  holding the name, enabled only in edit mode, then an `error`-variant
  `.delete-role` `DELETE` button on the right), an `.add-meshes` `Add Mesh`
  button, then a `#mesh-role-<kebab name>` `DataTable` of the role's meshes.
  Both buttons are enabled only in edit mode. A handler finds its role
  through the button's or table's `RoleGroup` ancestor. **Delete role:** `DELETE` runs the
  `@work(exclusive=True, group="delete-role")` worker, which
  `push_screen_wait`s a `ConfirmModal` titled `Delete Role`.
  Yes calls `store.delete_mesh_role` (an error is an error toast) and removes
  the role's group. The table's columns are (`mesh`, `vtx_grp`, `weight`,
  `material_slots`). `.five-table-rows` holds it at
  five rows tall, even when empty, and more rows scroll. An unset `vtx_grp` or `weight`
  shows `<not set>` in `$accent`. **Add meshes:** `Add Mesh` runs the
  `@work(exclusive=True, group="add-meshes")` worker. With the bridge down or
  Blender busy it toasts and stops, like Sync Bones. Otherwise it
  `push_screen_wait`s a `ConfirmModal` titled `Add meshes`, with Sync Bones'
  heading (`_scene_heading`) plus a `Role` line (`$secondary`, as in the
  role's heading row), a `.max-ten-rows` `PickList` of every scene
  mesh, and **Cancel** / **Save**. Meshes already in the role are locked. A
  mesh in other roles stays pickable, with `N other role(s)` on the right.
  Save appends the picked meshes as `RoleMesh(mesh, weight=DEFAULT_WEIGHT)`
  entries, leaving only `vtx_grp` to set, through
  `store.update_mesh_role`, skipping any the file already lists, and
  refreshes that role's table. **Edit mesh:** each table is a row-cursor
  `DataTable`. Outside edit mode a row can be
  moved to but selecting it does nothing; in edit mode selecting a row runs the
  `@work(exclusive=True, group="edit-mesh")` worker, which reloads the spec,
  finds the entry by the row's mesh name (gone is an error toast) and
  `push_screen_wait`s a `RoleMeshModal` with the same heading as Add meshes
  (`_role_heading`). On Save, it swaps the modal's `edited` entry in for the
  one with the original name, through `store.update_mesh_role`. A mesh gone
  from the file, or a rename onto another mesh in the role, is a
  `ValueError` and an error toast. Then it refreshes that table.
  **Sync Bones** (`ArmatureSection`): under the list, a
  `#sync-bones` `DescribedButton` (a `secondary` button, enabled only in
  edit mode) runs the
  `@work(exclusive=True, group="sync-bones")` worker. Each check that fails
  shows a toast and stops, in this order: the bridge is down (error), Blender
  is busy (warning), the spec can't be read, it has no armature name, or the
  scene has no armature by that name. If `parenting.changes` between the spec
  and the scene's bone → parent map is empty (order ignored), an information
  toast (`$success`) says nothing changed. Otherwise it `push_screen_wait`s a
  `ConfirmModal` titled `Sync Bones`, with the open file's name (`$secondary`)
  and the spec's stem (`$primary`) in its heading, the changes as a
  `.fill-width` `DiffsList` (a root's parent is `(none)` in `$text-muted`)
  capped at ten rows by `.max-ten-rows`, so the list scrolls instead of the
  modal body,
  and **Decline** / **Accept** buttons. Accept writes `parenting.from_parents` of that map through
  `store.replace_required_bones` and refreshes `#required-bones`.
  **Materials:** after Mesh Roles, a `SectionDescription` with nothing under
  it yet. **Modifiers:** a `ModifiersSection` (`../widgets/spec_screen/`),
  bound to `editing`. It holds a `$primary` `SectionDescription`, then a
  `#reset-modifiers` `DescribedButton` (**Reset to Defaults**, `secondary`,
  enabled only in edit mode), then one `SubSectionHeading` per `modifiers.LISTS` key (`required.skinned_meshes`,
  `allowed`, `warn`, `fail`), each over a `.columns` split. On the left is a
  `.max-five-rows` `#modifiers-<key>` `SavedPickList`, `readonly` outside
  edit mode. On the right is a `.panel` `VerticalScroll` capped by the same
  class, holding `#modifiers-<key>-panel`. It shows up to three groups, each
  only when it has names: a bold heading (`Saved:` `$success`, `Unsaved:`
  `$warning`, `Unsaved Removals:` `$error`), then its names one per line as
  `- NAME` in the default text color. With no groups it shows
  `No modifiers` in `$text-muted`. `_modifier_order` holds
  the rows, `modifiers.choices` of the spec as read. The three levels list
  every row. A row picked in another level is `locked`, and each row's
  detail names its live level (`level: warn`), from `modifiers.level_of`.
  Unpicking a saved row releases it to the other levels at once. The
  required list offers only the live `allowed` picks. Each
  `SavedPickList.Changed` re-runs `_refresh_modifiers` (rows, locks and
  panels for all four), then bubbles to the screen for `has_edits`. On Save,
  the section's `save()` runs after the fields, writing only when a list has
  edits. It writes
  `modifiers.apply(mods, picks)` through `store.update_modifiers`, which
  drops required names not picked in `allowed`, then reloads and
  `mark_saved`s each list with what the file holds. A failed write is an
  error toast and stops the save. Discard `revert`s the lists too.
  `_selections(picked, saved)` builds a panel's text and
  `_selections_panel` its `.panel` scroller. **Reset to Defaults:** runs
  the `@work(exclusive=True, group="reset-modifiers")` worker, which
  `push_screen_wait`s a `ConfirmModal` titled `Reset Modifiers` with
  **Cancel** / **Confirm**. Its question is bold `$warning` with the spec's
  stem in `$primary`. The details are a paragraph saying the defaults keep
  Godot exports compatible and can't preserve conflicting configurations,
  then each list's `SubSectionHeading` over a panel built by
  `_reset_selections(saved, defaults, key)`, where `saved` is the spec file
  as read and ignores unsaved picks. A list that doesn't
  `_differs_from_defaults` (names compared, order ignored) shows `No change`
  in `$text-muted`, and any other list shows `_selections(defaults, saved)`.
  When no list differs, no modal opens: an information toast says the
  Modifiers settings already match the defaults, like Sync Bones' no-change
  toast. Confirm writes `schema.default_modifiers()` at once
  through `_write_modifiers` (shared with Save), which leaves every list
  showing the file, drops unsaved picks and posts `SpecSection.EditsChanged`.
  **Edit mode:** the fields start `disabled`; `e`
  (**Edit**, shown only outside edit mode) sets `editing`, which enables
  every field and focuses the first. Each field's `EditsChanged` recomputes
  `has_edits` (any field or modifier list has edits), and `check_action` shows `ctrl+s`
  (**Save**) only while editing with edits. Not `s`, which a focused Input
  takes as text. Save refuses if any edited field is invalid, then each
  `SpecSection` saves in page order, and the page stays in edit mode.
  `ArmatureSection` writes a trimmed `#armature-name` through
  `store.update_armature` and `mark_saved`s it. `MeshRolesSection` renames
  the role of each edited `.role-name` field: the new name gets Add Role's
  checks against the other roles, `store.update_mesh_role` writes it, and
  the `RoleGroup` is rebuilt in place (a mounted table's id can't change).
  The first failure is an error toast and stops the save. `ctrl+e` (**Stop editing**,
  shown only while editing; not `e`, which a focused Input takes as text)
  leaves edit mode, as does `escape` while editing; `escape` outside edit mode
  leaves the page. Leaving with no edits just clears `editing`, and with
  edits a `@work(exclusive=True, group="confirm-discard")` worker
  `push_screen_wait`s `ConfirmModal("Discard unsaved changes?")`: Yes
  `revert`s every `SpecSection` and leaves edit mode, No keeps editing.
  **`d` (Delete spec):** shown only outside edit mode. A
  `@work(exclusive=True, group="delete-spec")` worker runs
  `confirm_delete_spec` with `models_dir` and its namespace's results
  folder, and pops back to the dashboard once the spec is gone.
  **Connected file:** `compose_heading` shows a `#connected-file`
  `LabeledField`. On mount the `@work(exclusive=True, group="blender-scene")`
  worker `_follow_scene` runs `subscribe_armatures` and `subscribe_meshes`
  (an empty plan: only the mesh list) in one `asyncio.TaskGroup`, each
  through `_follow(messages, keep)`. Each `OpenFile` sets `bridge_connected`
  and `open_file` and clears that subscription's data only. `Armatures`
  sets the `scene_armatures` reactive (`None` while busy) for Sync Bones,
  and each `MeshReport` sets `scene_meshes` for Add meshes. They're
  reactives so sections can `data_bind` them. `_from_scene(data)`
  gives either one, or `None` after the down/busy toast. It shows the path in `$secondary`, not
  `$primary`: `$primary` marks a direct link, and this is only the file Blender
  has open now, not the spec's own model (spec creation can build from
  whatever scene is open). It shows `Unsaved file` for a never-saved `None`,
  or `Not connected` once a
  `BridgeError` ends the worker. Like the model report, it re-runs the worker
  when the app's `blender_status` reports Blender running with a
  `bridge_version` and no bridge is connected.
- `model_report.py` — `ModelReportScreen(model, spec_path, results_path)`, a
  `Layout` page for one model (its `.blend` path) against its spec, pushed by
  the dashboard's Models section once the model's results file names a valid
  spec. Not in `SCREENS`. Titled `Model Report > <model name>`, with a
  description saying it updates on each Blender save or load. Its
  `compose_heading` shows `Spec` (the spec file's name) and `File Path`
  (`#file-path`) as `LabeledField`s, so they stay put while the body scrolls.
  The body is `Reports` (`widgets/model_report/`), which holds an
  `ArmatureReport` and a `MeshRoleReport`, each given its part of the spec and
  of `results`. A report isn't shown while its result is `None` (an unreadable
  results file, or a check never run). The spec is read inline in
  `compose_body`; one `Spec.load` rejects gives an empty spec.
  **Results:** the loaded file is the `results` reactive, read in
  `compose_body`. `Reports.results` is `data_bind`-ed to it and recomposes on
  each change, so a check's first save shows its report without reopening.
  `watch_results` also publishes it on `results_changed`, a Textual `Signal`.
  **Overrides:** nothing on the page calls these yet. `texture_maps(role)` gives a role's spec `texture_maps`.
  `add_texture_map_override(role, override)` appends one.
  `replace_texture_map_override(role, old, new)` swaps the first one equal
  to `old` in place, and `delete_texture_map_override(role, override)`
  removes it (both `_swap_override`). All go through `_change_overrides`,
  then `_update`, which loads the file
  right before. A role left with no overrides is dropped from the file. An
  override no longer in the file is a `ValueError`, so the error notice
  shows and nothing is written. Each then re-runs `_check_mesh_roles` on
  `_report`, the last report checked on the model's file, so the results and
  `expected` names change without a Blender save. A fresh scene query would
  pick up unsaved edits; the report keeps every result tied to the last save.
  With no report yet, the override is only saved, and a notice says it's
  checked when Blender next saves.
  **Connection:** on mount, the
  `@work(exclusive=True, group="blender-check")` worker runs both
  `core.blender_bridge` subscriptions in one `asyncio.TaskGroup`, each through
  `_follow(messages, check)`: `subscribe_armatures` with `_check_armature`,
  and `subscribe_meshes(partial(mesh_roles.plan, roles, materials))` with
  `_check_mesh_roles`. Each message sets `bridge_connected` and
  `blender_running`. Each `OpenFile` sets
  `wrong_file` unless its path is the model (`Path.samefile`, so a symlink or
  a case difference still matches; a never-saved `None` or a missing file is
  wrong). A connection's results are checked only once that connection's
  own `OpenFile` has confirmed the model is open. The armature check stores
  `checks.armature.evaluate(armature, armatures)` with the spec's `Armature`.
  The mesh check stores `checks.mesh_roles.evaluate(roles, materials,
  report)` and `checks.materials.evaluate`, then `checks.modifiers.evaluate`
  over those roles: the root `modifiers` and each role entry's. A report with no `modifiers` (an add-on before 0.4.0) saves the
  roles alone and keeps the stored modifier results. Both go
  through `_save(**fields)`, a `replace` passed to `_update(change)`: load
  right before, apply `change`, save only when something changed (other keys
  kept), then set `results`. A failed load or save is an error notice and
  returns `False`, and `results` keeps the stored results. A
  `busy` `None` armature list checks nothing. With the wrong file open,
  results are ignored and nothing is written.
  When either subscription raises `BridgeError` (unreachable or dropped), the
  `TaskGroup` cancels the other, `bridge_connected` and `wrong_file` reset (`results`
  keeps the stored results), and the worker falls back to the **Manual Mode**
  check: `BlenderConnection.is_running` via `asyncio.to_thread`, which only
  asks whether Blender is running. The `is_refreshing` reactive is `True`
  while connecting or checking. Every watcher is `NoMatches`-guarded.
  `#file-path` shows the model's path from its models directory's name
  (`.../<dir>/...`), then `(Wrong file open)`, `(Connected)`, `(Bridge not
  found)` (running, no bridge) or `(Blender inactive)`, nothing before the
  first check. The screen watches the app's `blender_status` and re-runs the
  worker once Blender runs with a `bridge_version` and no bridge is connected,
  so starting Blender reconnects on its own.
- `texture_map_override_modal.py` — `TextureMapOverrideModal(role, meshes,
  maps, existing=None)`, a `ModalScreen[TextureMapOverride | None]`. Nothing
  opens it yet. It shows
  a `#override-meshes` checklist of `meshes` (all checked), a
  `#override-maps` checklist of the role's maps (none checked; focused), and
  a `#override-name` Input. With `existing` (an edit), the title reads `Edit
  shared texture maps in <role>`, only its meshes and maps are checked, the
  name is prefilled, and any of its maps no longer in `maps` are listed
  after them so a save keeps them. A live `#override-preview` lists the `Expected:`
  filenames. Enter in the Input or **Save** checks, in order: at least two
  meshes, at least one map, a non-blank name (trimmed), and no `/` or `\`.
  The first problem shows in `#override-status`, and the modal stays open.
  Otherwise it returns the override, with meshes and maps in their listed
  order. `escape` returns `None`. Writes nothing. Its body is a
  `VerticalScroll`, so Save stays reachable in a short terminal. Own
  `Footer`, `q` shadowed. Never name a method `_name` here: `DOMNode` keeps
  the widget's name there.
- `link_spec_modal.py` — `LinkSpecModal(model_name, specs)`, a
  `Modal[str | None]` titled `Link <model> to a spec…`: a `.max-five-rows`
  `OptionList` of the given spec names. Returns the chosen name, or `None` on
  `escape`. The caller loads and filters `specs`, so the modal does no I/O.
  With no specs it shows `#no-specs` and only `escape` works. Writes nothing.
- `confirm_modal.py` — `ConfirmModal(question=None, details=(), *,
  heading=(), config=ConfirmModalConfig())`, a `Modal[bool]`.
  `ConfirmModalConfig(modal_title="Confirm", labels=("No",
  "Yes"), confirm_text=None)`. Yes is built from the `YES_VARIANT`
  (`"default"`) and `YES_CLASSES` (`"secondary"`) class attributes, which a
  subclass overrides to restyle it at compose time. No is `$panel`
  (`#confirm-no` in `app.tcss`). No carries
  `.field-label` for the one-column gap before yes. `heading` widgets go in the modal's heading. The
  body is one `.centered` group: the question if given (a `str` renders with
  `markup=False`; pass `Content` to style it), the `details` widgets, a
  `.fill-width` `#confirm-input` when `confirm_text` is set, then the no and
  yes buttons, `left`/`right` between them. Each child spans the width and
  centers its own content: a `Static` its text, a `HorizontalGroup` its
  buttons (`.centered` in `app.tcss`). A lone button goes in a
  `HorizontalGroup` so it centers. Focus starts on the Input, else on the
  first focusable `details` widget or descendant of one (Add meshes'
  `PickList`, `RoleMeshModal`'s `mesh` Input), else on no; `MOVE` steps
  through them. Yes is enabled only
  while `_can_confirm()`: the Input matches `confirm_text` exactly, or there
  is none. `_sync_yes()` reapplies it. Yes → `True`; no or `escape` →
  `False`. Writes nothing.
- `override_confirm_modal.py` — `OverrideConfirmModal(question=None,
  details=(), *, find_override, config)`, a `ConfirmModal` whose yes is also
  blocked by an `Override(note, label, phrase, run)`. `compose_body` wraps
  the base body in a `#confirm-prompt` group, hidden at compose time, under
  an `#override-scan` `LoadingIndicator`. While a worker runs `find_override`
  in a thread, only the indicator shows and nothing is focused. `None`
  shows the prompt with yes unblocked. An `OSError` is an error notice and
  shows the prompt with yes and `#confirm-input` blocked, since no one can
  tell whether anything links. An `Override` keeps the prompt hidden and
  mounts a `#override` `.panel` in `.modal-body` instead: the `note`
  (`.text-center`), then a `ButtonInput` whose `error`-variant button is
  `label` and whose Input shows and unlocks on `phrase`, so `escape` is the
  only way out until it's cleared (`_sync_lock`). Focus moves to the phrase
  Input. Pressing the button calls `run`. When `run` returns `True`, the
  panel is removed, the prompt shows, and only the base checks gate yes.
  Writes nothing itself.
- `role_mesh_modal.py` — `RoleMeshModal(entry, taken, bones, *, heading=())`, a
  `ConfirmModal` titled `Edit mesh` with **Cancel** / **Save**, for one
  `RoleMesh`. Its details follow JSON key order: a `#mesh` `EditableField`
  (not blank, not in `taken`, the role's other mesh names), then a `vtx_grp`
  `SubSectionHeading` over `#vtx-grp`, a `.max-five-rows` `SinglePickList` of
  `bones` (the spec's `required_bones`, passed by `SpecScreen`). Godot drives
  a vertex group with the bone of the same name, so the picked bone's name is
  the `vtx_grp`; nothing picked leaves it unset. A saved `vtx_grp` that isn't
  a required bone is listed last, picked, with `not a required bone` on the
  right, so Save keeps it. With no bones and no saved value it's one
  `readonly` `No required bones` row instead. Then a `#weight` `EditableField`
  that only accepts typing within 0 to 1 (`mesh_roles.WEIGHT_TYPING`) and
  prefills `DEFAULT_WEIGHT` when the weight is unset. Blank is invalid, so Save
  always writes a weight (`mesh_roles.parse_weight`). Then a
  `material_slots` `SubSectionHeading` over `#material-slots`: one
  `RemovableField` per slot, labeled `Slot N`, then an `Add` `ButtonInput`
  (`#add-slot`). Add refuses a blank or repeated name with an error toast,
  otherwise mounts a new `RemovableField` above it holding the name, shown
  `-unsaved`. `-` removes its field and renumbers the rest. Save is enabled
  only while every `LabeledInput` is valid and the slot names are unique;
  each `Input.Changed` re-checks. On Save, its own `#confirm-yes` handler runs
  before `ConfirmModal`'s and keeps the trimmed values in `edited` (with
  `extra` kept), because a popped modal's widgets can't be queried. Writes
  nothing.
- `delete_spec_modal.py` — `DeleteSpecModal(spec, results_dir, models_dir)`
  (`results_dir` is the namespace's results folder, not `app.results_dir`),
  an `OverrideConfirmModal` whose `confirm_text` is the spec's stem, whose
  yes is an `error`-variant button (`YES_VARIANT`, no `YES_CLASSES`), and
  whose question `Delete spec <stem>?` is bold `$warning` with the stem in
  `$primary`. Its `find_override` only looks inside `models_dir` (the spec's
  namespace): `discovery.find_blend_files` there, then `results.linked_specs`
  for the results files naming the spec. A missing directory finds none. When
  there are any, it returns an `Override` whose note starts with a bold
  `Delete blocked:`, with the label `Clear links`, the phrase `CLEAR <n>
  LINKS`, and `clear_links` over them as `run`. `clear_links(app, paths)`
  saves each results file's `unlink()`, stopping with an error notice at the
  first failed load or save; the dashboard's `x` uses it too.
  `confirm_delete_spec(app, spec, results_dir, models_dir)` runs the whole
  flow from a worker (dashboard `d`, Spec screen `d`): it `push_screen_wait`s
  the modal, and on yes calls `specs_store.delete`. A file already gone is an
  information toast (`<name>.json was already deleted.`), any other `OSError`
  an error notice. It returns `True` once the file is gone. The caller
  refreshes its own view.

## Conventions
- One screen per file, named `<Name>Screen`. The value-returning screens are the
  deliberate exceptions — `ConfirmModal`, `OverrideConfirmModal` and
  `DeleteSpecModal` are
  flows that return a result, not landing views, and are named for what they are.
  Every `*Modal` subclasses `templates.modal.Modal`, so it floats over the
  screen that opened it instead of replacing it.
- Register landing screens in `ModelMetaApp.SCREENS` and navigate with
  `push_screen` / `pop_screen`; push value-returning screens with
  `push_screen_wait` from inside a `@work` worker.
- **Keep slow/blocking work out of the event loop and out of the screen.** No
  screen owns a `subprocess`, a filesystem *walk*, or TOML: they call the
  `core` (`BlenderConnection.probe`, `GodotConnection.find_projects`), and
  `models` (`discovery.find_blend_files`) categories inside Textual `@work`
  workers (via `asyncio.to_thread`) so the UI never freezes; the app, not the
  screen, persists results. Cheap inline stats (`is_dir`, `mkdir`) and the fast
  `BlenderConnection.candidates()` prefill are fine.
- **A worker that writes to widgets must tolerate them being gone.** A
  recompose or a `pop_screen` can land while the scan is in flight, so every
  post-scan `query_one` is guarded against `NoMatches` (see `dashboard.py`'s
  `_scan_godot` and `_scan_models`). Pair that with
  `@work(exclusive=True, group=…)` so a rescan cancels its predecessor rather
  than racing it.
- **A detail screen reads app-level state, it does not take constructor args.**
  That is what keeps every screen pushable by name from `SCREENS`. Detail
  screens assume `self.app.settings` is valid: the dashboard only links to the
  config-derived pages when it is, so they carry no `None` fallback.
  `spec_screen.py` and `model_report.py` are the named exemptions: they are *per spec* (or per model), with no app-level "current spec" to read, so they take
  the spec as a constructor argument and are **not** registered in `SCREENS`. Adding a
  `current_spec` to app state would be persisting a selected spec, which nothing
  asks for. The rule's purpose holds because nothing in `SCREENS` names them.
- **Spec screens read with `Spec.load(self.path)` and write through
  `specs.store`.** They load fresh for each read and never hold a `Spec` to
  save later, so a hand edit made while the screen is open is never
  overwritten.
- **Screens read `self.app.specs_dir`, never `config.paths` directly** — the
  same rule that keeps them off `self.app._config_path`. It also means
  `$MODEL_META_CONFIG` needs no sibling `$MODEL_META_SPECS`: point the
  config somewhere and the specs follow.
- **Bind one key per `Binding`, not comma-joined keys, whenever the footer
  matters.** Textual expands `Binding("down,j", …)` into a separate binding per
  key, each carrying the same `description` and `key_display` — so a shown pair
  draws its footer entry twice. Bind the aliases separately with `show=False`
  and let one entry speak for the action. The list-navigation set is
  `tui.bindings.MOVE`; spread it (`*MOVE`) rather than copying it.
- A screen that must not honor the app's global `q`-quit binding shadows it with
  its own `q` binding (a hidden no-op action). A focused `Input` already swallows
  a typed `q` as text, but a focused `Button` would let `q` bubble to the app —
  the screen-level binding closes that gap regardless of what holds focus.
