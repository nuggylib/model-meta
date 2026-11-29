"""`armature.required_bones`: each expected parent → the exact bones it parents."""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping, Sequence

# Blender rejects an empty bone name, so this key can never be a real parent.
NO_PARENT = ""

Hierarchy = Mapping[str, Sequence[str]]


def bones(required: Hierarchy) -> list[str]:
    """Every required bone, in file order."""
    return [bone for children in required.values() for bone in children]


def parent_of(required: Hierarchy) -> dict[str, str]:
    """Each bone → its expected parent, `NO_PARENT` for a root."""
    return {bone: parent for parent, children in required.items() for bone in children}


def ancestors(bone: str, required: Hierarchy) -> set[str]:
    """Every bone above `bone`. Contains `bone` itself only on a cycle."""
    parents = parent_of(required)
    found: set[str] = set()
    parent = parents.get(bone, NO_PARENT)
    while parent != NO_PARENT and parent not in found:
        found.add(parent)
        parent = parents.get(parent, NO_PARENT)
    return found


def problem(required: Hierarchy) -> str | None:
    """Why `required` isn't one tree of exact bone names, or `None`."""
    seen: set[str] = set()
    for bone in bones(required):
        if bone == NO_PARENT:
            return "A required bone has an empty name."
        if bone in seen:
            return f"'{bone}' is listed more than once."
        seen.add(bone)
    for parent in required:
        if parent != NO_PARENT and parent not in seen:
            return f"Parent '{parent}' is not listed as a required bone."
    for bone in seen:
        if bone in ancestors(bone, required):
            return f"'{bone}' is its own ancestor."
    return None


def add(required: Hierarchy, names: Sequence[str]) -> dict[str, list[str]]:
    """`names` appended under `NO_PARENT`, skipping any already required."""
    existing = set(bones(required))
    new = [name for name in dict.fromkeys(names) if name not in existing]
    return {
        NO_PARENT: [*required.get(NO_PARENT, ()), *new],
        **{p: list(c) for p, c in required.items() if p != NO_PARENT},
    }


def rename(required: Hierarchy, old: str, new: str) -> dict[str, list[str]]:
    return {
        (new if parent == old else parent): [new if b == old else b for b in children]
        for parent, children in required.items()
    }


def remove(required: Hierarchy, gone: str) -> dict[str, list[str]]:
    """`gone` dropped, its children moved up to its parent, as Blender does."""
    above = parent_of(required)[gone]
    orphans = list(required.get(gone, ()))
    return {
        parent: [
            *(b for b in children if b != gone),
            *(orphans if parent == above else ()),
        ]
        for parent, children in required.items()
        if parent != gone
    }


def set_parent(
    required: Hierarchy, parent: str, children: Collection[str]
) -> dict[str, list[str]]:
    """`children` moved under `parent`. Raises `ValueError` for a bone that isn't
    required, or a child that is `parent` or above it."""
    known = set(bones(required))
    if parent != NO_PARENT and parent not in known:
        raise ValueError(f"'{parent}' is not a required bone.")
    above = ancestors(parent, required) | {parent}
    for child in children:
        if child not in known:
            raise ValueError(f"'{child}' is not a required bone.")
        if child in above:
            raise ValueError(f"'{child}' can't be a child of '{parent}'.")
    moved = [b for b in bones(required) if b in children]
    result = {p: [b for b in c if b not in children] for p, c in required.items()}
    return {**result, parent: [*result.get(parent, []), *moved]}


# Mesh roles' `vtx_grp` patterns still use these until mesh roles name exact bones.

_PLACEHOLDER = re.compile(r"^\{\d+\}$")


def is_placeholder(part: str) -> bool:
    """Whether one dot-separated part of a pattern is a `{n}` placeholder."""
    return bool(_PLACEHOLDER.match(part))


def match(
    pattern: str, name: str, bound: Mapping[str, str] | None = None
) -> dict[str, str] | None:
    """The placeholder bindings that make `pattern` match `name`, or `None`."""
    pattern_parts = pattern.split(".")
    name_parts = name.split(".")
    if len(pattern_parts) != len(name_parts) or pattern_parts[0] != name_parts[0]:
        return None
    bindings = dict(bound or {})
    for part, segment in zip(pattern_parts[1:], name_parts[1:], strict=True):
        if is_placeholder(part):
            if bindings.setdefault(part, segment) != segment:
                return None
        elif part != segment:
            return None
    return bindings


def generalize(names: Sequence[str]) -> str | None:
    """`names` with `{n}` wherever they differ, or `None` if bases or lengths do."""
    split = [name.split(".") for name in names]
    if len({len(parts) for parts in split}) != 1:
        return None
    parts = []
    count = 0
    for values in zip(*split, strict=True):
        if len(set(values)) == 1:
            parts.append(values[0])
        else:
            count += 1
            parts.append(f"{{{count}}}")
    if is_placeholder(parts[0]):
        return None
    return ".".join(parts)
