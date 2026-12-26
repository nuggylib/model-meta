from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Self

from model_meta.core.json_document import JsonDocument
from model_meta.specs import naming, parenting

_SPEC_KEYS = ("model_type", "armature", "mesh_roles", "materials", "modifiers")
_ARMATURE_KEYS = ("object_name", "required_bones", "bone_name_inverses")
_MODIFIERS_KEYS = ("required", "allowed", "warn", "fail")
_REQUIRED_KEYS = ("skinned_meshes",)
_ROLE_MESH_KEYS = ("mesh", "vtx_grp", "weight", "material_slots")
_TEXTURE_MAP_KEYS = ("expected_meshes",)


@dataclass
class RoleMesh:
    mesh: str
    vtx_grp: str | None = None
    weight: float | None = None
    material_slots: list[str] = field(default_factory=list)
    extra: dict[str, object] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: object, where: str) -> Self:
        """Raises `ValueError` for a malformed entry. Only `mesh` is required."""
        if not isinstance(data, dict):
            raise ValueError(f"`{where}` is not an object.")
        vtx_grp = data.get("vtx_grp")
        if vtx_grp is not None and not isinstance(vtx_grp, str):
            raise ValueError(f"`{where}.vtx_grp` is not a string.")
        weight = data.get("weight")
        if weight is not None and (
            not isinstance(weight, (int, float)) or isinstance(weight, bool)
        ):  # bool is an int
            raise ValueError(f"`{where}.weight` is not a number.")
        material_slots = data.get("material_slots", [])
        if not _is_str_list(material_slots):
            raise ValueError(f"`{where}.material_slots` is not a list of strings.")
        return cls(
            mesh=_required_str(data, where, "mesh"),
            vtx_grp=vtx_grp,
            weight=weight,
            material_slots=material_slots,
            extra=_extra(data, _ROLE_MESH_KEYS),
        )

    def to_dict(self) -> dict:
        set_fields = {
            key: value
            for key, value in (("vtx_grp", self.vtx_grp), ("weight", self.weight))
            if value is not None
        }
        slots = {"material_slots": self.material_slots} if self.material_slots else {}
        return {
            "mesh": self.mesh,
            **set_fields,
            **slots,
            **self.extra,
        }


# Role name → the meshes that role expects, in spec order.
MeshRolesSpec = dict[str, list[RoleMesh]]


@dataclass
class TextureMap:
    expected_meshes: list[str] = field(default_factory=list)
    extra: dict[str, object] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: object, where: str) -> Self:
        """Raises `ValueError` for a malformed map. An absent list is empty."""
        if not isinstance(data, dict):
            raise ValueError(f"`{where}` is not an object.")
        expected_meshes = data.get("expected_meshes", [])
        if not _is_str_list(expected_meshes):
            raise ValueError(f"`{where}.expected_meshes` is not a list of strings.")
        return cls(
            expected_meshes=expected_meshes,
            extra=_extra(data, _TEXTURE_MAP_KEYS),
        )

    def to_dict(self) -> dict:
        return {"expected_meshes": self.expected_meshes, **self.extra}


# Material name → map name → that map's `TextureMap`.
MaterialsSpec = dict[str, dict[str, TextureMap]]


@dataclass
class ArmatureSpec:
    object_name: str = ""
    # Expected parent → the exact bones it parents; `parenting.NO_PARENT` holds roots.
    required_bones: dict[str, list[str]] = field(default_factory=dict)
    bone_name_inverses: dict[str, str] = field(default_factory=dict)
    extra: dict[str, object] = field(default_factory=dict)

    @property
    def bones(self) -> list[str]:
        return parenting.bones(self.required_bones)

    @classmethod
    def from_dict(cls, data: object) -> Self:
        """Raises `ValueError` for a malformed armature. Absent keys get defaults."""
        if not isinstance(data, dict):
            raise ValueError("`armature` is not an object.")
        object_name = data.get("object_name", "")
        if not isinstance(object_name, str):
            raise ValueError("`armature.object_name` is not a string.")
        required_bones = data.get("required_bones", {})
        if not (
            isinstance(required_bones, dict)
            and all(_is_str_list(v) for v in required_bones.values())
        ):
            raise ValueError("`armature.required_bones` is not a map of string lists.")
        if reason := parenting.problem(required_bones):
            raise ValueError(f"`armature.required_bones`: {reason}")
        inverses = data.get("bone_name_inverses", {})
        if not (
            isinstance(inverses, dict)
            and all(isinstance(v, str) for v in inverses.values())
        ):
            raise ValueError("`armature.bone_name_inverses` is not a string map.")
        return cls(
            object_name=object_name,
            required_bones=required_bones,
            bone_name_inverses=inverses,
            extra=_extra(data, _ARMATURE_KEYS),
        )

    def to_dict(self) -> dict:
        return {
            "object_name": self.object_name,
            "required_bones": self.required_bones,
            "bone_name_inverses": self.bone_name_inverses,
            **self.extra,
        }


def _default_skinned_meshes() -> list[str]:
    return ["ARMATURE"]


@dataclass
class RequiredModifiers:
    skinned_meshes: list[str] = field(default_factory=_default_skinned_meshes)
    extra: dict[str, object] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: object) -> Self:
        """Raises `ValueError` for malformed requirements. Absent keys get defaults."""
        if not isinstance(data, dict):
            raise ValueError("`modifiers.required` is not an object.")
        return cls(
            skinned_meshes=_modifier_list(
                data, "modifiers.required", "skinned_meshes", _default_skinned_meshes()
            ),
            extra=_extra(data, _REQUIRED_KEYS),
        )

    def to_dict(self) -> dict:
        return {"skinned_meshes": self.skinned_meshes, **self.extra}


@dataclass
class ModifiersSpec:
    required: RequiredModifiers = field(default_factory=RequiredModifiers)
    allowed: list[str] = field(default_factory=list)
    warn: list[str] = field(default_factory=list)
    fail: list[str] = field(default_factory=list)
    extra: dict[str, object] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: object) -> Self:
        """Raises `ValueError` for malformed modifiers. Absent keys get defaults."""
        if not isinstance(data, dict):
            raise ValueError("`modifiers` is not an object.")
        return cls(
            required=RequiredModifiers.from_dict(data.get("required", {})),
            allowed=_modifier_list(data, "modifiers", "allowed", []),
            warn=_modifier_list(data, "modifiers", "warn", []),
            fail=_modifier_list(data, "modifiers", "fail", []),
            extra=_extra(data, _MODIFIERS_KEYS),
        )

    def to_dict(self) -> dict:
        return {
            "required": self.required.to_dict(),
            "allowed": self.allowed,
            "warn": self.warn,
            "fail": self.fail,
            **self.extra,
        }


@dataclass
class Spec(JsonDocument):
    model_type: str | None = None
    armature: ArmatureSpec = field(default_factory=ArmatureSpec)
    mesh_roles: MeshRolesSpec = field(default_factory=dict)
    materials: MaterialsSpec = field(default_factory=dict)
    modifiers: ModifiersSpec = field(default_factory=ModifiersSpec)
    extra: dict[str, object] = field(default_factory=dict)

    @staticmethod
    def path_for(specs_dir: Path, model_type: str) -> Path:
        """Raises `ValueError` for a name `naming.validate` rejects. Pass it normalized."""
        reason = naming.validate(model_type)
        if reason is None and model_type != naming.normalize(model_type):
            reason = f"'{model_type}' is not normalized."
        if reason is not None:
            raise ValueError(reason)
        return specs_dir / f"{model_type}{naming.SUFFIX}"

    @classmethod
    def from_dict(cls, data: dict, *, path: Path) -> Self:
        model_type = data.get("model_type")
        if model_type is not None and not isinstance(model_type, str):
            raise ValueError("`model_type` is not a string.")
        return cls(
            path=path,
            model_type=model_type,
            armature=ArmatureSpec.from_dict(data.get("armature", {})),
            mesh_roles=_mesh_roles(data.get("mesh_roles", {})),
            materials=_materials(data.get("materials", {})),
            modifiers=ModifiersSpec.from_dict(data.get("modifiers", {})),
            extra=_extra(data, _SPEC_KEYS),
        )

    def to_dict(self) -> dict:
        model_type = {} if self.model_type is None else {"model_type": self.model_type}
        return {
            **model_type,
            "armature": self.armature.to_dict(),
            "mesh_roles": {
                name: [mesh.to_dict() for mesh in meshes]
                for name, meshes in self.mesh_roles.items()
            },
            "materials": {
                name: {key: texture_map.to_dict() for key, texture_map in maps.items()}
                for name, maps in self.materials.items()
            },
            "modifiers": self.modifiers.to_dict(),
            **self.extra,
        }


def _mesh_roles(data: object) -> MeshRolesSpec:
    if not isinstance(data, dict):
        raise ValueError("`mesh_roles` is not a map of lists.")
    roles: MeshRolesSpec = {}
    for name, meshes in data.items():
        if not isinstance(meshes, list):
            raise ValueError(f"`mesh_roles.{name}` is not a list of objects.")
        roles[name] = [
            RoleMesh.from_dict(mesh, f"mesh_roles.{name}[{index}]")
            for index, mesh in enumerate(meshes)
        ]
    return roles


def _required_str(data: dict, where: str, key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str):
        raise ValueError(f"`{where}.{key}` is not a string.")
    return value


def _materials(data: object) -> MaterialsSpec:
    if not isinstance(data, dict):
        raise ValueError("`materials` is not a map of objects.")
    materials: MaterialsSpec = {}
    for name, maps in data.items():
        if not isinstance(maps, dict):
            raise ValueError(f"`materials.{name}` is not a map of objects.")
        materials[name] = {
            key: TextureMap.from_dict(texture_map, f"materials.{name}.{key}")
            for key, texture_map in maps.items()
        }
    return materials


def _modifier_list(data: dict, where: str, key: str, default: list[str]) -> list[str]:
    value = data.get(key, default)
    if not _is_str_list(value):
        raise ValueError(f"`{where}.{key}` is not a list of strings.")
    return value


def _extra(data: dict, known: tuple[str, ...]) -> dict[str, object]:
    return {key: value for key, value in data.items() if key not in known}


def _is_str_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)
