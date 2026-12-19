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
