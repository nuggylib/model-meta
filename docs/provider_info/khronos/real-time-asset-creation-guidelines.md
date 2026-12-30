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
    * Use instances of the same mesh when you have models with repeating parts
        * For example vehicle wheels - just use one instanced copy for all
          wheels
    * Vertices of an instanced mesh only need to be stored once in the file
        * Each copy can track the transforms needed to place them in unique
          positions
        * This only works if things like wheels are **shipped with** the model -
          if you have a modular parts system, you'd simply export a single wheel
          object and then use instances of it within the game engine
        * **Each instance does not necessarily need to have the same material**
            * HOWEVER, if they do, the extension `EXT_mesh_gpu_instancing`
              allows for a **single draw call** (improves performance)
        * Ambient occlusion is a tough one - make sure to position the meshes in
          such a way that the lighting makes sense
            * For example, the shadows in the wheel wells and over the ground -
              if there was a fifth spare wheel on the back, it would look odd if
              it used the same ambient occlusion map
        * If things are animated, it might be better to not back ambient
          occlusion
* Triangle Count and Complexity
    * They no longer recommended target face counts and instead recommend using
      their [Khronos Asset Auditor](https://www.khronos.org/gltf/gltf-asset-auditor/)
        * This is a web-based version of an open-source tool
    * You should have a high poly representation to capture as much detail as
      possible
        * There are some automation tools, but it's better to bake surface
          details on to normal maps
        * An exception to the high-poly rule: if you know your mesh will only
          ever be looked at from far away, there is no point for a high poly
          model

## [UV Coordinates](https://docs.google.com/document/d/1EttaYOomLhp7K0g0KIPNiRH7l23hNf6BuNXEQqWw54o/edit?tab=t.93vyt9ce73dr#heading=h.puz4klkdcsyy)

* UV vs XYZ
    * UV coordinate system is a 2D location on an image texture that corresponds
      to a 3D point on the triangles of the model
    * If a material uses one or more textures, the rasterizer needs to know what
      pixel to paint on the screen - **it uses the UV map to do this**
    * The WIP document does not go into detail about XYZ, but XYZ is just the 3D
      space that the model exists in
        * In my experiences, UV islands correspond to sets of faces on a model -
          **use logical seams (such as door panel edges)**
* Multiple Maps
    * glTF supports more than one set of UV coordinates
        * Use this for different textures
        * One common example is to have a texture that may tile (like fabric
          covering a couch) and another set that does not repeat and map an
          ambient occlusion texture uniquely across the model
    * I've exluded information about USDz as it's not relevant to `model-meta`
        * This will change if I ever want to package models for commercial use -
          buyers expect both glTF and USDz models
        * If you do need to support both **you are limited to one UV map** (USDz
          only supports one UV map) - you CAN still do multiple on the glTF
          model, but it would mean that the glTF model differs from the USDz
          model
* UV Island Margins and MIP Mapping
    * **UV Island** - *groups of connected triangles*
    * **If two islands are directly touching each other, pixels at the edge may
      bleed over from one island to the next**
        * Much more pronounced of an issue when the resolution of a texture is
          automatically reduced with distance (called MIP Mapping)
    * Best practices
        * Use contiguous UV elements as much as possible
        * Minimize small UV shells
        * Reduce visible texture stretching/warping
        * Place UV seams where natural breaks in the model occur (door edges,
          clothing seams, etc.)
            * If not possible, place the seam in a hard-to-see spot of the
              mesh
    * **Island spacing advice**
        * Gaps between islands should be far enough apart that scaling the
          texture down to 512x512 still leaves a gap
* Atlasing
    * FOR NON-REPEATING, UNIQUE TEXTURES...
        * All of the UV coordinates should be between 0 and 1
        * Crucial for ambient occlusion so that baked lighting is unique and not
          repeated
    * **Atlased textures have less texel density than tiling**
        * Becuause of this *they can look like lower-resolution models*
        * DESPITE THIS, Khronos still recommends using atlased textures which
          greatly-increases the realism of most products
        * I am not sure if this is as useful for Godot, which notes that using
          atlases can be used to decrease the amount of texture change.
            * [Source](https://docs.godotengine.org/en/stable/tutorials/performance/gpu_optimization.html#reuse-shaders-and-materials)
        * UV Atlas layouts should have all UVs positioned in a 0-1 space
            * AVOID overlapping
            * MINIMZE wasted empty areas
            * Ensure enough space between UV Islands
* Tiling (repeating)
    * UV values that are ABOVE 1 or BELOW 0 will loop around the texture
    * Very useful for base materials (such as cloth or carbon fiber)
    * Allows for lower resolution tiles that work together to make something
      that looks much higher resolution
    * **Downsides**
        * Can be a bit eye-catching (in a negative, distracting way)
        * Typically doesn't work for ambient occlusion
    * Always author tiled textures to be **SEAMLESS**
        * Otherwise, you can easily see the edges of the tiles and it looks bad
        * Also, beware of patterns that repeat unintentionally (which is often
          only apparent after seeing the texture in a tiled setting)
    * Ensure the size of texturs match the real-world texel-size
* Overlapping UVs
    * Avoid overlapping UVs *in general*; there are some exceptions
        * Overlapping can be used if the result will look the same (can be
          useful for things like a company logo or decal that should be repeated
          in multiple parts of the model)
        * The exception likely does NOT apply if you need ambient occlusion
          (since you'll need to re-bake depending on how the lighting should be
          oriented for the AO bake)
* Texel Density
    * Make sure you give enough texel density to things that should be higher
      resolution (like logos)
    * Texel density is measured in 1D (px/m) or 2D (px/m^2)
        * 1D easier to visualize

## [Materials](https://docs.google.com/document/d/1EttaYOomLhp7K0g0KIPNiRH7l23hNf6BuNXEQqWw54o/edit?tab=t.93vyt9ce73dr#heading=h.4uynjehvnraj)

**The TL;DR:**

* Use the PBR metallic-roughness flow
* Keep *transparent* materials separate from *opaque*
* Beware glTF and USDz support different material features

Main section Notes:

* PBR Materials
    * Both glTF and USDZ use Physically-Based Rendering (PBR)
    * They differ in the *material models* they use
        * glTF uses the [glTF PBR](https://www.khronos.org/gltf/pbr) material model
        * USDZ uses the [USDPreviewSurface](https://openusd.org/release/spec_usdpreviewsurface.html) material model
    * PBR materials are easy to understand and enable a wide range of surface
      types
        * They also minimize file size and use less memory when rendering
* PBR - Metallic Roughness workflow
    * This workflow (as Khronos refers to it) **stores reflection information as
      three main variables**:
        * **Base Color** - *controls what colors are reflected*
        * **Metallic** - *controls whether a surface is metal or not*
        * **Roughness** - *controls how rough or glossy the surface is*
    * Biggest **benefit** is that it requires less textures than the Specular-Glossy
      workflow
        * Reduces download size
        * Conserves memory during rendering
    * Biggest **drawback** is that the metalness texture can cause fringing in
      the transition zones between full-metal and zero-metal areas
        * Fringing is a thin, wrongly colored outline where metal meets
          non-metal in a texture
        * [This section](https://github.com/KhronosGroup/3DC-Asset-Creation/blob/main/asset-creation-guidelines-1.0/full-version/sec05_MaterialsAndTextures/MaterialsAndTextures.md#pbr-specular-glossiness) has an example of the issue (see image footnotes)
        * It's more noticeable at lower resolutions
        * Best way to minimize the issue is to ensure good UV Texel density
* PBR - Specular-Glossy workflow
    * **Deprecated workflow in glTF; favor the Metallic-Roughness workflow
      instead**
    * This is **not a recommended workflow**; it requires an additional Specular
      texture with an alpha channel for the Glossiness
        * This can increase file size and memory use
    * Biggest **benefit** is the ability to create surfaces that are NOT
      metallic but may need a colored specular (such as silk or velvet)
        * This CAN be done in the Metallic-Roughness workflow, but it does
          require an additional specular ingredient
    * Another **benefit** is that this workflow avoids the fringing issue that
      the Metallic-Roughness workflow is sometimes susceptible to
* Single Textures in PBR Materials
    * In DCC applications, you can often compose complex textures with a visual
      programming node system
        * You **MUST** bake these down to simplified bitmap textures to deploy
          them (glTF models exported to Godot with unsupported textures will
          still export, but they won't look correct)
    * HOWEVER, **it is better to do as much as you can with the PBR Materials
      before you bake to texture maps**
        * PBR Materials **result in smaller model files** (when compared to the
          same textures baked to bitmap textures
* Channel Packing in Textures
    * Some PBR textures use **channel-packing** to store multiple textures in
      one bitmap file
    * Helps redue file size
    * Allows multiple textures to reuse the same space in memory during
      rendering
    * For example Base Color uses the red/green/blue channels for color
      information
        * Can optionally include an alpha channel for transparency information
    * ORM stores an Ambient Occlusion texture in the red channel, Roughness in
      the green, and Metallic in the blue
* Emissive or Unlit
    * Emissive mimics how parts of a surface can emit lighting (like the glow of
      a cell phone screen)
    * glTF offers an extension to allow emissive strength beyond 100% -
      renderers can then use this to enable a glow effect
    * **Unlit is a special material workflow in glTF**
        * Disables all lighting calculations for surfaces
        * Uses color values from the Base Color
        * Can be useful for interface graphics, or special effect animations
        * Unlit is not available in USDZ
* Alpha Transparency
    * Alpha can be used to control the visibility of a surface
    * Two modes are available in glTF: `alphaMode:Mask` and `alphaMode:Blend`
        * **Mask** - *creates on/off coverage and is commonly used to simulate
          geometry such as tree leaves or wire fencing*
        * **Blend** - *offers soft gradiations of visiblity such as with fur or
          smoke*
    * Alpha is used for refractive surfaces such as water or glass simply
      because there is often no other alternative
        * **It is not meant for this and will struggle; it cannot preserve
          full-strength reflections, nor can it bend light via refraction, nor
          tint refractions as with colored glass**
        * Some real-time renderers attempt to create glass-like effects by
          forcing full-strength reflections on top of materials with
          zero-strength alpha
* Transmission for Glass
    * For more accurate representation of refractive and reflective materials in
      real-time renderers, glTF can use the **Transmission** and **Volume**
      extensions
* Optimizing Transparency
    * Real-time rendering of transparency is difficult - it can impact
      performance
        * Game engines often showcase features that can still do it - for
          example, I've seen many water **shaders** (which are specific to Godot
          and NOT part of glTF) that accomplish realistic water effects
    * **Always have semi-transparent parts use separate materials from opaque
      parts**
        * Can improve real-time rendering performance
    * Transparency can also cause rendering errors when multiple transparent
      surfaces overlap
* glTF Material Extensions
    * glTF offers a number of material and texture features which extend the
      core [glTF PBR material model](https://www.khronos.org/gltf/pbr)
    * The glTF core material has:
        * Base Color
        * Alpha
        * Vertex Color
        * Ambient Occlusion
        * Roughness
        * Metallic
        * Normal
        * Emissive
        * uv0, uv1
    * glTF Material and Texture Extensions:
        * [KHR_materials_anisotropy](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_anisotropy/README.md)
        * [KHR_materials_clearcoat](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_clearcoat/README.md)
        * [KHR_materials_dispersion](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_dispersion/README.md)
        * [KHR_materials_emissive_strength](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_emissive_strength/README.md)
        * [KHR_materials_ior](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_ior/README.md)
        * [KHR_materials_iridescence](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_iridescence/README.md)
        * [KHR_materials_sheen](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_sheen/README.md)
        * [KHR_materials_specular](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_specular/README.md)
        * [KHR_materials_transmission](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_transmission/README.md)
        * [KHR_materials_unlit](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_unlit/README.md)
        * [KHR_materials_variants](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_variants/README.md)
        * [KHR_materials_volume](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_volume/README.md)
        * [KHR_texture_basisu](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_texture_basisu/README.md)
        * [KHR_texture_transform](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_texture_transform/README.md)
        * [EXT_texture_webp](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Vendor/EXT_texture_webp/README.md)
    * There are USDZ extensions as well, but since Godot does not use this
      format, I am not noting them here
    * There is also comparison information betwen glTF and USDZ, which I am also
      excluding for the same reason; Godot does not support USDZ
* Texture Coordinates
    * glTF (and USDZ) texture coordinates allow up to two UV channels to be used
    * Though it's not relevant for `model-meta`, glTF and USDZ use different UV
      origins
        * **The glTF origin is in the upper left corner**
        * USDZ origin is in the bottom left
        * Most conversion systems handle this change easily
            * However, if a texture specifies transforms to the UVs, the
              conversion gets complicated
    * It's best to avoid rotation for textures UNLESS the texture contains
      random-looking data where misalignment may not be noticed

## [Textures and Shaders](https://docs.google.com/document/d/1EttaYOomLhp7K0g0KIPNiRH7l23hNf6BuNXEQqWw54o/edit?tab=t.93vyt9ce73dr#heading=h.5q9ni0drcju3)

* **Textures** - *2D images files crucial for defining a material's appearance
  and enhancing a model's photorealism*
* **Shaders** - *Combination of 2D texture images that determine how objects
  respond to light, color, and texture; they're crucial for creating both
  realistic or visual effects*
* Khronos recommends using 2D image textures **to the power of 2** - for
  example:
    * 16, 32, 64, 128, 256, 512, 1024, 2048, 4096
    * It IS permissible to have non-square texture files; e.g., 256x512
    * The "power of 2" rule is primarily for compatibility with older systems
      that may not support non-power-of-2 texture images
* **Base Color** (a.k.a. "Albedo" or "Diffuse")
    * Base color is a **foundational aspect of a material**
        * Everything else is layered on top of it
* **Alpha Coverage**
    * Controls the visibiliy of a material
    * Two modes available:
        * *alphaMode:Mask* and *alphaMode:Blend*
        * *Mask* for things like tree leaves; "sharp edges"
        * *Blend* for things with soft gradiations; things like fur or smoke
* **Metallic**
    * Like Base Color, it is a **foundational aspect of a material**
    * Controls how the surface reflects light - from a "raw metal" surface to a
      non-metallic (dielectric) surface
* **Roughness**
    * Like Base Color and Metallic, Roughness is a **foundational aspect of a
      material**
    * Defines the micro-bumps; effectively controls how blurry or sharp
      reflections should be
* **Ambient Occlusion**
    * Used to simulate soft shadows
        * For example, model intersections or crevices (like the spaces between
          cobblestones)
* **Emission**
    * Controls the color and intensity of light being emitted by a material
    * `KHR_materials_emissive_strength` extension adds strength scalar factor to
      enable the upper limit of emissive strength to be increased
        * This extension can also act as a hint to renderers to enable bloom
          post-processing effects
    * *Emission does not typically cast light onto other surfaces; they are not
      a light source*
* **Normal**
    * Used for macro-scale bumpiness; things like grooves, pits, fibers, etc.
    * Can also be used to bake curvature from a higher-resolution model (for
      example, Mario 64 where Mario's body appears rounded, despite being a
      rather boxy base mesh)
* Texture file formats can be `PNG`, `jpg`, `ktx2`, or `webp`

## [Lighting](https://docs.google.com/document/d/1EttaYOomLhp7K0g0KIPNiRH7l23hNf6BuNXEQqWw54o/edit?tab=t.93vyt9ce73dr#heading=h.dsoa8kow9ruf)

> This section appears to be one of the more underdeveloped sections from the
> work-in-progress Google doc. They mostly just have a copied-and-pasted body of
> text from the 2020 version of the guidelines.

* Common lighting techniques:
    * **Image-Based Lighting (IBL)**
        * Uses a panoramic image used for both specular reflections (glossy
          surfaces) and soft diffuse lighting (rough surfaces)
        * [HDRIs are IBL sources](https://www.danthree.studio/en/glossary/hdri-image-based-lighting)
        * They can be created from panoramic, high-dynamic range photography or
          rendered from a computer graphics scene
            * NOTE: The Khronos sample glTF viewer can use IBL
    * **Emissive lighting**
        * Used to make "glowing" surfaces, but DOES NOT typically cast light
          onto other surfaces
        * Emissive maps can be a texture or just a solid color value

### Crucial rules for exporting assets with lighting

Lighting setups have very specific export conditions. Some things won't work
when exported, or won't look as expected. These guidelines help avoid that
problem:

* **Do not export ANY lighting, including dynamic lighting** (e.g., Direct,
  Spot, or Point Lights)
    * Lighting belongs to the scene, not the exported asset
    * To help clarify, the model dictates how it responds to light, but the
      viewer application (Blender, Godot, etc.) dictates the lighting itself
        * If lighting is baked in to a model, the viewer would have a
          self-illumated resource that it does not control (which is bad for
          production exports)
* **Do not bake lighting or shadows into your model**
    * Baked lighting/shadows cannot respond to dynamic motions
    * Emissive lighting is fine, however - things like the glow of LED screens
      or battery level indicators CAN be baked
* **Use an HDRI for your scene lighting when authoring (and NOT a single ambient
  light source)**
    * HDRIs offer natural lighting settings ensuring consistency between your
      models, materials and textures

## [Animation](https://docs.google.com/document/d/1EttaYOomLhp7K0g0KIPNiRH7l23hNf6BuNXEQqWw54o/edit?tab=t.93vyt9ce73dr#heading=h.8aivpzg33re)

> Khronos' guide is very detailed on this subject, but also prefaces it with a
> note sayingt to NOT include animations in glTF files on export since it
> significantly increases the file size. Naturally, this DOES NOT apply to
> model-meta, since these models are specifically meant to be animated for
> games. With that said, there will be many static in any game; those should NOT
> have animation data exported.

* glTF can store multiple animation tracks
    * The tracks can then be triggered by the application layer
* [Khronos cites Blender on exporting animations](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html#animations)
* Baking out each keyframe can significantly increase the file size
    * If a single animation can be referenced by multiple meshes, this is OK
        * Otherwise, it might duplicate animation data
* It IS possible to instantiate animations in glTF - [source](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#animations)
    * There are some caveats:
        * glTF 2.0 only supports animating node transforms and morph target
          weight (NOT things like material color transforms or texture
          transforms)
        * glTF 2.0 only stores the animation keyframes and does NOT define any
          runtime behavior such as:
            * Playing order
            * Auto-start
            * Loops
            * Timeline mappings
            * Etc.
* Using scaling to animate
    * This IS a supported transformation - it's useful for things like growth,
      shrinking or pulsing
    * Scaling animations are defined through **keyframes** that specify scale
      vectors at specific timestamps
    * **Always use uniform scaling to prevent distortion**
        * EXCEPTION: If you *want* weird looking/distorted animations (for
          example, in stylistic renders)
    * **Always ensure the pivot is correct**
        * Scaling operations are relative to the node's origin; incorrect pivot
          placement can lead to unexpected scaling behavior
* Keyframes
    * Keyframes define specific values for properties like translation,
      rotation, and scale at certain times
    * Each [animation channel](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#reference-animation-channel) targets a node and a specific property using
      accessors for input (timestamps) and output (values)
    * Interpolation methods such as `STEP`, `LINEAR` or `CUBICSPLINE` determine
      how values transition between keyframes
        * [Interpolation method docs](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#_animation_sampler_interpolation)
    * **Use efficient keyframing**
        * Only keyframe the properties that actually change to reduce file size
    * **Interpolation choice**
        * `LINEAR` for straightforward transitions
        * `CUBICSPLINE` for smoother, more natural transitions
* Optimizing Animations
    * Redundant keyframes are unnecessary and bloat file size
    * **Resampling** - Utilize resampling with tools like `gltf-transform
      resample` to deduplicate keyframes and optimize animation data
        * [`gltf-transform resample` docs](https://gltf-transform.dev/modules/functions/functions/resample)
        * Claims to be lossless in the summary (and it might effectively be),
          but the CLI docs claims it's "nearly" lossless
            * [Source](https://github.com/donmccurdy/glTF-Transform/blob/c5cfdeb0d57162b4d920104d2e8c203331f2810b/packages/cli/src/cli.ts#L1729-L1731)
        * It seems the intent is to be "visually" lossless, and this
          `--tolerance` flag can be used to tune the amount of deduplicated
          keyframes
    * **Precision Management** - Adjust precision of keyframe data using
      quantization to balance quality and file size
        * [`gltf-transform quantize` docs](https://gltf-transform.dev/modules/functions/functions/quantize)
* Tracks
    * In glTF, animations...
        * Consist of multiple channels, each targeting a node's property
        * Channels work together to collectively create the animation
    * **Organize channels into logical groups**
    * **Use consistent naming conventions for animations and nodes to facilitate
      easier management and editing**
* Ambient Occlusion and moving meshes
    * AO is a baked shadow effect; because it's baked, it can look incorrect on
      moving models
        * When the AO is baked, it will NOT respond to dynamic lighting
    * **Solutions**
        * Use dynamic AO (meaning, DON'T bake it into the model)
        * Tradeoff is this is more performance intensive
    * **AO Re-baking**
        * Re-bake AO maps for the different poses
        * Tradeoff is you need more AO maps for a single model (and baking
          textures is a little tedious)
    * **AO Exclusion**
        * Simply exclude AO maps for parts of the model that undergo many
          transformations
        * In general, this might be a better route for game models (excluding
          things like cracks/crevice AO, like gaps between door panels)
* Bones, Skinning and Morphing
    * Advanced animations in glTF involve skeletal structures (bones), skinning
      and morph targets
        * **Skeleton** - object containing the bones that are individually
          responsible for their own animations; bone movements can drive another
          bone (or bones) to animate in response to its own movement (for
          example, the a bone driving the first segment in a scorpion tail
          driving the "coiling" action of the other segments)
            * **Bones** - A skeleton contains at least one bone; each bone is
              typically responsible for separate animations, though this is not
              a hard requirement.
        * **Morph Targets** - Also called the **shape keys**; they enable
          vertex-level animations by interpolating between different mesh shapes
            * Ideal for things like facial expressions
        * **Weight painting** - Ensure you have the proper weights set to each
          vertex on a skinned mesh; a weight of `1.0` is 100% deformation,
          meaning the skinned mesh(es) will move exactly as much as the linked
          bone will
            * A weight of `0.5` will make the linked mesh(es) move half as much
              as the bone
            * Weight of `0.0` is no movement at all
* Looping Animations
    * Looping is typically controlled by the application or engine that plays
      the glTF animation
    * **Animations defined using keyframes are IMPLICITLY treated as a ONE-SHOT
      animation, UNLESS the playback system specifies looping behavior**
    * In other words, glTF itself does not dictate the looping behavior - you
      have to create the animation as a one-shot animation that starts and stops
      in the exact same pose (so it loops seamlessly later)
        * Then, in the application/engine that views it, it will just run the
          one-shot animation on a loop (assuming it's configured to in the
          application/engine)
        * This is common for things like walk animations in video games
* Blending animations
    * In complex scenes, you may have multiple animations (e.g., "walk", "run",
      "idle", etc.) defined in the same file
    * **glTF DOES NOT define blending between animations**
    * The engines (e.g., Godot) will blend animations using one of the following
      approaches:
        * **Crossfading** - Smooth transition between one animation to another;
          one animation's influence decreases as the other increases
        * **Additive** - Blend layers for things like waving when walking
        * **Manual** - Offers precise control over the output by directly
          interpolating transformations
    * Blending best practices
        * Structure animations with clearly-descriptive names
        * Avoid overlapping transformations (e.g., animating the same node's
          rotation in two active clips) UNLESS deliberately blending
        * Use a state machine to manage transitions

## [Levels of Details (LOD)](https://docs.google.com/document/d/1EttaYOomLhp7K0g0KIPNiRH7l23hNf6BuNXEQqWw54o/edit?tab=t.93vyt9ce73dr#heading=h.251x536bg308)

> This section appears to be entirely sourced from the 2020 version; there is a
> snippet at the top of the section showing the cutout, but there are no other
> notes.

* LOD invovles decreasing a model's complexity as the viewer gets farther away
    * A good example of BAD LOD implementation is Pokemon Scarlet/Violet with
      very obvious asset "pop-in" at low levels of detail way closer to the user
      than is normal (in my experience) - things like windmills looked terrible
* The goals of a good LOD implementation are:
    * Improve performance of the renders...
    * WITHOUT compromising PERCEIVED visual fidelity of the assets
        * Think in terms of "real world" visualizations; a beach ball up close
          would have clear reflections, shadows and obvious depth - but a beach
          ball 1000 yards away would look more-or-less like a mult-colored dot
* LODs are **different from assets authored for specific publication targets**
    * A single asset created for desktop web viewing may actually include
      several LODs designed to be swapped out based on logic embedded in the
      viewer
    * **Consider the viewer application's LOD switching logic when determining
      the number of LODs you need**
    * In general, the most-detailed LOD is considered `LOD0`, with decreasing
      levels of complexity referred to as `LOD1`, `LOD2`, `LOD3`, etc, with
      `LOD3` being the lowest LOD

## [Publishing Targets](https://docs.google.com/document/d/1EttaYOomLhp7K0g0KIPNiRH7l23hNf6BuNXEQqWw54o/edit?tab=t.93vyt9ce73dr#heading=h.e4s9nifksyr4)

> This section assumes you could exporting to any number of viewer applications,
> but `model-meta` will only ever advise around exporting to Godot. `model-meta`
> can and should be built with publishing target configurations that agree with
> Godot's best practices.

* **For a Source Asset, start with the highest quality content in PBR format,
  using high-resolution geometry and textures**
    * This asset can be the "source of truth" that gets further
      decimated/simplified into different targets
        * The guidelines say "to support a variety of viewers", but
          `model-meta`'s concern is solely exporting to Godot
        * `model-meta` needs to be opinionated in such a way that it works with
          the capabilities and limitations of Godot
* Khronos provides guidelines, but they may not evenly apply for Godot:
    * Model file size (the exported version, not the source asset) should be 5MB
      or less, ideally
    * Minimize draw calls by **consolidating meshes** and **using fewer
      materials**
    * Use 100,000 or less triangles (very subjective, but part of their
      guidelines)
    * Textures should use an aspect ratio with power-of-2 resolutions (does not
      have to be square, though)
        * The section covering Textures above has more details
        * NOT covered in the Textures section...
            * 2K is recommended for Normal maps due to sensitivity to
              artifacting on lower resolutions (worse than with Albedo)
            * Normal maps are also severely sensitive to JPG artifacts; **a 2K
              JPG would result in the same quality as a 1K PNG**
                * In other words, use PNGs for normal maps

### Supplemental information

Some claims were made in this section without much citation. I wanted to gain
some clarity around the limitations stated.

* [JPG image documentation](https://web.dev/learn/images/jpeg)
    * This is linked as support for their claim about JPGs being a problem for
      normal maps (not exact wording, but heavy implication)
    * In these docs, it's stated that JPG images may intentionally do something
      called **subsampling**, where a chroma layer is stored at a lower
      resolution
        * THIS is the problem; Normal maps contain direction data, not color -
          changes to the colors of a normal map through the subsampling process
          affects the input used for that UV coordinate differently than you
          intended simply because the JPG is "optimizing" itself
        * **Subsampling** is done as a matter of efficiency; the effect is meant
          to not really be noticeable to the human eye; the impact it has on
          normal maps was not (and should not be) factored in
    * Because of subsampling, **use PNGs for normal maps**

## [Performance & Optimization](https://docs.google.com/document/d/1EttaYOomLhp7K0g0KIPNiRH7l23hNf6BuNXEQqWw54o/edit?tab=t.93vyt9ce73dr#heading=h.j0j8et77b93n)

* Optimization is a post-process step; don't worry about optimizing when you're
  making your source asset
* Khronos provides some useful links:
    * [Khronos glTF compressor](https://github.khronos.org/glTF-Compressor-Release/)
        * Allows experimenting with texture and geometry compression in
          real-time
    * [glTF Report](https://gltf.report/)
        * View info about your asset such as draw calls, mesh count, vertex
          count, VRAM footprint, etc.
* Polygon count
    * There is no "law" on how many polygons your models should have; it's
      dependent on the end usage, generally
    * However, it's best to **only use as much geometry as is needed to achieve
      your goal**
    * Use Normal maps to capture small details that may be modeled in the base
      asset
        * Extremely powerful tool for faking fine details; things like surfaces
          with exposed wire, nuts and bolts, vehicle body vents, etc.
* Scene Graph Culling and Occlusion
    * Divide models into smaller, distinct parts to benefit from **frustum
      culling**
        * [Docs on frustum culling](https://learnopengl.com/Guest-Articles/2021/Scene/Frustum-Culling)
        * The concept behind ensuring elements that lie OUTSIDE of the camera
          frustum don't get rendered
            * Hides things that should be completely out-of-view
        * A frustum is a portion of a solid like a cone or pyramid
        * In gaming engines, the frustum referred to most-often is usually the
          **camera frustum**
    * Dividing into smaller models also allows you to benefit from **occlusion
      culling**
        * [Docs on occlusion culling](https://developer.nvidia.com/gpugems/gpugems/part-v-performance-and-practicalities/chapter-29-efficient-occlusion-culling)
        * The concept behind ensuring elements that aren't visible within the
          camera frustum don't get rendered
            * Hides things within the camera frustum, but are behind some visual
              obstacle from the perspective of the viewer
    * Both frustum culling and occlusion culling work together to improve
      overall scene performance
        * Most useful in complex scenes
* Mesh Instancing
    * Reusing a single mesh in multiple nodes is more efficient than duplicating
      mesh geometry for each node
        * Reduces file size since the mesh data is stored only once
        * Also improves performance since the mesh data is rendered only once
    * **Using mesh instancing has implications on how the mesh can be animated;
      see the Animation section above for more information**
* Texture optimization
    * ~~KTX2 and WebP are supported, but require an extension; I am focusing only
      on PNG and JPEG~~
        * They do require an extension, but it seems Godot already has support
          for this built in
        * [Importing images docs](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_images.html)
    * JPEG
        * Small file sizes (in its storage/compressed format)
        * Wide compatibility
        * Fast download
        * Slow load time
        * Uses a lot of memory (when unpacked so the GPU can use it)
        * **No alpha channel**
    * PNG
        * Highest image quality
        * Wide compatibilty
        * **Has alpha channel** (transparency)
        * Slow loading time
        * Uses a lot of memory
        * File sizes can be large
* Non-GPU Texture Optization
    * Once loaded into the GPU as bitmaps, textures consume VRAM roughly
      equivalent to thei pixel count for uncompressed formats (JPG, WebP, PNG)
    * *NOTE: This section label is kind of weird; Khronos mostly has a stub for
      this information in the guide and it's not clear what is meant by "non-GPU
      optimization)*
        * They specifically start talking about GPU usage in this section, which
          seems to run counter to this section's intent
        * EDIT: It seems they're talking about JPG, WebP and PNG as "non-GPU
          optimized textures"; the next section talks about optimized textures,
          but only discusses KTX, which is the last supported texture file type
* Mesh Optimization
    * *NOTE: this is a section in the Khronos guide, but it doesn't give any
      useful information aside from reducing the face count*
    * There are notes throughout the guide that can probably be extrapolated
      into general "mesh optimization" rules - for example:
        * Consolidating meshes
        * Dividing meshes (so that culling can hide part of the model
          when-needed)
        * Leveraging mesh instancing where appropriate
        * Adding shape keys for only the attributes you want to animate
            * Also, only exporting shape keys if your model has animations
              (otherwise, don't export that data)
        * Use PBR materials as much as possible (entirely, if you're able - but,
          you probably won't be able to except in the simplest models)
            * Generally, texture models entirely in PBR Materials, then add the
              more "exotic" styling nodes on top and bake the non-PRB Materials
              down to a texture map
        * Use PNGs for normal maps
* GLB
    * **Khronos unambiguously recommends using `.glb` for the final export
      files**
        * Single-file export
        * Faster loading times
        * More-efficiently parsed and processed by rendering engines (given its
          binary nature)
        * The only drawback is that the model files are not human-readable

## TODO

These are action items for `model-meta`:

1. [ ] Ensure model is triangulated before baking textures
    * [ ] Require a triangulated copy that will be used for export (so you don't
      complicate further edits after exporting)
    * [ ] Exclude tiled normal maps
2. [ ] Implement the [gltf-asset-auditor](https://github.com/KhronosGroup/gltf-asset-auditor)
    * This is from Khronos - use it to help evaluate the exported models
3. [ ] Check what glTF extensions Blender has already built in and if there are
   more that need to be enabled
4. [ ] Texture image file recommendation tool
    * Prevent usage of JPGs for Normal Maps
    * [X] ~~Are KTX and WepB supported texture file formats in Godot?~~
        * [Yes - see docs](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_images.html)
