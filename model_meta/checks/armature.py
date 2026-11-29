from __future__ import annotations

from collections.abc import Sequence

from model_meta.core.blender_bridge import SceneArmature
from model_meta.core.results import ArmatureResult
from model_meta.core.spec import ArmatureSpec
from model_meta.specs import parenting


def evaluate(armature: ArmatureSpec, scene: Sequence[SceneArmature]) -> ArmatureResult:
    name = armature.object_name
    expected = {
        parent: children
        for parent, children in armature.required_bones.items()
        if parent != parenting.NO_PARENT and children
    }
    found = next((a for a in scene if a.name == name), None)
    if found is None:
        return ArmatureResult(
            name, False, armature.bones, {p: list(c) for p, c in expected.items()}
        )
    parents = {bone.name: bone.parent for bone in found.bones}
    wrong = {
        parent: [c for c in children if c in parents and parents[c] != parent]
        for parent, children in expected.items()
    }
    return ArmatureResult(
        name,
        True,
        [bone for bone in armature.bones if bone not in parents],
        {parent: children for parent, children in wrong.items() if children},
    )
