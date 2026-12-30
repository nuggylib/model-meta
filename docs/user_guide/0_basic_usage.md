# Basic Usage

This document covers the basic usage flow for `model-meta`. It is not a comprehensive user guide, but does describe the "happy path".

## Use Cases

1. Create a shared specification to use between similar [_hero_ asset](https://nhance-school.com/tools/glossary/hero-vs-background-assets) model files
2. Comprehensive "export pre-flight" model file testing (based on your specs), including:
   1. Armature existence and expected bones (plus parenting rules)
   2. Mesh existence checks (by role) to verify correct vertex group and weight is assigned (specifically for rigging)
   3. Materials setup and texture map bakes for all meshes
   4. Proper Modifier configuration (with opinionated defaults aimed at compatibility with Godot)

## First-time setup

`model-meta` does not require first-time setup, but _does_ assume that you have Blender installed in some default location.

> TODO: Ability to set non-default install locations.

## Dashboard

The Dashboard is the first screen you see in `model-meta`. This where you manage your _namespaced_ model and spec inventories.

### Creating a namespace

To create a new namespace, add a new Models Directory. After adding the new directory, a new Models Directories tab will be created for the new directory _and_ a corresponding tab will be created in the Specs table. The namespace's name will be set to the value of the last segment of the Models Directory path that you added.

For example, adding a directory, `/some/path/to/AwesomeModels` would be placed in the namespace `AwesomeModels`.

#### Namespace naming logic

`model-meta` does not require specific naming conventions for your directory names. However, this means that it WILL use different strings from the last segment of a path in some cases. For example, `/some/path/to/Weird Models` (with a space), would get the namespace `WeirdModels` (without the space).

> TODO: Document other exception cases, paying attention to platform differences in pathing

### Models Directories

When adding a new Models Directory, all `*.blend` files located in the directory will be shown in the newly-created, corresponding Models Directories tab. Backup files (e.g., `*.blend1`) are _not_ displayed.

Select a model file from the table to open the model's Results Screen.

### Specs

When adding a new Models Directory, a corresponding namespace tab gets created in the Specs table. Specs are separated by namespace. After adding a new Models Directory, the corresponding namespace will have no specs. You can either create a new spec, or copy one from another namespace.

Select a spec from the table to configure it for use with your models.

> TODO: Ability to copy specs to other namespaces.

## Next Steps

The next steps are to:
1. [Configure a spec](./1_understanding_specs.md)
2. [Use a configured spec to test a file](./2_understanding_results.md)
3. [Export to Godot once all is passing](./3_exporting_to_godot.md)
