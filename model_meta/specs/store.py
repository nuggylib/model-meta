"""Spec operations on disk; the file I/O and validation live in `core.spec`."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path

from model_meta.core.spec import ModifiersSpec, RoleMesh, Spec
from model_meta.specs import naming, parenting, schema

SPEC_GLOB = f"*{naming.SUFFIX}"


class SpecState(Enum):
    """What reading one spec file concluded."""

    OK = auto()
    UNREADABLE = auto()  # unparseable JSON, not an object, or an OSError
    MISMATCHED = auto()  # `model_type` disagrees with the filename stem


@dataclass(frozen=True)
class SpecEntry:
    """One spec on disk. `model_type` is the filename stem — the identity."""

    path: Path
    model_type: str
    state: SpecState


@dataclass(frozen=True)
class ArmaturePatch:
    """New bones go under `NO_PARENT`, deduped; drops apply before sets;
    `object_name=None` keeps it."""

    add_bones: Sequence[str] = ()
    set_inverses: Mapping[str, str] = field(default_factory=dict)
    drop_inverses: Sequence[str] = ()
    object_name: str | None = None


def create(specs_dir: Path, model_type: str) -> Path:
    """Write a new skeleton spec. Raises `FileExistsError` / `OSError`."""
    path = Spec.path_for(specs_dir, model_type)
    Spec.from_dict(schema.skeleton(model_type), path=path).create()
    return path


def delete(path: Path) -> bool:
    """`False` when it was already gone. Raises `OSError`."""
    try:
        path.unlink()
    except FileNotFoundError:
        return False
    return True


def update_armature(path: Path, patch: ArmaturePatch) -> None:
    """Raises like `Spec.load`, or `OSError` on write."""
    spec = Spec.load(path)
    armature = spec.armature
    if patch.object_name is not None:
        armature.object_name = patch.object_name
    if patch.add_bones:
        armature.required_bones = parenting.add(
            armature.required_bones, patch.add_bones
        )
    for segment in patch.drop_inverses:
        armature.bone_name_inverses.pop(segment, None)
    armature.bone_name_inverses.update(patch.set_inverses)
    spec.save()


def replace_required_bones(path: Path, required: parenting.Hierarchy) -> None:
    """Inverses and mesh roles are kept. Raises like `Spec.load`, or `ValueError`
    when `required` fails `parenting.problem`, or `OSError` on write."""
    spec = Spec.load(path)
    spec.armature.required_bones = {p: list(c) for p, c in required.items()}
    spec.save()


def set_parent(path: Path, parent: str, children: Sequence[str]) -> None:
    """Raises like `parenting.set_parent` or `Spec.load`, or `OSError` on write."""
    spec = Spec.load(path)
    armature = spec.armature
    armature.required_bones = parenting.set_parent(
        armature.required_bones, parent, children
    )
    spec.save()


def rename_bone(
    path: Path,
    name: str,
    new_name: str,
    *,
    set_inverses: Mapping[str, str] | None = None,
) -> None:
    """Raises `ValueError` if `name` is gone or `new_name` is another required bone,
    or like `Spec.load`, or `OSError` on write."""
    spec = Spec.load(path)
    armature = spec.armature
    if name not in armature.bones:
        raise ValueError(f"'{name}' is no longer a required bone.")
    if new_name != name and new_name in armature.bones:
        raise ValueError(f"'{new_name}' is already required.")
    armature.required_bones = parenting.rename(armature.required_bones, name, new_name)
    armature.bone_name_inverses.update(set_inverses or {})
    spec.save()


def delete_bone(path: Path, name: str) -> None:
    """Its children move up to its parent; inverses and mesh roles are kept.
    Raises `ValueError` if `name` is gone, or like `Spec.load`, or `OSError` on
    write."""
    spec = Spec.load(path)
    armature = spec.armature
    if name not in armature.bones:
        raise ValueError(f"'{name}' is no longer a required bone.")
    armature.required_bones = parenting.remove(armature.required_bones, name)
    spec.save()


def add_mesh_role(path: Path, name: str, meshes: list[RoleMesh]) -> None:
    """Raises `ValueError` if `name` is already a role, or like `Spec.load`, or
    `OSError` on write."""
    spec = Spec.load(path)
    if name in spec.mesh_roles:
        raise ValueError(f"'{name}' is already a mesh role.")
    spec.mesh_roles[name] = meshes
    spec.save()


def update_mesh_role(
    path: Path,
    name: str,
    new_name: str,
    edit: Callable[[list[RoleMesh]], list[RoleMesh]],
) -> None:
    """`edit` gets the role's meshes as just read, and the role keeps its position.

    Raises `ValueError` if `name` is gone or `new_name` is another role, or like
    `Spec.load`, or `OSError` on write.
    """
    spec = Spec.load(path)
    roles = spec.mesh_roles
    if name not in roles:
        raise ValueError(f"'{name}' is no longer a mesh role.")
    if new_name != name and new_name in roles:
        raise ValueError(f"'{new_name}' is already a mesh role.")
    updated = edit(roles[name])
    spec.mesh_roles = {
        (new_name if key == name else key): (updated if key == name else role)
        for key, role in roles.items()
    }
    spec.save()


def delete_mesh_role(path: Path, name: str) -> None:
    """Raises `ValueError` if `name` is gone, or like `Spec.load`, or `OSError`
    on write."""
    spec = Spec.load(path)
    if name not in spec.mesh_roles:
        raise ValueError(f"'{name}' is no longer a mesh role.")
    del spec.mesh_roles[name]
    spec.save()


def update_modifiers(
    path: Path, edit: Callable[[ModifiersSpec], ModifiersSpec]
) -> None:
    """`edit` gets the modifiers as just read. Raises like `Spec.load`, or
    `OSError` on write."""
    spec = Spec.load(path)
    spec.modifiers = edit(spec.modifiers)
    spec.save()


def list_specs(specs_dir: Path) -> list[SpecEntry]:
    """Every spec in `specs_dir`, sorted by name. A missing dir is `[]`.

    Read-only: the directory is never created. Failures are caught **per file**
    so one malformed spec can never blank the list.
    """
    return [_read(path) for path in _spec_paths(specs_dir)]


def count(specs_dir: Path) -> int:
    """How many spec files there are, without parsing any of them.

    A single-directory glob — cheap enough for a dashboard card to call inline.
    """
    return len(_spec_paths(specs_dir))


# --- internals -------------------------------------------------------------


def _spec_paths(specs_dir: Path) -> list[Path]:
    """The spec files in `specs_dir`, sorted by stem. A missing dir is `[]`."""
    try:
        paths = [path for path in specs_dir.glob(SPEC_GLOB) if path.is_file()]
    except OSError:
        return []
    return sorted(paths, key=lambda path: path.stem)


def _read(path: Path) -> SpecEntry:
    """Classify one spec file. The stem is the identity either way."""
    model_type = path.stem
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        return SpecEntry(path, model_type, SpecState.UNREADABLE)
    if not isinstance(raw, dict):
        # Valid JSON, wrong type — an array or a bare string is not a spec.
        return SpecEntry(path, model_type, SpecState.UNREADABLE)
    if raw.get("model_type") != model_type:
        return SpecEntry(path, model_type, SpecState.MISMATCHED)
    return SpecEntry(path, model_type, SpecState.OK)
