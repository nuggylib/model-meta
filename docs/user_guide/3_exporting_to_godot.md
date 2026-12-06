# Exporting to Godot

Information on how you should export your model to Godot once `model-meta` has indicated that your model is good to go.

## Export as glTF 2.0

Be sure to select `glTF 2.0` as the Export option when exporting your model to Godot.

At the moment, `model-meta` is only setup to work with models that aim to be exported to Godot for a game using the Forward+ renderer. It has not been tested with other renderer types, but you're welcome to open a PR to add support for a renderer if there are any shortcomings.

> See [documentation on Godot Renderers](https://docs.godotengine.org/en/stable/tutorials/rendering/renderers.html)

## When to use `Apply Modifiers`

When exporting, there is a checkbox, `Apply Modifiers`. This will automatically apply all un-applied modifiers on export.

**Whether or not you enable this setting depends on if your model has shape keys.** When `Apply Modifiers` is enabled, shape keys are lost on export. If your model has _any_ shape keys, do not enable this setting.