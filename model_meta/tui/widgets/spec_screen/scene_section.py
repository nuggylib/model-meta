from pathlib import Path
from typing import TypeVar

from rich.markup import escape
from textual.reactive import reactive

from model_meta.core.blender_bridge import SceneArmature, SceneMesh
from model_meta.tui.theme import MODEL_META_BRIDGE
from model_meta.tui.widgets.labeled_field import LabeledField
from model_meta.tui.widgets.spec_screen.spec_section import SpecSection

SceneItems = TypeVar("SceneItems", list[SceneArmature], list[SceneMesh])


class SceneSection(SpecSection):
    bridge_connected: reactive[bool] = reactive(False, init=False)
    open_file: reactive[str | None] = reactive(None, init=False)

    def _from_scene(self, data: SceneItems | None) -> SceneItems | None:
        """`None` after a notice when the bridge is down or Blender is busy."""
        if not self.bridge_connected:
            self.notify(
                f"Blender must be running with the {MODEL_META_BRIDGE} addon installed",
                severity="error",
            )
            return None
        if data is None:
            self.notify("Blender is busy. Try again in a moment.", severity="warning")
        return data

    def _scene_heading(self) -> list[LabeledField]:
        return [
            LabeledField(label="Blender file", val=self._open_file_name()),
            LabeledField(label="Spec", val=f"[$primary]{escape(self.path.stem)}[/]"),
        ]

    def _open_file_name(self) -> str:
        if self.open_file is None:
            return "[$warning]Unsaved file[/]"
        return f"[$secondary]{escape(Path(self.open_file).name)}[/]"
