import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import aclosing
from pathlib import Path
from typing import TYPE_CHECKING, TypeVar, cast

from rich.markup import escape
from textual import on, work
from textual.binding import Binding
from textual.containers import VerticalGroup
from textual.css.query import NoMatches
from textual.reactive import reactive
from textual.widgets import Static

from model_meta.core.blender_bridge import (
    Armatures,
    BridgeError,
    MeshReport,
    OpenFile,
    SceneArmature,
    SceneMesh,
    subscribe_armatures,
    subscribe_meshes,
)
from model_meta.core.spec import Spec
from model_meta.specs import naming
from model_meta.tui.screens.confirm_modal import ConfirmModal
from model_meta.tui.screens.delete_spec_modal import confirm_delete_spec
from model_meta.tui.templates.layout import Layout
from model_meta.tui.theme import MODEL_META
from model_meta.tui.widgets.app_footer import BlenderStatus
from model_meta.tui.widgets.editable_field import EditableField
from model_meta.tui.widgets.labeled_field import LabeledField
from model_meta.tui.widgets.saved_pick_list import SavedPickList
from model_meta.tui.widgets.section_description import SectionDescription
from model_meta.tui.widgets.spec_screen.armature_section import ArmatureSection
from model_meta.tui.widgets.spec_screen.mesh_roles_section import MeshRolesSection
from model_meta.tui.widgets.spec_screen.modifiers_section import ModifiersSection
from model_meta.tui.widgets.spec_screen.spec_section import SpecSection

if TYPE_CHECKING:
    from model_meta.app import ModelMetaApp

SceneData = TypeVar("SceneData", Armatures, MeshReport)


class SpecScreen(Layout):
    BINDINGS = [
        Binding("e", "edit", "Edit"),
        # Not "s" or "e": a focused Input takes them as text.
        Binding("ctrl+e", "stop_editing", "Stop editing"),
        Binding("ctrl+s", "save", "Save"),
        Binding("d", "delete_spec", "Delete spec"),
    ]

    editing: reactive[bool] = reactive(False, bindings=True, init=False)
    has_edits: reactive[bool] = reactive(False, bindings=True)
    bridge_connected: reactive[bool] = reactive(False, init=False)
    open_file: reactive[str | None] = reactive(None, init=False)
    # None until the bridge reports them, and while Blender is busy.
    scene_armatures: reactive[list[SceneArmature] | None] = reactive(None, init=False)
    scene_meshes: reactive[list[SceneMesh] | None] = reactive(None, init=False)

    def __init__(self, path: Path, models_dir: Path):
        super().__init__(page_title=f"Spec > {path.stem}")
        self.path = path
        self.models_dir = models_dir
        self.description = (
            f"This is the spec defintion for [b $primary]{path.stem}[/]. Specs define the expected attributes"
            " for all linked models. While it is possible to create a spec from scratch, it's better to have a"
            f" complete (or partially complete) model file so that {MODEL_META} can use the live Blender scene to"
            " help you create/edit your spec as conveniently as possible."
        )

    def compose_heading(self):
        yield LabeledField(
            label="Connected file",
            val=self._connected_file_text(),
            val_id="connected-file",
        )

    def compose_body(self):
        spec = self._load()
        with VerticalGroup():
            yield ArmatureSection(self.path, spec.armature if spec else None).data_bind(
                editing=SpecScreen.editing,
                bridge_connected=SpecScreen.bridge_connected,
                open_file=SpecScreen.open_file,
                scene_armatures=SpecScreen.scene_armatures,
            )
            yield MeshRolesSection(
                self.path, spec.mesh_roles if spec else None
            ).data_bind(
                editing=SpecScreen.editing,
                bridge_connected=SpecScreen.bridge_connected,
                open_file=SpecScreen.open_file,
                scene_meshes=SpecScreen.scene_meshes,
            )
            yield SectionDescription(
                label="Materials",
                description=(
                    "Add material definitions, such as 'steel', 'rust', 'gold', 'wood', etc., and"
                    f" specify which meshes {MODEL_META} should expect to use them."
                ),
            )
            yield ModifiersSection(
                self.path, spec.modifiers if spec else None
            ).data_bind(editing=SpecScreen.editing)

    def on_mount(self) -> None:
        self._follow_scene()
        # init=False: the _follow_scene above already covers the status at mount.
        self.watch(self.app, "blender_status", self._on_blender_status, init=False)

    def _on_blender_status(self, status: BlenderStatus | None) -> None:
        # Wait for bridge_version, not just running: Blender is up before its add-on listens.
        if (
            status
            and status.running
            and status.bridge_version
            and not self.bridge_connected
        ):
            self._follow_scene()

    @work(exclusive=True, group="blender-scene")
    async def _follow_scene(self) -> None:
        try:
            async with asyncio.TaskGroup() as group:
                group.create_task(
                    self._follow(subscribe_armatures(), self._keep_armatures)
                )
                group.create_task(
                    self._follow(
                        subscribe_meshes(lambda _meshes: ([], [], [])),
                        self._keep_meshes,
                    )
                )
        except* BridgeError:
            pass
        self.bridge_connected = False
        self.open_file = None
        self._keep_armatures(None)
        self._keep_meshes(None)

    async def _follow(
        self,
        messages: AsyncIterator[OpenFile | SceneData],
        keep: Callable[[SceneData | None], None],
    ) -> None:
        """`keep(None)` on each `OpenFile`: the new file's data hasn't arrived yet."""
        async with aclosing(messages):
            async for message in messages:
                if isinstance(message, OpenFile):
                    self.open_file = message.path
                    self.bridge_connected = True
                    keep(None)
                else:
                    keep(message)

    def _keep_armatures(self, message: Armatures | None) -> None:
        self.scene_armatures = None if message is None else message.armatures

    def _keep_meshes(self, message: MeshReport | None) -> None:
        self.scene_meshes = None if message is None else message.meshes

    def _connected_file_text(self) -> str:
        if not self.bridge_connected:
            return "[$text-muted]Not connected[/]"
        if self.open_file is None:
            return "[$warning]Unsaved file[/]"
        return f"[$secondary]{escape(self.open_file)}[/]"

    def watch_bridge_connected(self) -> None:
        self._update_connected_file()

    def watch_open_file(self) -> None:
        self._update_connected_file()

    def _update_connected_file(self) -> None:
        try:
            self.query_one("#connected-file", Static).update(
                self._connected_file_text()
            )
        except NoMatches:
            pass

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool:
        if action == "edit":
            return not self.editing
        if action == "stop_editing":
            return self.editing
        if action == "save":
            return self.editing and self.has_edits
        if action == "delete_spec":
            return not self.editing
        return super().check_action(action, parameters)

    def watch_editing(self, editing: bool) -> None:
        fields = self.query(EditableField)
        if editing and fields:
            fields.first().focus()

    def action_edit(self) -> None:
        self.editing = True

    def action_stop_editing(self) -> None:
        if self.has_edits:
            self._confirm_discard()
        else:
            self.editing = False

    def action_back(self) -> None:
        if self.editing:
            self.action_stop_editing()
        else:
            super().action_back()

    @work(exclusive=True, group="confirm-discard")
    async def _confirm_discard(self) -> None:
        if await self.app.push_screen_wait(ConfirmModal("Discard unsaved changes?")):
            for section in self.query(SpecSection):
                section.revert()
            self._on_edits_changed()
            self.editing = False

    def action_delete_spec(self) -> None:
        self._delete_spec()

    @work(exclusive=True, group="delete-spec")
    async def _delete_spec(self) -> None:
        app = cast("ModelMetaApp", self.app)
        results_dir = app.results_dir / naming.namespace(self.models_dir)
        if await confirm_delete_spec(app, self.path, results_dir, self.models_dir):
            self.app.pop_screen()

    @on(EditableField.EditsChanged)
    @on(SavedPickList.Changed)
    @on(SpecSection.EditsChanged)
    def _on_edits_changed(self) -> None:
        self.has_edits = any(
            field.has_edits for field in self.query(EditableField)
        ) or any(picker.has_edits for picker in self.query(SavedPickList))

    async def action_save(self) -> None:
        if invalid := [
            field.label
            for field in self.query(EditableField)
            if field.has_edits and not field.is_valid
        ]:
            self.notify(f"Fix before saving: {', '.join(invalid)}", severity="error")
            return
        for section in self.query(SpecSection):
            if not await section.save():
                return
        self.notify("Spec saved.")

    def _load(self) -> Spec | None:
        try:
            return Spec.load(self.path)
        except (OSError, ValueError) as error:
            self.notify(f"Could not read the spec: {error}", severity="error")
            return None
