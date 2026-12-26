# [Introducing Asset Creation Guidelines 2.0 for Commerce-Ready glTF Assets](https://www.khronos.org/blog/introducing-asset-creation-guidelines-2.0-siggraph-2025)

This is a blog post by the Khronos 3D Commerce Working Group made on August 7th,
2025.

## Notes

* They're announcing version 2.0 of the [Asset Creation Guidelines](https://github.com/KhronosGroup/3DC-Asset-Creation/blob/main/asset-creation-guidelines/RealtimeAssetCreationGuidelines.md)
    * Comprehensive, continuously-updated resource designed to help 3D artists
    * glTF is the defacto standard discussed in this document, the concepts
      apply to any 3D content creation flow
* First version of the standard released in 2020
    * The landscape has advanced dramatically
* Substantial updates
    * **File formats and structure**
        * How to distribute a model as an actionable 3D file with accompanying
          textures and geometry
        * Tips for logical and consistent asset naming
        * Guidance for ensuring file format interoperability between OpenUSD for
          authoring/interchange and glTF for transmission
    * **Geometry and mesh optimization**
        * Updated, standardized guidelines for coordinate systems, scale, units,
          and origin locations (ensures consistency across platforms)
        * Best practices for creating GPU-friendly assets
        * Detailed guidelines on mesh instancing
        * Recommendations for mesh compression using techniques such as Draco
          and MeshOpt
    * **UV and Texture Guidance**
        * Advice on managing UV maps for compatibility across glTF and USDZ
        * Ways to avoid visual artifacts through careful UV island spacing,
          texel density considerations, and effective use of atlased versus
          tiled textures
        * Tips on avoiding bleed from the automatic texture scaling known as MIP
          Mapping
    * **Animation Best Practices**
        * Expanded content on efficient animation techniques, from keyframing
          strategies to advanced bone, skinning, and morphing methods
        * Tips on handling animation and ambient occlusion interactions are
          critical for maintaining visual consistency during animations
        * Guidance on the use of scaling to animate effects like growth,
          shrinkage, or pulsation, how uniform scaling prevents distortion, and
          the importance of correctly setting pivot points
    * **Material and PBR**
        * Deep dive into Physically Based Rendering (PBR) workflows
        * Introduction and explanation of "PBR Next" extensions
        * Clear guidance on material separation, transparency handling, and
          channel packing to enhance rendering performance
    * **Performance and Web Optimization**
        * Actionable recommendations for optimizing 3D assets for web delivery
          and XR experiences
        * Suggested practices for asset inspection using tools
            * [glTF Compressor](https://github.khronos.org/glTF-Compressor-Release/)
            * [glTF Asset Auditor](https://www.khronos.org/gltf/gltf-asset-auditor/)
            * [glTF Validator](https://github.khronos.org/glTF-Validator/)
