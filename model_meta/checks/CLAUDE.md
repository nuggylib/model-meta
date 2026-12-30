# model_meta/checks/

Compares a model's scene data, as reported by `core.blender_bridge`, against its
spec, and builds the results `core.results` stores. Pure functions: no I/O, no
Textual, no UI.

## Files
- `armature.py` — the `armature` check. `evaluate(armature, scene)` takes the
  spec's `Armature` and the bridge's `SceneArmature`s, and returns an
  `ArmatureResult` for the one named `object_name`. With none (a blank
  `object_name` included), `exists` is `False`, every required bone is
  missing, and `missing_parenting_rules` lists every parent's children.
  Otherwise `missing_bones` lists the required bones it lacks, in spec
  order, and `missing_parenting_rules` lists, per parent key, the children
  whose scene parent is a different bone. A missing child is only in
  `missing_bones`. `NO_PARENT` bones aren't checked for a parent.
- `mesh_roles.py` — the `mesh_roles` check.
  - `plan(roles, materials, meshes)`: a `WeightTarget` for each role entry
    with a `weight` whose mesh is in the scene and has its `vtx_grp`, then one textured
    `MeshTarget` per mesh a material expects (for UVs), then one per role
    mesh in the scene (for modifiers), deduped. The screen passes
    `functools.partial(plan, roles, materials)` to `subscribe_meshes`.
  - `evaluate(roles, materials, report)`: per role, one `RoleMeshResult` per
    `RoleMesh`, in spec order. It re-runs `plan` to line the report's items
    up with their targets, so the report must come from the same spec.
  - An entry's mesh is the scene mesh named exactly `mesh`; `exists` says
    whether there is one.
  - Each run check is a `FieldCheck` holding one dict of facts per failure.
    The UI words them; nothing here writes prose. `_CHECKS` lists them in spec
    order, each with its "is set" test and its check. When the mesh is
    missing, every run check fails with `{"error": "no mesh"}`
    (`materials.NO_MESH`).
    - `vtx_grp` (always run): `{"mesh"}` when the mesh has no vertex group
      named exactly `vtx_grp`. Other groups, like recoloring ones, are
      ignored. An unset `vtx_grp` fails with `{"mesh", "error": "not set in
      spec"}` (`NOT_SET`), so an unconfigured mesh never passes.
    - `weight` (always run): the group must have `vertices == assigned ==
      at_weight`. A failure is those counts, the bridge's `error`, or
      `"no vertex group"` (`NO_VERTEX_GROUP`). An unset `weight` fails with
      `NOT_SET`.
    - `uv_unwrap` runs when a material expects the mesh, since baked maps
      need unwrapped UVs. No UV map fails with `{"mesh", "error": "no uv
      map"}` (`NO_UV_MAP`), and a bridge `error` fails with it. A mesh still
      on a default UV map is a `{"mesh"}` in `warnings`: the add-on's match
      can't tell a deliberate layout from a forgotten unwrap, so it warns
      rather than fails. With an add-on before 0.2.0 (`uvs` `None`), it fails
      once with `OLD_UVS_ADDON`.
    - `material_slots` runs when the entry lists any: `{"mesh", "missing"}`.
      Extra slots and their order don't matter.
- `modifiers.py` — the `modifiers` check, over the role meshes in the scene (a
  mesh no role names is scenery, lighting or effects, and isn't checked).
  - `evaluate(mods, roles, report)` takes the spec's `Modifiers`, the
    `mesh_roles.evaluate` results and the report's `MeshModifiers`. It
    returns the root `ModifiersResult` over every existing role mesh, each
    listed once, and the roles with each entry's own `ModifiersResult` set.
  - `required.skinned_meshes`: `{"mesh", "missing"}` for a mesh lacking any.
  - `warn` / `fail`: `{"mesh", "modifiers"}`, the listed types on the mesh,
    deduped in stack order. `warn` is a `warning` check.
  - `allowed` and unlisted modifiers check nothing.
  - A mesh the bridge reports an `error` for is `{"mesh", "error"}` in every
    check. An entry whose mesh is missing fails every check with
    `materials.NO_MESH`; the root with no meshes passes.

## Conventions
- A new field's check is one `_CHECKS` entry, plus its `RoleMeshResult` field
  and `_OPTIONAL_CHECKS` entry in `core/results.py`. A new root field's check is a
  module here, with its result type in `core/results.py`.
