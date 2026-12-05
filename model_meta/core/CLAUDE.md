# model_meta/core/

Core business logic shared across categories: typed documents and their JSON
storage, and connections to the external apps Model Meta validates against.
**No Textual, no UI.**

## Files
- `app_connection.py` — the `AppConnection` base, a frozen dataclass holding
  one `path`: the app's executable, or for Godot the projects root (each Godot
  project is its own executable, so the root stands for them all). `state()` is
  the template method: it expands `~`, returns `PathState.MISSING` when nothing
  is there, and otherwise asks the subclass's `_accepts(path)` hook, giving
  `OK` or `INVALID` (present, but not what the app needs). It only stats, so it
  is safe on the event loop; a hook must stat only too, never run or walk.
  Slow, app-specific work (a Blender probe) is a subclass method, not a base
  hook.
- `blender_connection.py` — `BlenderConnection(AppConnection)`; `path` is the
  executable. `_accepts` is platform-aware: Windows takes any regular file (no
  exec bit), macOS also takes a `.app` bundle (a directory), elsewhere it needs
  a file with the POSIX exec bit. `candidates()` returns existing installs at
  the standard per-platform locations plus `shutil.which("blender")`, deduped,
  first entry best (macOS resolves `Blender.app` to its inner binary, Windows
  globs `Blender Foundation\*`). flatpak/snap wrappers aren't plain executable
  paths, so they are out of scope. `default_path()` is the first candidate,
  else the platform's standard path (`/Applications/Blender.app/...` on macOS,
  `/usr/bin/blender` elsewhere), else `""` on Windows, whose install folder
  varies. `probe(timeout)` runs `<path> --version` and
  returns a `ProbeResult` (`ProbeOutcome`: OK / NOT_FOUND / NOT_EXE / TIMEOUT /
  UNPARSEABLE, plus the version and a message). It blocks on a subprocess, so
  callers run it in a Textual worker; every failure is a `ProbeResult`, never a
  raise or a hang.
  `is_running(timeout)` reports whether any Blender process is running: `ps -A
  -o comm=` matched on the basename (so macOS's full path matches and
  `blender-thumbnailer` doesn't), or `tasklist` filtered to `blender.exe` on
  Windows. It never checks which file is open: `blender_bridge` does. It blocks on a subprocess, so callers run it
  in a Textual worker; a failed lookup is `False`, never a raise.
- `blender_bridge.py` — the client for the `model-meta-bridge` add-on's
  protocol (TCP `127.0.0.1:7417`, one JSON object per line, `"protocol": 1`).
  Each subscription is an async generator on its own connection, opened by
  `_subscription(kind)`, which yields a `_Bridge`. The `_Bridge` sends
  `get_filepath`, `get_version` and the subscribe request in one write, so the
  add-on answers them in the same tick: the path is the file the subscription
  is on, and the version arrives before any result. An add-on older than
  `get_version` (pre-0.3.0) answers `unknown type: "get_version"`, read as
  version `None`, not a raise. When
  a save/load leaves Blender on another file, the add-on pushes the new path
  and ends the subscription; `_Bridge.receive` sends the three again and returns
  only the reply's `OpenFile`, so both generators stay subscribed across files.
  `_parse` reads every reply shape. Neither generator ends normally: an
  unreachable add-on, an error line other than `busy` / `stale`, a malformed
  message or a closed socket raises `BridgeError`. Pure asyncio streams, so it
  runs on the event loop with no thread.
  - `subscribe_armatures(port, timeout)` yields `OpenFile(path)` (`None` for a
    never-saved file), then each pushed `Armatures(armatures)` (pushed on
    subscribe and after a save/load that changes the list), with `armatures`
    `None` for `busy`. Each `SceneArmature(name, bones)` lists every
    `SceneBone(name, parent)`, `parent` `None` for a root bone. It ignores the
    version.
  - `subscribe_meshes(plan, port, timeout)` yields `OpenFile`, then one
    `MeshReport(meshes, weights, textures, uvs, modifiers, duplicates)` per
    pushed `meshes_revision` (on subscribe and after every save/load). A
    `_Fetch` follows every page of `get_meshes`, then calls `plan(meshes)` for
    the `WeightTarget`s and the textured and modified `MeshTarget`s. It pages
    through `get_mesh_weights`, then `get_mesh_textures` and `get_mesh_uvs`
    (both for the textured targets), `get_mesh_modifiers`, and
    `get_duplicate_meshes`, in that order. Duplicates are requested only when
    there are textured targets, and an empty target list isn't requested.
    `_ADDED` names the add-on version that gave each optional request its
    current shape: textures need `TEXTURES_VERSION` (0.5.1, when it began
    reporting images), UVs `UVS_VERSION` (0.2.0), modifiers
    `MODIFIERS_VERSION` (0.4.0) and duplicates `DUPLICATES_VERSION` (0.5.0).
    An older add-on skips the request and leaves its list `None`. A missing or
    unparseable version counts as older. `MeshTextures` lists every
    `TextureImage(name, filepath)` the mesh's Image Texture nodes hold
    (`filepath` `None` when the image has no file). `MeshUvs` keeps
    `has_uv_map` (the add-on's `uv_maps` is non-empty) and
    `has_default_uv_map`. The face count and the maps themselves are dropped,
    and a reply missing either key is skipped like any malformed item.
    `MeshModifiers` lists each Blender modifier type in stack order, repeats
    included. `duplicates` is one sorted name list per same-shape group.
    Only one request is in flight at a time. A newer revision restarts the
    fetch from cursor 0 once the in-flight reply lands, whether that reply is
    an old page or `stale`. `busy` yields nothing: queued requests are answered
    when Blender unlocks. A `MeshWeight` / `MeshTextures` / `MeshUvs` /
    `MeshModifiers` with
    `error` set (`no mesh`, `no vertex group`, `in edit mode`) is an item, not
    a raise.
- `godot_connection.py` — `GodotConnection(AppConnection)`; `path` is the
  projects root, and `_accepts` takes a directory. `find_projects(max_depth=4)`
  returns the absolute, sorted directories under it holding a `project.godot`.
  It walks the tree, so callers run it in a Textual worker. The walk is
  depth-capped and tolerates `OSError` per directory (an unlistable dir is
  skipped) and per entry (a `0o444` parent makes stat-ing a child raise; that
  child is skipped, its siblings kept). It never descends a symlinked
  directory (loop guard) or a project directory. Zero projects is a valid
  result, not an error. It only locates projects: indexing and `.blend`→`.glb`
  export tracking are future work here.
- `json_document.py` — JSON file mechanics and the `JsonDocument` base.
  `read_json` checks only that the file holds a JSON object. `write_json` replaces
  atomically (sibling `.tmp` + `os.replace`), so a crash leaves the old file.
  `create_json` opens with `"x"` (`O_EXCL`), so it raises `FileExistsError`
  rather than overwrite, and makes missing parent dirs.
  `JsonDocument` is a dataclass base with `path` (keyword-only, ignored by `==`).
  Subclasses supply `from_dict(data, *, path)`, raising `ValueError` for a
  malformed document, and `to_dict()`. `load()` is a classmethod; `save()` and
  `create()` re-parse `to_dict()` through `from_dict()` before touching disk, so
  a field set to the wrong type raises instead of being written.
- `spec.py` — the spec document: `Spec(JsonDocument)` holding `model_type`, an
  `Armature`, `mesh_roles: MeshRolesSpec` and `Modifiers`. `from_dict` carries every
  shape check and error message. `Spec.path_for(specs_dir, model_type)` raises
  `ValueError` unless `naming.validate` passes and the name is already
  normalized.
  - `MeshRolesSpec`: role name → a list of `RoleMesh`, one per mesh the role
    expects. A `RoleMesh` requires only `mesh` (the exact mesh name).
    `vtx_grp` (the exact vertex group every vertex must be in) and `weight`
    (the weight every vertex must have there) are `None` until set, so a mesh
    can join a role before it's configured, and are left out on write while
    `None`. `material_slots` is optional and left out on write when empty. Keys are written as `mesh`, `vtx_grp`, `weight`,
    `material_slots`. Errors name the entry, e.g. `mesh_roles.body[0].weight`.
  - `ArmatureSpec`: absent keys default (`""`, `{}`) and are written on save.
    `required_bones` maps each expected parent to its exact children and must
    pass `parenting.problem` on every load and save. `bones` flattens it.
  - `Modifiers`: `required` (a `RequiredModifiers`), `allowed`, `warn` and
    `fail`, all four always written in that order. Lists default to `[]`,
    except `required.skinned_meshes`, which defaults to `["ARMATURE"]` **only
    when the key is missing** (or `required` / `modifiers` is): a `[]` that is
    present stays `[]`. Shape checks only: the vocabulary isn't enforced.
  - `Spec`: a missing `model_type` stays missing; `armature`, `mesh_roles` and
    `modifiers` are always written.

- `results.py` — `Results(JsonDocument)`, one model's results file:
  `model_file` (the model's absolute path, a required string) and `spec` (the
  spec's `model_type`, or `None` when the model isn't linked, omitted on
  write), then one check result per spec root
  field, written in this order: `armature` (an `ArmatureResult`),
  `mesh_roles` (role name → a `RoleMeshResult` list) and `modifiers` (a
  `ModifiersResult`). A `None` check was never run and is omitted on write. A
  present one must be well formed (a `null` is rejected). It is the source of
  truth for the dashboard's icons: a new check is a field here.
  After the checks comes `texture_map_overrides`, the one key the user
  writes rather than a check: role name → a list of `TextureMapOverride(name,
  maps, meshes)`, written as `{"name", "maps", "meshes"}`. Each one makes
  those meshes' listed maps expect `<name>_<map>.png` instead of
  `<mesh>_<map>.png`. It defaults to `{}`, is omitted while empty, and the
  mesh check never replaces it. Shape checks only: `name` must be a non-empty
  string. `unlink()` keeps `model_file` and `extra` and drops `spec` and
  every check. `Results` has no `texture_map_overrides` field yet, so the key
  is carried in `extra`, and it stays with the model when the spec link is
  cleared.
  `ArmatureResult(object_name, exists, missing_bones,
  missing_parenting_rules)` is written as `{"object_name", "exists",
  "missing_bones", "missing_parenting_rules"}`, all four always.
  `missing_parenting_rules` maps an `armature.required_bones` parent key to
  its listed bones that have another parent in the scene, or, with no
  armature, to every bone it lists. `passed` is `exists` with both
  lists empty.
  `mesh_roles` is a `MeshRolesResult`, an alias for `dict[str,
  list[RoleMeshResult]]`: each role's list lines up with its spec entries, one
  `RoleMeshResult` per `RoleMesh`. A `RoleMeshResult` holds `mesh` (the
  entry's expected name), `exists` (whether the scene has it), then its
  checks in spec order: `vtx_grp` and `weight` (always run, failing while
  unset in the spec), `uv_unwrap` (a `UvUnwrapCheck`, `None` unless a material
  expects the mesh) and `material_slots` (`None` when the entry lists none).
  Then come that mesh's own `modifiers` and `extra`. It's written as
  `{"mesh", "exists", "<check>": {"passed", "failures"}, ..., "modifiers":
  {...}}`, leaving out the `None` ones. `checks` maps each run check's name
  to it, in spec order.
  `ModifiersResult(required, warn, fail)` is written as `{"required":
  {"skinned_meshes": <check>}, "warn": <check>, "fail": <check>}`.
  `FieldCheck.passed` is derived from `failures` being empty, so it can't
  disagree in memory, and `from_dict` rejects a file where it does.
  `FieldCheck.warning` marks a check whose failures are warnings (`warn`), and
  is written as `"warning": true` only when set. `TextureMapsCheck(FieldCheck)`
  adds `duplicates`, the role's same-shape mesh groups. It's written only when
  non-empty and doesn't affect `passed`. `UvUnwrapCheck(FieldCheck)` adds
  `warnings`, one fact dict per mesh still on a default UV map. It's always
  written and doesn't affect `passed`. Failures are fact dicts,
  stored as given. Every class's `from_dict(data, where=)` raises
  `ValueError` naming the dotted path, e.g. `mesh_roles.wheels[0].weight.passed`.
  `checks.mesh_roles.evaluate` and `checks.modifiers.evaluate` build them.
  `Results.path_for(results_dir,
  model_file)` names it `<model stem>-<8-hex sha1 of the path>.json`, so
  same-named models in different subfolders get separate files. Callers pass
  the model's namespace folder, `results/<naming.namespace(models_dir)>/`,
  the same folder name its specs use.
  `linked_specs(results_dir, models)` maps each model to the spec its results
  file names, leaving out unlinked models and unreadable files.
## Conventions
- **Every level keeps an `extra` dict** of keys the model doesn't know, written
  back after the known ones. A hand-added or experimental field survives a
  round trip.
- **Load right before changing, then save.** Callers hold a `Spec` only for the
  length of one change. Screens never keep one to save later: a hand edit made
  in between would be overwritten.
- The first save of an older or hand-written spec reorders its keys and adds any
  missing `armature` / `mesh_roles` / `modifiers` keys.
- A new on-disk document is another `JsonDocument` subclass here.
