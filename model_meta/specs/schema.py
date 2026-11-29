"""The spec document's vocabulary and its empty skeleton."""

from __future__ import annotations

from model_meta.specs import parenting

# Godot's BaseMaterial3D.TextureParam, lowercased without the TEXTURE_ prefix.
# A material may list none, some, or all of them.
TEXTURE_MAPS = (
    "albedo",
    "metallic",
    "roughness",
    "emission",
    "normal",
    "bent_normal",
    "rim",
    "clearcoat",
    "flowmap",
    "ambient_occlusion",
    "heightmap",
    "subsurface_scattering",
    "subsurface_transmittance",
    "backlight",
    "refraction",
    "detail_mask",
    "detail_albedo",
    "detail_normal",
    "orm",
)

# Blender modifier type identifiers, curated to what comes up in Godot-bound
# work. Not Blender's full ~55 — that list drifts every release.
MODIFIERS = (
    "ARMATURE",
    "ARRAY",
    "BEVEL",
    "BOOLEAN",
    "CAST",
    "DATA_TRANSFER",
    "DECIMATE",
    "DISPLACE",
    "EDGE_SPLIT",
    "LATTICE",
    "MIRROR",
    "MULTIRES",
    "REMESH",
    "SHRINKWRAP",
    "SMOOTH",
    "SOLIDIFY",
    "SUBSURF",
    "TRIANGULATE",
    "WELD",
    "WEIGHTED_NORMAL",
)


def skeleton(model_type: str) -> dict:
    """A complete, empty-valued spec — valid shape from the first write."""
    return {
        "model_type": model_type,
        "armature": {
            "object_name": "",
            "required_bones": {parenting.NO_PARENT: []},
            "bone_name_inverses": {},
        },
        "mesh_roles": {},
        "materials": {},
        "modifiers": {
            "required": {"skinned_meshes": ["ARMATURE"]},
            "allowed": [],
            "warn": [],
            "fail": [],
        },
    }
