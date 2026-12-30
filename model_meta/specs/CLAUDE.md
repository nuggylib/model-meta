# model_meta/specs/

Validation specs — the documents models are checked against. One JSON file per
model type, living in `specs/<namespace>/` beside the config file. A namespace
is one configured models directory, and its folder is `naming.namespace` of
that directory. A model links to a spec by `model_type` within its own
directory's namespace. This category owns the
document's vocabulary, the rules for naming one, and reading/writing them on
disk. **No Textual, no UI.**

## Files
- `schema.py` — the document's vocabulary (`TEXTURE_MAPS`, `MODIFIERS`) and
  `skeleton(model_type)`, the complete document a new spec is written as.
  Everything is empty except `armature.required_bones: {"": []}` (an empty
  root list) and `modifiers`, which is `default_modifiers()` (also the Spec
  screen's Reset to Defaults). `required.skinned_meshes` is `["ARMATURE"]`,
  `allowed` is `DEFAULT_ALLOWED` (ARMATURE, TRIANGULATE), `warn` is
  `DEFAULT_WARN` (COLLISION, SURFACE), and `fail` is every other `MODIFIERS`
  name in order. The defaults assume glTF export with Apply Modifiers off,
  which shape keys need. That drops every modifier but Armature, so any
  modifier that changes the mesh would make Godot differ from Blender.
- `naming.py` — `normalize(raw)` and `validate(raw)`: the rules a model-type
  name must satisfy to be both a filename and a stored value.
  `kebab(name)` turns a name into lowercase kebab-case (`DoomBuggies` →
  `doom-buggies`, `My Cars` → `my-cars`). `namespace(models_dir)` is
  `kebab` of the directory's name.
  Directories whose names differ only in case or punctuation share a folder.
- `bones.py` — pure bone-name logic: `split`, `validate_name` (63-byte
  Blender limit, no empty segments), `next_missing`, `validate_inverse`,
  `pairs` (blank answer → self-mapping), and `variants`, which **raises on any
  unmapped segment** so a partial checklist can't be built. `.L`/`.R` are
  `BUILTIN_INVERSES` in code, never written to a spec and never remappable.
  Source-agnostic: typed or scene-inferred names go through the same calls.
- `parenting.py` — pure `armature.required_bones` logic. The key is an
  expected parent and its list holds the **exact** bone names it parents. No
  patterns. `NO_PARENT` (`""`, a name Blender rejects) holds the roots. Every
  bone is listed once, and the lists together are the full set of vertex
  group names Godot can look for. `problem(required)` gives the reason the map
  isn't one tree, or `None`: an empty name, a bone listed twice, a parent
  that isn't listed itself, or a cycle. `bones` (file order), `parent_of`,
  `ancestors`. `from_parents` is `parent_of`'s inverse: `NO_PARENT` first,
  then each parent in the order its first child appears.
  `changes(required, parents)` lists the `BoneChange(added, bone, parent)`s
  that writing `from_parents(parents)` makes, in `parents` order: a new bone
  is one addition, and a bone whose parent changes is a removal of the old
  pair, then an addition of the new one. Bones `parents` lacks come last as
  removals, in file order. Order alone isn't a change. These return new maps: `add` (under `NO_PARENT`, deduped),
  `rename` (key and entries), `remove` (children move up to the removed
  bone's parent, as in Blender) and `set_parent`, which raises `ValueError`
  for an unknown bone or a child at or above the parent.
- `mesh_roles.py` — pure `mesh_roles` logic. `validate_name` (trimmed,
  non-empty, unique by exact compare). `parse_weight(text)`: a `RoleMesh`'s
  `weight` (the weight every vertex of its `mesh` carries on its `vtx_grp`) —
  plain decimals
  only (no sign, exponent, `nan`/`inf`), 0 to 1 inclusive, else `ValueError`.
  `DEFAULT_WEIGHT` (`1.0`) is what Add Mesh writes and what the edit modal
  prefills for an unset weight. `WEIGHT_TYPING` is an `Input.restrict` regex
  that blocks typing anything outside 0 to 1; it allows partial values like
  `.` and `1.`, which `parse_weight` still checks.
  `format_weight(value)`: never an exponent, so it round-trips through
  `parse_weight`. `parse_material_slots(text)`: the optional `material_slots`
  (free-form names that become Godot groups for runtime recoloring) —
  comma-separated, each trimmed, typed order kept, no blank or repeated name
  (exact compare), blank → `[]`, else `ValueError`. `format_material_slots`
  joins them back with `", "`. `texture_choices(current)`: `TEXTURE_MAPS` and then
  `current`'s unknown names, deduped. `order_texture_maps(checked, current)`:
  the checked names in that order (`SelectionList.selected` is click order).
- `modifiers.py` — pure `modifiers` logic over a `core.spec.Modifiers`.
  `LISTS` is the four editable lists in display order; `skinned_meshes` stands
  for `required.skinned_meshes`. `get(mods, name)` returns one.
  `choices(mods)`: `MODIFIERS`, then every list's unknown names, deduped.
  `LEVELS` is `allowed`, `warn` and `fail`: a name sits in at most one.
  `skinned_meshes` stays out of that rule and may hold only allowed names.
  `Picks` maps each `LISTS` key to its picked names. `level_of(picks, name)`
  is the first level holding `name`, or `None`. `locked(picks, level)` is
  the names picked in another level and not in `level`, which `level` can't
  pick (a hand-written overlap stays unpickable only where it isn't picked).
  `apply(mods, picks)` sets every list to its picks in `choices` order (plus
  any picked name `choices` lacks) and drops `skinned_meshes` names that
  aren't picked in `allowed`. Returns a new `Modifiers`, `extra` kept.
- `store.py` — the filesystem: `create(specs_dir, model_type)` writes a new
  skeleton (raising `FileExistsError` rather than overwriting),
  `list_specs(specs_dir)` classifies every spec as `OK` / `UNREADABLE` /
  `MISMATCHED`, and `count(specs_dir)` tallies them without parsing any.
  Reading one spec is `core.spec.Spec.load(path)`; there is no `read` here.
  Every mutator below loads the spec, changes it and saves it, raising like
  `Spec.load` or `OSError` on write.
  `update_armature(path, ArmaturePatch(add_bones=, set_inverses=,
  drop_inverses=, object_name=))` patches **only** those keys (new bones go
  under `NO_PARENT`, deduped; drops before sets; `object_name=None` leaves the
  name alone). Hand edits to anything else survive.
  `set_parent(path, parent, children)` moves those bones under `parent`
  (`parenting.set_parent`).
  `replace_required_bones(path, required)` swaps `required_bones` wholesale
  (Sync Bones). Inverses and mesh roles are never rewritten.
  `add_mesh_role(path, name, meshes: list[RoleMesh])` raises `ValueError` on a
  taken name and adds that role alone.
  `update_mesh_role(path, name, new_name, edit)` raises `ValueError` when
  `name` is gone or `new_name` is another role, and replaces that one role in
  place with `edit(meshes)`, where `meshes` is the role's `RoleMesh` list just
  read, so an edit to one entry keeps the others as they are on disk.
  `update_modifiers(path, edit)` replaces `modifiers` with `edit(mods)`, where
  `mods` is the `Modifiers` just read, so moves are computed against the
  fresh file.
  `delete_mesh_role(path, name)` re-reads, raises `ValueError` when `name` is
  gone, and removes that one role, keeping the others' order. Nothing else in
  a spec names a role, so nothing is stranded.
  `rename_bone(path, name, new_name, set_inverses=)` re-reads, raises
  `ValueError` when `name` is gone or `new_name` is another required bone, and
  renames it as a key and as an entry (`parenting.rename`), applying
  `set_inverses`. Mesh roles are never rewritten.
  `delete_bone(path, name)` re-reads, raises `ValueError` when `name` is gone,
  and removes it with `parenting.remove`. Inverses and mesh roles are never
  rewritten.

## I/O and validation live in `core/spec.py`
`store.py` holds no file mechanics and no document checks. `create` builds a
`Spec` from `schema.skeleton` and calls `.create()`; every mutator is
`Spec.load(path)` → change → `.save()`. `Spec` owns the shape checks and runs
them on every load **and** save, so a mutator that produces a malformed spec
raises `ValueError` and writes nothing. See `core/CLAUDE.md` for what a save
reorders or adds.

Updates replace atomically (sibling `.tmp` + `os.replace`): replacing *is* the
point of an update, and a crash never leaves a half-written spec. `create`
deliberately does not: a replace would *overwrite* the existing file, defeating
the one guarantee it exists to make. `open(path, "x")` makes "reject if it
exists" the filesystem's job and closes the TOCTOU window an `exists()` check
would leave open. The cost is that a crash mid-write can leave a truncated
**new** file — which `list_specs` already reports as `UNREADABLE` with a fix
step, a visible and fixable state rather than silent corruption.

`list_specs` and `count` are read-only and **never create the directory**; only
`create` does, lazily, so a fresh install has no empty `specs/` folder sitting
in its config directory. `list_specs` catches per *file*, never per directory:
one malformed spec must not blank the list.

## `model_type` is a dynamic enum
There is no hardcoded list of model types. The user types a name, it is
normalized, and it becomes **both** the filename stem and the `model_type` value
inside the file. The supported model types *are* `specs/*.json`, so adding one
never needs a release. The **stem is the identity** — if the two ever disagree,
the filename wins and the file is reported as mismatched.

## The constants are vocabulary, not yet enforced
`TEXTURE_MAPS` (all 19 of Godot's `BaseMaterial3D.TextureParam`, lowercased
without the `TEXTURE_` prefix) and `MODIFIERS` (every Blender modifier type a
mesh can hold, from `rna_enum_object_modifier_type_items`, without Grease Pencil
or volume-only types) are the schema *definition*. **Nothing validates against
them.** A spec written today can hold
any string in those arrays and no code objects. They exist so the skeleton and a
later validator key off one list instead of two. The role view's texture
checklist offers `TEXTURE_MAPS` and the Modifiers form's checklists offer
`MODIFIERS`, but both keep unknown names (exact compare, so `armature` is
unknown). Do not describe them as shipped validation.

## Conventions
- **Validate before joining a path.** `naming._ALLOWED` is the security
  boundary — it is what rejects `../escape`, `a/b`, and every path separator.
  Nothing builds a path from an unvalidated name.
- Normalization lowercases, so `Vehicle` and `vehicle` collide. That is
  intended; messages quote the **normalized** name so the collision is legible.
