from __future__ import annotations

from collections.abc import Mapping
from pathlib import PurePath

from model_meta.core.blender_bridge import TEXTURES_VERSION, MeshReport, MeshTextures
from model_meta.core.results import FieldCheck, MaterialsResult
from model_meta.core.spec import MaterialsSpec

NO_MESH = "no mesh"
NO_MATERIAL = "material not assigned"
OLD_ADDON = f"add-on before {'.'.join(map(str, TEXTURES_VERSION))}"


def expected_meshes(materials: MaterialsSpec) -> list[str]:
    """Every mesh any map expects, once each, in spec order."""
    names: dict[str, None] = {}
    for maps in materials.values():
        for texture_map in maps.values():
            names.update(dict.fromkeys(texture_map.expected_meshes))
    return list(names)


def texture_file(material: str, map_name: str) -> str:
    return f"{material}_{map_name}.png"


def evaluate(materials: MaterialsSpec, report: MeshReport) -> MaterialsResult:
    """Pass a `report` fetched with `mesh_roles.plan(..., materials, ...)`, whose
    textured targets are `expected_meshes(materials)`."""
    textures = None
    if report.textures is not None:
        textures = dict(zip(expected_meshes(materials), report.textures, strict=True))
    slots = {mesh.name: mesh.material_slots for mesh in report.meshes}
    return {
        name: {
            map_name: _map_check(
                name, map_name, texture_map.expected_meshes, slots, textures
            )
            for map_name, texture_map in maps.items()
        }
        for name, maps in materials.items()
    }


def _map_check(
    material: str,
    map_name: str,
    expected: list[str],
    slots: Mapping[str, list[str]],
    textures: Mapping[str, MeshTextures] | None,
) -> FieldCheck:
    if textures is None:
        return FieldCheck([{"error": OLD_ADDON}])
    file = texture_file(material, map_name)
    failures = []
    for mesh in expected:
        result = textures[mesh]
        if mesh not in slots:
            failures.append({"mesh": mesh, "error": NO_MESH})
        elif material not in slots[mesh]:
            failures.append({"mesh": mesh, "error": NO_MATERIAL})
        elif result.error is not None:
            failures.append({"mesh": mesh, "error": result.error})
        elif not any(
            PurePath(image.filepath).name == file
            for image in result.images
            if image.filepath is not None
        ):
            failures.append({"mesh": mesh, "expected": file})
    return FieldCheck(failures)
