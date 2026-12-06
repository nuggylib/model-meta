"""Modifiers: the four modifier lists, and building them from picks."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import replace

from model_meta.core.spec import ModifiersSpec
from model_meta.specs import schema

# `skinned_meshes` stands for `required.skinned_meshes`.
LISTS = ("skinned_meshes", "allowed", "warn", "fail")
LEVELS = ("allowed", "warn", "fail")

Picks = Mapping[str, Collection[str]]


def get(mods: ModifiersSpec, name: str) -> list[str]:
    return {
        "skinned_meshes": mods.required.skinned_meshes,
        "allowed": mods.allowed,
        "warn": mods.warn,
        "fail": mods.fail,
    }[name]


def choices(mods: ModifiersSpec) -> list[str]:
    """`MODIFIERS`, then the unknown names of every list in `LISTS` order."""
    found = [modifier for key in LISTS for modifier in get(mods, key)]
    return list(dict.fromkeys([*schema.MODIFIERS, *found]))


def level_of(picks: Picks, name: str) -> str | None:
    """The first of `LEVELS` whose picks hold `name`."""
    return next((level for level in LEVELS if name in picks[level]), None)


def locked(picks: Picks, level: str) -> set[str]:
    """Names picked in another level and not in `level`, which can't be picked there."""
    others = {name for other in LEVELS if other != level for name in picks[other]}
    return others - set(picks[level])


def apply(mods: ModifiersSpec, picks: Picks) -> ModifiersSpec:
    """Every list set to its picks in `choices` order; `skinned_meshes` keeps only
    allowed ones. `extra` is kept."""
    order = dict.fromkeys([*choices(mods), *(m for key in LISTS for m in picks[key])])
    lists = {key: [m for m in order if m in picks[key]] for key in LISTS}
    return replace(
        mods,
        required=replace(
            mods.required,
            skinned_meshes=[
                m for m in lists["skinned_meshes"] if m in picks["allowed"]
            ],
        ),
        allowed=lists["allowed"],
        warn=lists["warn"],
        fail=lists["fail"],
    )
