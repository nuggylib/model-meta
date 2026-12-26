# Blender Concepts

This area of the documentation tracks Blender concepts that helped navigate feature implementation.

> These are a general concept; they're not specific to Blender and are relevant to other modeling tools.

## UV Unwrapping

If you're not familiar with UV Unwrapping, just take a look at a T-shirt. Then, look at the seams. These seams are analogous to the seams in a UV map. The shape of a T-shirt cannot be made from a single, flat piece of cloth, and has to be made with several smaller pieces of cloth.

UV Unwrapping is similar; the goal is to "unfold" a mesh into a 2-D representation called the UV Map. The **islands** of a UV map each correspond to a face on its mesh and provides selected portion of the underlying texture image (the portion within the island itself).

The most common issue related to UV Unwrapping is "stretched"/"squished" textures on a face. This happens when too little or too much (respectively) of the texture is captured for that face. The fix for this is to adjust the corresponding UV island so that the _texel density_ (see below) is consistent with all other faces.

## Texel density

**Texel density** is the number of texture pixels per world unit (px/m). It describes how much of a texture is displayed on a mesh face and is controlled by adjusting the size of a mesh's UV islands.

## glTF 2.0

TODO