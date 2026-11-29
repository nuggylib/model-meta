from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass

from model_meta.checks.materials import expected_meshes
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
    MeshRoleResult,
    MeshRolesResult,
    UvUnwrapCheck,
)
from model_meta.core.spec import MaterialsSpec, MeshRole
from model_meta.specs import parenting

NO_MESHES = "no meshes matched"
OLD_UVS_ADDON = f"add-on before {'.'.join(map(str, UVS_VERSION))}"
NO_UV_MAP = "no uv map"


def plan(
    roles: Mapping[str, MeshRole],
    materials: MaterialsSpec,
    meshes: Sequence[SceneMesh],
) -> tuple[list[WeightTarget], list[MeshTarget], list[MeshTarget]]:
    """The bridge targets `evaluate` needs, deduped: weights, one target per mesh a
    material expects, and one per matched mesh."""
    weights: dict[WeightTarget, None] = {}
    matched_names: dict[str, None] = {}
    for role in roles.values():
        matched, _ = _matched(role, meshes)
        for mesh in matched:
            matched_names[mesh.name] = None
            if role.weight is not None and role.vtx_grp is not None:
                for group in _groups(role.vtx_grp, mesh):
                    weights[WeightTarget(mesh.name, group, role.weight)] = None
    return (
        list(weights),
        [MeshTarget(mesh) for mesh in expected_meshes(materials)],
        [MeshTarget(mesh) for mesh in matched_names],
    )


def evaluate(
    roles: Mapping[str, MeshRole],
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
        dict(zip(weight_targets, report.weights, strict=True)),
        frozenset(target.mesh for target in textured),
        uvs,
    )
    return {
        name: _role_result(role, report.meshes, scene) for name, role in roles.items()
    }


@dataclass(frozen=True)
class _Scene:
    """`uvs` is `None` when the add-on predates them."""

    weights: dict[WeightTarget, MeshWeight]
    textured: frozenset[str]
    uvs: dict[str, MeshUvs] | None


def _role_result(
    role: MeshRole, meshes: Sequence[SceneMesh], scene: _Scene
) -> MeshRoleResult:
    matched, problem = _matched(role, meshes)
    checks = {}
    for field, is_set, check in _CHECKS:
        if not is_set(role, matched, scene):
            continue
        if problem is not None:
            checks[field] = _failed(field, problem)
        elif not matched and field != "count":
            checks[field] = _failed(field, NO_MESHES)
        else:
            checks[field] = check(role, matched, scene)
    return MeshRoleResult([mesh.name for mesh in matched], **checks)


def _failed(field: str, error: str) -> FieldCheck:
    check_type = _CHECK_TYPES.get(field, FieldCheck)
    return check_type([{"error": error}])


def _count(role: MeshRole, matched: list[SceneMesh], _scene: _Scene) -> FieldCheck:
    if len(matched) == role.count:
        return FieldCheck([])
    return FieldCheck([{"expected": role.count, "matched": len(matched)}])


def _vtx_grp(role: MeshRole, matched: list[SceneMesh], _scene: _Scene) -> FieldCheck:
    return FieldCheck(
        [{"mesh": mesh.name} for mesh in matched if not _groups(role.vtx_grp, mesh)]
    )


def _weight(role: MeshRole, matched: list[SceneMesh], scene: _Scene) -> FieldCheck:
    if role.vtx_grp is None:
        return FieldCheck([{"error": "vtx_grp not set"}])
    failures = []
    for mesh in matched:
        groups = _groups(role.vtx_grp, mesh)
        if not groups:
            failures.append({"mesh": mesh.name, "error": "no vertex group"})
        for group in groups:
            result = scene.weights[WeightTarget(mesh.name, group, role.weight)]
            if result.error is not None:
                failures.append(
                    {"mesh": mesh.name, "vertex_group": group, "error": result.error}
                )
            elif not result.vertices == result.assigned == result.at_weight:
                counts = asdict(result)
                del counts["error"]
                failures.append(counts)
    return FieldCheck(failures)


def _uv_unwrap(
    _role: MeshRole, matched: list[SceneMesh], scene: _Scene
) -> UvUnwrapCheck:
    if scene.uvs is None:
        return UvUnwrapCheck([{"error": OLD_UVS_ADDON}])
    failures = []
    warnings = []
    for mesh in matched:
        if mesh.name not in scene.textured:
            continue
        result = scene.uvs[mesh.name]
        if result.error is not None:
            failures.append({"mesh": mesh.name, "error": result.error})
        elif not result.has_uv_map:
            failures.append({"mesh": mesh.name, "error": NO_UV_MAP})
        elif result.has_default_uv_map:
            warnings.append({"mesh": mesh.name})
    return UvUnwrapCheck(failures, warnings=warnings)


def _material_slots(
    role: MeshRole, matched: list[SceneMesh], _scene: _Scene
) -> FieldCheck:
    failures = []
    for mesh in matched:
        missing = [s for s in role.material_slots if s not in mesh.material_slots]
        if missing:
            failures.append({"mesh": mesh.name, "missing": missing})
    return FieldCheck(failures)


# Spec order, which is also the order results are written in. `[]` lists check nothing.
_CHECKS = (
    ("count", lambda role, _m, _s: role.count is not None, _count),
    ("vtx_grp", lambda role, _m, _s: role.vtx_grp is not None, _vtx_grp),
    ("weight", lambda role, _m, _s: role.weight is not None, _weight),
    (
        "uv_unwrap",
        lambda _r, matched, scene: any(m.name in scene.textured for m in matched),
        _uv_unwrap,
    ),
    (
        "material_slots",
        lambda role, _m, _s: bool(role.material_slots),
        _material_slots,
    ),
)
_CHECK_TYPES = {"uv_unwrap": UvUnwrapCheck}


def _matched(
    role: MeshRole, meshes: Sequence[SceneMesh]
) -> tuple[list[SceneMesh], str | None]:
    """The meshes `mesh_regex` fully matches, and why none can be, or `None`."""
    if role.mesh_regex is None:
        return [], "mesh_regex not set"
    try:
        pattern = re.compile(role.mesh_regex)
    except re.error:
        return [], "mesh_regex doesn't compile"
    return [mesh for mesh in meshes if pattern.fullmatch(mesh.name)], None


def _groups(vtx_grp: str, mesh: SceneMesh) -> list[str]:
    return [g for g in mesh.vertex_groups if parenting.match(vtx_grp, g) is not None]
