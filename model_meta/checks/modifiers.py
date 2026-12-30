from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace

from model_meta.checks.materials import NO_MESH
from model_meta.core.blender_bridge import MeshModifiers
from model_meta.core.results import (
    FieldCheck,
    MeshRolesResult,
    ModifiersResult,
    RoleMeshResult,
)
from model_meta.core.spec import ModifiersSpec

Facts = Callable[[list[str]], dict[str, object]]


def evaluate(
    mods: ModifiersSpec,
    roles: Mapping[str, list[RoleMeshResult]],
    report: Sequence[MeshModifiers],
) -> tuple[ModifiersResult, MeshRolesResult]:
    """The check over every role mesh in the scene, and each entry with its own.

    Pass the `report` fetched for `mesh_roles.plan`'s modifier targets.
    """
    stacks = {item.mesh: item for item in report}
    every = list(
        dict.fromkeys(
            entry.mesh
            for entries in roles.values()
            for entry in entries
            if entry.exists
        )
    )
    checked = {
        name: [
            replace(entry, modifiers=_check(mods, entry, stacks)) for entry in entries
        ]
        for name, entries in roles.items()
    }
    return _check_all(mods, every, stacks), checked


def _check(
    mods: ModifiersSpec, entry: RoleMeshResult, stacks: dict[str, MeshModifiers]
) -> ModifiersResult:
    if entry.exists:
        return _check_all(mods, [entry.mesh], stacks)
    missing = FieldCheck([{"error": NO_MESH}])
    return ModifiersResult(
        {"skinned_meshes": missing},
        FieldCheck([{"error": NO_MESH}], warning=True),
        missing,
    )


def _check_all(
    mods: ModifiersSpec, meshes: list[str], stacks: dict[str, MeshModifiers]
) -> ModifiersResult:
    def check(facts: Facts, warning: bool = False) -> FieldCheck:
        failures = []
        for mesh in meshes:
            stack = stacks[mesh]
            if stack.error is not None:
                failures.append({"mesh": mesh, "error": stack.error})
            elif found := facts(stack.modifiers):
                failures.append({"mesh": mesh, **found})
        return FieldCheck(failures, warning)

    return ModifiersResult(
        {"skinned_meshes": check(_missing(mods.required.skinned_meshes))},
        check(_present(mods.warn), warning=True),
        check(_present(mods.fail)),
    )


def _missing(required: list[str]) -> Facts:
    def facts(stack: list[str]) -> dict[str, object]:
        missing = [name for name in dict.fromkeys(required) if name not in stack]
        return {"missing": missing} if missing else {}

    return facts


def _present(listed: list[str]) -> Facts:
    def facts(stack: list[str]) -> dict[str, object]:
        present = [name for name in dict.fromkeys(stack) if name in listed]
        return {"modifiers": present} if present else {}

    return facts
