from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass

from model_meta.checks.materials import NO_MESH, expected_meshes
from model_meta.core.blender_bridge import (
    UVS_VERSION,
    MeshReport,
    MeshTarget,
    MeshUvs,
    MeshWeight,
    SceneMesh,
    WeightTarget,
)
from model_meta.core.results import (
    FieldCheck,
    MeshRolesResult,
    RoleMeshResult,
    UvUnwrapCheck,
)
from model_meta.core.spec import MaterialsSpec, MeshRolesSpec, RoleMesh

OLD_UVS_ADDON = f"add-on before {'.'.join(map(str, UVS_VERSION))}"
NO_UV_MAP = "no uv map"
NO_VERTEX_GROUP = "no vertex group"
NOT_SET = "not set in spec"


def plan(
    roles: MeshRolesSpec,
    materials: MaterialsSpec,
    meshes: Sequence[SceneMesh],
) -> tuple[list[WeightTarget], list[MeshTarget], list[MeshTarget]]:
    """The bridge targets `evaluate` needs, deduped: weights, one target per mesh a
    material expects, and one per role mesh in the scene."""
    scene = {mesh.name: mesh for mesh in meshes}
    weights: dict[WeightTarget, None] = {}
    present: dict[str, None] = {}
    for entries in roles.values():
        for entry in entries:
            mesh = scene.get(entry.mesh)
            if mesh is None:
                continue
            present[mesh.name] = None
            if entry.weight is not None and entry.vtx_grp in mesh.vertex_groups:
                weights[_weight_target(entry)] = None
    return (
        list(weights),
        [MeshTarget(mesh) for mesh in expected_meshes(materials)],
        [MeshTarget(mesh) for mesh in present],
    )


def evaluate(
    roles: MeshRolesSpec,
    materials: MaterialsSpec,
    report: MeshReport,
) -> MeshRolesResult:
    """Pass a `report` fetched with `plan(roles, materials, ...)`, so its items line
    up."""
    weight_targets, textured, _ = plan(roles, materials, report.meshes)
    uvs = None
    if report.uvs is not None:
        uvs = {
            target.mesh: result
            for target, result in zip(textured, report.uvs, strict=True)
        }
    scene = _Scene(
        {mesh.name: mesh for mesh in report.meshes},
        dict(zip(weight_targets, report.weights, strict=True)),
        frozenset(target.mesh for target in textured),
        uvs,
    )
    return {
        name: [_entry_result(entry, scene) for entry in entries]
        for name, entries in roles.items()
    }


@dataclass(frozen=True)
class _Scene:
    """`uvs` is `None` when the add-on predates them."""

    meshes: Mapping[str, SceneMesh]
    weights: dict[WeightTarget, MeshWeight]
    textured: frozenset[str]
    uvs: dict[str, MeshUvs] | None


def _entry_result(entry: RoleMesh, scene: _Scene) -> RoleMeshResult:
    mesh = scene.meshes.get(entry.mesh)
    checks = {
        field: _failed(field, NO_MESH) if mesh is None else check(entry, mesh, scene)
        for field, is_set, check in _CHECKS
        if is_set(entry, scene)
    }
    return RoleMeshResult(entry.mesh, mesh is not None, **checks)


def _failed(field: str, error: str) -> FieldCheck:
    check_type = _CHECK_TYPES.get(field, FieldCheck)
    return check_type([{"error": error}])


def _vtx_grp(entry: RoleMesh, mesh: SceneMesh, _scene: _Scene) -> FieldCheck:
    if entry.vtx_grp is None:
        return FieldCheck([{"mesh": mesh.name, "error": NOT_SET}])
    if entry.vtx_grp in mesh.vertex_groups:
        return FieldCheck([])
    return FieldCheck([{"mesh": mesh.name}])


def _weight(entry: RoleMesh, mesh: SceneMesh, scene: _Scene) -> FieldCheck:
    if entry.weight is None:
        return FieldCheck([{"mesh": mesh.name, "error": NOT_SET}])
    if entry.vtx_grp not in mesh.vertex_groups:
        return FieldCheck([{"mesh": mesh.name, "error": NO_VERTEX_GROUP}])
    result = scene.weights[_weight_target(entry)]
    if result.error is not None:
        return FieldCheck(
            [{"mesh": mesh.name, "vertex_group": entry.vtx_grp, "error": result.error}]
        )
    if result.vertices == result.assigned == result.at_weight:
        return FieldCheck([])
    counts = asdict(result)
    del counts["error"]
    return FieldCheck([counts])


def _uv_unwrap(_entry: RoleMesh, mesh: SceneMesh, scene: _Scene) -> UvUnwrapCheck:
    if scene.uvs is None:
        return UvUnwrapCheck([{"error": OLD_UVS_ADDON}])
    result = scene.uvs[mesh.name]
    if result.error is not None:
        return UvUnwrapCheck([{"mesh": mesh.name, "error": result.error}])
    if not result.has_uv_map:
        return UvUnwrapCheck([{"mesh": mesh.name, "error": NO_UV_MAP}])
    if result.has_default_uv_map:
        return UvUnwrapCheck([], warnings=[{"mesh": mesh.name}])
    return UvUnwrapCheck([])


def _material_slots(entry: RoleMesh, mesh: SceneMesh, _scene: _Scene) -> FieldCheck:
    missing = [s for s in entry.material_slots if s not in mesh.material_slots]
    if missing:
        return FieldCheck([{"mesh": mesh.name, "missing": missing}])
    return FieldCheck([])


# Spec order, which is also the order results are written in. `[]` lists check nothing.
_CHECKS = (
    ("vtx_grp", lambda _e, _s: True, _vtx_grp),
    ("weight", lambda _e, _s: True, _weight),
    ("uv_unwrap", lambda entry, scene: entry.mesh in scene.textured, _uv_unwrap),
    (
        "material_slots",
        lambda entry, _s: bool(entry.material_slots),
        _material_slots,
    ),
)
_CHECK_TYPES = {"uv_unwrap": UvUnwrapCheck}


def _weight_target(entry: RoleMesh) -> WeightTarget:
    return WeightTarget(entry.mesh, entry.vtx_grp, entry.weight)
