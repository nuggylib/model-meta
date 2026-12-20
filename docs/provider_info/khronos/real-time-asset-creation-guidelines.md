# [Real-Time Asset Creation Guidelines](https://github.com/KhronosGroup/3DC-Asset-Creation/blob/main/asset-creation-guidelines/RealtimeAssetCreationGuidelines.md)

This is a *living document*. As a result, I will try to document only high-level
concepts with the expectation that I will be revisiting the source material
often.

Each of the root sections link to an additional, "full version" page. Each page
is topical enough that it's reasonable to revisit and read them regularly. They
seem to be congnizant of people's time.

## [File Structure](https://github.com/KhronosGroup/3DC-Asset-Creation/blob/main/asset-creation-guidelines/full-version/sec01_FileStructure/FileStructure.md#file-structure)

* **DCC** - *Digital Content Creation* (in the context of "DCC applications")
    * Blender is a DCC application (as is 3DS Max)
    * 3D is a subset of these tools, but 3D is main focus of Khronos
* 3D asset files are large and complex
    * CAD software can be even more complex due to parametric behavior
* 3 categories of 3D model files - *had to paraphrase - Khronos docs imply 3
  categories but only clearly-state one, being interchange files - Claude
  assisted in parsinng the doc errors*
    * **Authoring (Native) Files** *Claude-derived*
        * Full-editable source
        * No restrictions in what you can do - access to the full suite of DCC
          features for the most flexibility in your modeling
        * Proprietary file sources
        * CAD files with parametric models fall in this category as well
    * **Interchange Files**
        * Used for moving editable data between DCC applications
        * Formats include OpenUSD, `.obj` and, formerly, FBX
            * *Do not use FBX; it's deprecated*
    * **Delivery (Runtime) Files**
        * Final model file
        * Optimized for real-time rendering
        * Small, GPU-friendly
        * Formats include `glTF`/`.glb`, USDZ
* Guidelines target commercial use and assume creators are exporting to BOTH
  glTF *and* USDZ (for maximum reach)
    * This is not applicable to me; I am only interested in glTF since it's what
      Godot uses, specifically
    * USDZ would only be useful if I intend to resell or reuse the assets in
      other areas
* **Single vs multiple files**
    * glTF standard supports delivery as either:
        1. A collection of files (`.gltf`+`.bin`+textures) OR
        2. A single `.glb` file
    * When in separate files...
        * `.gltf` file is human readable JSON
        * `.bin` contains the binary data (typically geometry and animation)
        * Texture can be any image format supported by glTF:
            * `.jpg` and `.png` out-of-the-box
            * Can support `.webp` and `.ktx2` with extensions
    * In MOST commercial applications, a single `.glb` file is fine
        * BUT, separating files can be more efficient when it comes to reviewing
          textures using a configurator
* **File Structure**
    * A glTF model is composed of:
        * Scenes
            * A scene is a collection of nodes
        * Nodes
        * Meshes
            * Meshes are attached to nodes and contain one or more primitives
        * Primitives
            * Each primitive has ONE MATERIAL
                * BUT materials can contain multipe textures and use Physically
                  Based Rendering (PBR)

## [Geometry](https://github.com/KhronosGroup/3DC-Asset-Creation/blob/main/asset-creation-guidelines/full-version/sec02_Geometry/Geometry.md)

> This is a stubbed article section. I've pulled this information from their WIP
> Google doc linked at the bottom of the stubbed docs.

* Coordinate System
    * Always position models upright and facing forward
    * glTF and USDz use the **right-handed coordinate system**
        * `+Y` is up
        * `+Z` is front
        * Positive rotation is counterclockwise
    * Normal vector coordinates for glTF and USDz use the **OpenGL conventions**
        * `+X` is right
        * `+Y` is up
        * `+Z` points toward the viewer
        * glTF supports mikktspace tangent space for normal maps
* Scale
    * ALWAYS MATCH THE REAL SIZE OF THE ITEM; consumers of the model expect it
    * In glTF, **1 unit = 1 meter**; in USDz this is controlled by
      `metersPerUnit` metadata control
        * Khronos recommends setting `metersPerUnit` to `1` manually (it
          defaults to `0.01` (centimeters)
        * **NOTE: You may get a loss in accuracy when displaying the object in
          other dimensions, such as inches**
            * This is due to certain compression settings like quantization
            * Check that the application handles display of these units
              correctly
* Origin Location
    * IN GENERAL, bottom-center of the object should be positioned at
    `[0,0,0]` (origin)
        * There are exceptions; it depends on the object in question being
          modeled
        * For example, something like a cieling-mounted lamp should have its
          TOP-center face centered on `[0,0,0]`, with the rest of the object
          below it
        * The point is to model the object how it should be represented in the
          real-world (which will always be somewhat subjective based on the
          modeler, but general rules apply)
            * A modeler making a car that's BELOW the origin is most-likely
              incorrect; cars are never "below the ground" (barring any weird
              game mechanics)
* Triangles vs Quads vs Ngons
    * **glTF stores its data as triangles so it can be used directly by the GPU
      without needing to slice quads or N-gons at runtime**
        * They do this because 3D graphics perform real-time rasterization
            * Uses info from the material to determine the color of every
              on-screen pixel
            * This process relies on faces defined by 3 vertices - *triangles*
        * GPUs are designed to render these triangles quickly
    * This is actually answering a long-running debate *from the perspective of
      Khronos and the glTF standard*
        * Definitively, TRIANGLES ARE BETTER THAN QUADS
        * Cheeky little but: use quads when modeling, then apply a triangulate
          modifier
            * It's significantly easier to model using quads since you can
              predict and control edge loops much more easily than you can with
              triangles
            * **glTF only stores triangles**
                * This means your mesh may already have unexpected artifacting
                  on export that you didn't see in your DCC (the slicing seems
                  to happen on export/conversion to glTF)
                * Exporting to glTF from Blender does NOT triangulate the
                  original mesh(es); if glTF only stores triangles, it must do
                  so automatically on export via the addon  
    * They make some note about co-planar faces being an issue for slicing
        * The GPU cant tell which face belongs to which, so it will often mess
          up co-planar faces
        * This note makes me think there are legitimate reasons for having
          coplanar faces (and that they need to be triangulated before
          exporting)
            * What's weird about it is that I've always read that co-planar
              faces indicate a flaw in your mesh - I thought they should simply
              not be allowed, but this may be incorrect
    * Triangulating is important for normal maps
        * When using a normal map to bake detail from a high poly model to a low
          poly one, then you MUST triangulate BEFORE BAKING
            * **This prevents shading errors**, which can occur if a quad or
              n-gon is sliced differently than you expect
            * **Baked noral maps rely on consistent triangulation for seamless
              shading**
                * Does not apply to tiled normal maps
* Vertex Normals
    * Vertices in glTF are stored using single-indexing, which limits them to
      one kind of "attribute" each (e.g., `uv coordinate`, `normal`, `material`,
      etc.)
        * This is different from the native file types from DCCs which often
          support multi-indexing
        * Vertices are split as-needed when exported from a DCC
            * This DOES increase the vertex count of the model when loaded into
              the GPU
* Mesh Instancing
* Triangle Count and Complexity

## TO DO

These are action items for `model-meta`:

1. [ ] Ensure model is triangulated before baking textures
    * [ ] Require a triangulated copy that will be used for export (so you don't
      complicate further edits after exporting)
    * [ ] Exclude tiled normal maps
2. [ ] Confirm if the glTF Blender addon is what's responsible for triangulating
   the mesh faces
