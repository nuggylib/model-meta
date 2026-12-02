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
  stored order, each with its own independent marker (the schema and the wizard
  both enforce at least one, so there is no empty state). It reads
  `self.app.settings` (app-level state) and never touches TOML or the filesystem
  beyond cheap stats: Models existence via `is_dir` and the Godot root via
  `settings.godot.state()`, both inline. The one
  filesystem *walk* — the Godot project count — runs in a `@work` worker
  (`asyncio.to_thread(godot.find_projects)`) showing "Scanning…" until it
  returns (zero projects is a valid `0`). It `watch`es the app's `settings`
  reactive and `recompose`s on change, so editing config via `--setup` refreshes
  the view without a restart. When `self.app.settings is None` (absent/corrupt
  config) it shows a "run `model-meta --setup`" prompt in place of the two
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
  duplicate or an `OSError` is an error notice and keeps the text. Specs
  aren't namespaced on disk yet, so every spec lists under the first tab.
  **`d` (Delete spec):** shown only while a `#specs-list` row is highlighted
  in a focused `OptionList`. A `@work(exclusive=True, group="delete-spec")`
  worker runs `confirm_delete_spec` (see `delete_spec_modal.py`) with the
  active `#specs-list` tab's models directory, then refreshes `#specs-list`
  when the spec is gone.
- `spec_screen.py` — `SpecScreen(path)`, a `Layout` page for one spec, pushed
  by `enter` on a row of the dashboard's `#specs-list`. Not in `SCREENS`.
  Titled `Spec > <stem>`. The body is `EditableField`s (so far
  `#armature-name`, under Armature Configuration), read once via `Spec.load`
  in `compose_body`. Below it, under a Required Bones `SubSectionHeading`, a
  `#required-bones` `SplitRowOptionList` lists every `required_bones` bone in
  file order with its parent on the right, or `(none)` in `$text-muted` for a
  root. With a blank armature name it's one bold `$error` `No armature set`
  row instead. It's rebuilt after each save and sync. `.max-five-rows` caps it
  at five rows, and more rows scroll. It is
  `readonly` outside edit mode, and `watch_editing` flips it with the fields.
  Selecting a bone does nothing yet. **Sync Bones:** under the list, a
  `#sync-bones` `DescribedButton` (a `secondary` button) runs the
  `@work(exclusive=True, group="sync-bones")` worker. Each check that fails
  shows a toast and stops, in this order: the bridge is down (error), Blender
  is busy (warning), the spec can't be read, it has no armature name, or the
  scene has no armature by that name. If `parenting.changes` between the spec
  and the scene's bone → parent map is empty (order ignored), an information
  toast (`$success`) says nothing changed. Otherwise it `push_screen_wait`s a
  `ConfirmModal` titled `Sync Bones`, with the open file's name (`$secondary`)
  and the spec's stem (`$primary`) in its heading, the changes as a
  `.fill-width` `DiffsList` (a root's parent is `(none)` in `$text-muted`),
  and **Decline** / **Accept** buttons. Accept writes `parenting.from_parents` of that map through
  `store.replace_required_bones` and refreshes `#required-bones`. **Edit mode:** the fields start `disabled`; `e`
  (**Edit**, shown only outside edit mode) sets `editing`, which enables
  every field and focuses the first. Each field's `EditsChanged` recomputes
  `has_edits` (any field has edits), and `check_action` shows `ctrl+s`
  (**Save**) only while editing with edits. Not `s`, which a focused Input
  takes as text. Save refuses if any edited field is invalid, then writes
  each edited field's trimmed value through its `_writers` entry (keyed by
  field id), `mark_saved`s it, and leaves edit mode. `escape` outside edit
  mode leaves the page; in it, with no edits it leaves edit mode, and with
  edits a `@work(exclusive=True, group="confirm-discard")` worker
  `push_screen_wait`s `ConfirmModal("Discard unsaved changes?")`: Yes
  `revert`s every field and leaves edit mode, No keeps editing.
  **`d` (Delete spec):** shown only outside edit mode. A
  `@work(exclusive=True, group="delete-spec")` worker runs
  `confirm_delete_spec` with the first models directory (specs aren't
  namespaced on disk yet), and pops back to the dashboard once the spec is
  gone.
  **Connected file:** `compose_heading` shows a `#connected-file`
  `LabeledField`. On mount the `@work(exclusive=True, group="blender-scene")`
  worker `_follow_scene` follows `subscribe_armatures`: each `OpenFile` sets
  `bridge_connected` and `open_file` and clears `_scene_armatures`, and each
  `Armatures` sets `_scene_armatures` (`None` while busy) for Sync Bones. It shows the path in `$secondary`, not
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
  `ModalScreen[str | None]`: an `OptionList` of the given spec names. Returns
  the chosen name, or `None` on `escape`. The caller loads and filters
  `specs`, so the modal does no I/O. With no specs it shows `#no-specs` and
  only `escape` works. Writes nothing. Own `Footer`, `q` shadowed.
- `confirm_modal.py` — `ConfirmModal(question=None, details=(), *,
  heading=(), config=ConfirmModalConfig())`, a full `Layout` page that
  returns a bool. `ConfirmModalConfig(page_title="Confirm", labels=("No",
  "Yes"), confirm_text=None, yes_variant="default")`. `yes_variant` is the yes
  button's Textual `variant` (the spec delete passes `"warning"`). No carries
  `.field-label` for the one-column gap before yes. `heading` widgets go in the fixed heading. The
  body is one `.centered` group: the question if given (a `str` renders with
  `markup=False`; pass `Content` to style it), the `details` widgets, a
  `.fill-width` `#confirm-input` when `confirm_text` is set, then the no and
  yes buttons, `left`/`right` between them. Each child spans the width and
  centers its own content: a `Static` its text, a `HorizontalGroup` its
  buttons (`.centered` in `app.tcss`). A lone button goes in a
  `HorizontalGroup` so it centers. Focus starts on the Input, else
  on no. Yes is enabled only while `_can_confirm()`: the Input matches
  `confirm_text` exactly, or there is none. `_sync_yes()` reapplies it. Yes →
  `True`; no or `escape` → `False`. Writes nothing. `q` shadowed.
- `override_confirm_modal.py` — `OverrideConfirmModal(question=None,
  details=(), *, find_override, config)`, a `ConfirmModal` whose yes is also
  blocked by an `Override(note, label, phrase, run)`. On mount, yes shows
  Textual's `loading` indicator while a worker runs `find_override` in a
  thread. `None` unblocks yes. An `OSError` is an error notice and keeps yes
  blocked, since no one can tell whether anything links. An `Override` mounts
  a `#override` `.panel` right under the question: the `note`
  (`.text-center`), then a `ButtonInput` whose button is `label` and whose
  Input shows and unlocks on `phrase`. While the scan runs or an override is
  pending, `#confirm-input` is disabled. A pending override also changes the
  Input's placeholder to `Clear model links to unlock...`, adds `.muted` to
  every `details` widget, and disables no as well as yes (`_sync_lock`), so
  `escape` is the only way out until it's cleared. Focus moves to the phrase
  Input, or to no when there is none. Pressing the
  button calls `run`. When `run` returns `True`, the panel is removed and only
  the base checks gate yes. Writes nothing itself.
- `delete_spec_modal.py` — `DeleteSpecModal(spec, results_dir, models_dir)`,
  an `OverrideConfirmModal` whose `confirm_text` is the spec's stem, and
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
- `godot_detail.py` — the other detail screen (`godot-detail` in `SCREENS`).
  Still a **placeholder**: it renders the configured value it owns plus a
  `#placeholder-note`. It exists so navigation is uniform and no `enter` is a
  dead key.
- `new_spec_modal.py` — `NewSpecModal(ModalScreen[Path | None])`, the one
  question a new spec needs: a model-type name. Returns the created file's path
  via `dismiss()`, or `None` on cancel. The codebase's **first `ModalScreen`**
  (the wizard is a plain `Screen[…]`), so it owns its overlay layout in
  `DEFAULT_CSS` — `align: center middle` plus a bordered panel — the way the
  wizard does.
  It takes **no constructor arguments**: it reads `self.app.specs_dir`, which is
  the whole point — a second entry point to the create flow is one
  `push_screen_wait` inside a worker, not a reimplementation.
  Key contract: **Enter in the Input creates** — the opposite call from the
  wizard's models box, where Enter Adds and never advances, because there the
  field feeds a list and here it *is* the whole form. `Input.Changed` previews
  the resulting filename (`→ specs/space-ship.json`) and clears a stale error,
  so the normalization is visible before the user commits to it. `q` is shadowed
  with a no-op for the usual reason (a focused `Button` would bubble it to the
  app's quit). Every failure — invalid name, duplicate, unwritable directory —
  keeps the modal up with a message in `#spec-status` and the Input's text
  intact, and writes nothing. The write itself is one small file done inline,
  like `app._save`: no worker needed.
  It composes its **own `Footer`**, which a `ModalScreen` needs and a plain
  pushed screen does not: a modal is transparent, so the page underneath keeps
  painting *its* bindings — the Specs page's `n New spec` and `q Quit`, neither
  of which does anything while the modal is up.
- `setup_wizard.py` — `SetupWizard(Screen[Settings | None])`, the first-time
  setup flow. A 3-step Back/Next `ContentSwitcher` (Blender executable → models
  directories → Godot root) that returns a `Settings` via `dismiss()`, or `None`
  on cancel. Pass `existing=Settings` to open pre-populated in *edit mode*.
  **Step 2 is an add/remove list** (the codebase's only `ListView`): an `Input` +
  **Add** feeds a `ListView`, and **Remove** deletes the highlighted row. Per-Add
  validation reuses the single-directory rules — normalize, accept a directory,
  reject a file, offer **Create directory** for a missing one — and dedups,
  scoped to the path in the box at Add time so a rejected Add never disturbs the
  rows already added. Key contract: **Enter in the models box Adds**, it does not
  advance; **Next gates on the list being non-empty**, not on the box; and text
  typed but never Added blocks Next with a hint rather than being silently
  dropped or silently auto-added. Edit mode fills the list from
  `existing.models_directories` and leaves the box **blank** (prefilling it would
  invite a duplicate and trip the unadded-text guard on a no-op edit).

## Conventions
- One screen per file, named `<Name>Screen`. The value-returning screens are the
  deliberate exceptions — `SetupWizard`, `NewSpecModal`, `ConfirmModal`,
  `OverrideConfirmModal` and `DeleteSpecModal` are
  flows that return a result, not landing views, and are named for what they are.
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
  the spec as a constructor argument and are **not** registered in `SCREENS` — the
  `SetupWizard` / `NewSpecModal` shape, minus the return value. Adding a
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
