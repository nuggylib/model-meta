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

# Every type in Blender's rna_enum_object_modifier_type_items that a mesh can
# hold: no Grease Pencil or volume-only types.
MODIFIERS = (
    "ARMATURE",
    "ARRAY",
    "BEVEL",
    "BOOLEAN",
    "BUILD",
    "CAST",
    "CLOTH",
    "COLLISION",
    "CORRECTIVE_SMOOTH",
    "CURVE",
    "DATA_TRANSFER",
    "DECIMATE",
    "DISPLACE",
    "DYNAMIC_PAINT",
    "EDGE_SPLIT",
    "EXPLODE",
    "FLUID",
    "HOOK",
    "LAPLACIANDEFORM",
    "LAPLACIANSMOOTH",
    "LATTICE",
    "MASK",
    "MESH_CACHE",
    "MESH_DEFORM",
    "MESH_SEQUENCE_CACHE",
    "MIRROR",
    "MULTIRES",
    "NODES",
    "NORMAL_EDIT",
    "OCEAN",
    "PARTICLE_INSTANCE",
    "PARTICLE_SYSTEM",
    "REMESH",
    "SCREW",
    "SHRINKWRAP",
    "SIMPLE_DEFORM",
    "SKIN",
    "SMOOTH",
    "SOFT_BODY",
    "SOLIDIFY",
    "SUBSURF",
    "SURFACE",
    "SURFACE_DEFORM",
    "TRIANGULATE",
    "UV_PROJECT",
    "UV_WARP",
    "VERTEX_WEIGHT_EDIT",
    "VERTEX_WEIGHT_MIX",
    "VERTEX_WEIGHT_PROXIMITY",
    "VOLUME_TO_MESH",
    "WARP",
    "WAVE",
    "WEIGHTED_NORMAL",
    "WELD",
    "WIREFRAME",
)

# Shape keys only survive glTF export with Apply Modifiers off, and then the
# exporter drops every modifier but Armature. A dropped modifier that changes
# the mesh makes Godot's model differ from Blender's, so it fails.
DEFAULT_ALLOWED = ("ARMATURE", "TRIANGULATE")
DEFAULT_WARN = ("COLLISION", "SURFACE")


def default_modifiers() -> dict:
    return {
        "required": {"skinned_meshes": ["ARMATURE"]},
        "allowed": list(DEFAULT_ALLOWED),
        "warn": list(DEFAULT_WARN),
        "fail": [
            name for name in MODIFIERS if name not in {*DEFAULT_ALLOWED, *DEFAULT_WARN}
        ],
    }


def skeleton(model_type: str) -> dict:
    return {
        "model_type": model_type,
        "armature": {
            "object_name": "",
            "required_bones": {parenting.NO_PARENT: []},
            "bone_name_inverses": {},
        },
        "mesh_roles": {},
        "materials": {},
        "modifiers": default_modifiers(),
    }
