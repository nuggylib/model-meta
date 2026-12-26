from __future__ import annotations

import re
from collections.abc import Collection, Sequence
from decimal import Decimal

from model_meta.specs import schema


def validate_name(name: str, existing: Collection[str]) -> str | None:
    """Why `name` can't be a new role name, or `None`. Pass it trimmed."""
    if not name:
        return "Enter a role name."
    if name in existing:
        return f"'{name}' is already a mesh role."
    return None


DEFAULT_WEIGHT = 1.0

# Input.restrict checks every partial value, so "", "." and "1." must pass too.
WEIGHT_TYPING = r"(0?\.[0-9]*|0|1(\.0*)?)?"


def parse_weight(text: str) -> float:
    """The `weight` that `text` names, else `ValueError`. Pass it trimmed."""
    if not text:
        raise ValueError("Enter a weight.")
    if not re.fullmatch(r"[0-9]+\.?[0-9]*|\.[0-9]+", text):
        raise ValueError("The weight must be a decimal number.")
    weight = float(text)
    if not 0 <= weight <= 1:
        raise ValueError("The weight must be between 0 and 1.")
    return weight


def format_weight(value: float) -> str:
    # str() would give "1e-07", which parse_weight rejects on an unchanged re-save.
    return format(Decimal(repr(value)), "f")


def parse_material_slots(text: str) -> list[str]:
    """The slot names `text` lists, `[]` when blank, else `ValueError`. Pass it trimmed."""
    if not text:
        return []
    slots = [name.strip() for name in text.split(",")]
    if "" in slots:
        raise ValueError("A material slot name is blank.")
    for index, name in enumerate(slots):
        if name in slots[:index]:
            raise ValueError(f"'{name}' is listed twice.")
    return slots


def format_material_slots(slots: Sequence[str]) -> str:
    return ", ".join(slots)


def texture_choices(current: Sequence[str]) -> list[str]:
    """`TEXTURE_MAPS`, then `current`'s unknown names in first-seen order."""
    return list(dict.fromkeys([*schema.TEXTURE_MAPS, *current]))


def order_texture_maps(checked: Collection[str], current: Sequence[str]) -> list[str]:
    return [name for name in texture_choices(current) if name in checked]
