from collections.abc import Callable
from contextlib import aclosing
from pathlib import Path
from typing import TYPE_CHECKING, cast

from rich.markup import escape
from textual import on, work
from textual.binding import Binding
from textual.containers import VerticalGroup
from textual.content import Content
from textual.css.query import NoMatches
from textual.reactive import reactive
from textual.validation import Function
from textual.widgets import Button, Static

from model_meta.core.blender_bridge import (
    Armatures,
    BridgeError,
    OpenFile,
    SceneArmature,
    subscribe_armatures,
)
from model_meta.core.spec import Spec
from model_meta.specs import bones, naming, parenting, store
from model_meta.tui.screens.confirm_modal import ConfirmModal, ConfirmModalConfig
from model_meta.tui.screens.delete_spec_modal import confirm_delete_spec
from model_meta.tui.templates.layout import Layout
from model_meta.tui.widgets.app_footer import BlenderStatus
from model_meta.tui.widgets.described_button import DescribedButton
from model_meta.tui.widgets.diffs_list import Diff, DiffsList
from model_meta.tui.widgets.editable_field import EditableField
from model_meta.tui.widgets.labeled_field import LabeledField
from model_meta.tui.widgets.section_description import SectionDescription
from model_meta.tui.widgets.split_row_option_list import ListOption, SplitRowOptionList
from model_meta.tui.widgets.sub_section_heading import SubSectionHeading

if TYPE_CHECKING:
    from model_meta.app import ModelMetaApp


class SpecScreen(Layout):
    BINDINGS = [
        Binding("e", "edit", "Edit"),
        # Not "s": a focused Input takes it as text.
        Binding("ctrl+s", "save", "Save"),
        Binding("d", "delete_spec", "Delete spec"),
    ]

    editing: reactive[bool] = reactive(False, bindings=True, init=False)
    has_edits: reactive[bool] = reactive(False, bindings=True)
    bridge_connected: reactive[bool] = reactive(False, init=False)
    open_file: reactive[str | None] = reactive(None, init=False)

    def __init__(self, path: Path, models_dir: Path):
        super().__init__(page_title=f"Spec > {path.stem}")
        self.path = path
        self.models_dir = models_dir
        # None until the bridge reports them, and while Blender is busy.
        self._scene_armatures: list[SceneArmature] | None = None
        self.description = (
            f"This is the spec defintion for [b $primary]{path.stem}[/]. Specs define the expected attributes"
            " for all linked models. While it is possible to create a spec from scratch, it's better to have a"
            " complete (or partially complete) model file so that model-meta can use the live Blender scene to"
            " help you create/edit your spec as conveniently as possible."
        )
        self._writers: dict[str, Callable[[str], None]] = {
            "armature-name": lambda name: store.update_armature(
                self.path, store.ArmaturePatch(object_name=name)
            ),
        }

    def compose_heading(self):
        yield LabeledField(
            label="Connected file",
            val=self._connected_file_text(),
            val_id="connected-file",
        )

    def compose_body(self):
        spec = self._load()
        with VerticalGroup():
            yield SectionDescription(
                label="Armature Configuration",
                description=(
                    "Armature specification for your model. This section describes what your expected armature is, how"
                    " many bones it should have, and how those bones should be parented within the armature itself."
                    " [$secondary]model-meta[/] assumes that you are wiring up this armature for animation driven by Godot, which is ideal"
                    " for models that need to respond to phsyics forces (such as wheels spinning or suspension arms compressing)."
                ),
            )
            yield SubSectionHeading(
                heading="Expected Armature",
                description=(
                    "The name of the armature you expect to exist in the model's scene tree."
                ),
            )
            yield EditableField(
                label="Armature Name",
                value=spec.armature.object_name if spec else "",
                validators=[
                    Function(
                        lambda name: (
                            len(name.strip().encode("utf-8")) <= bones.MAX_BYTES
                        ),
                        f"An armature name can be at most {bones.MAX_BYTES} bytes.",
                    )
                ],
                id="armature-name",
                disabled=True,
            )
            yield SubSectionHeading(
                heading="Required Bones",
                description=(
                    "The list of bones that are expected to exist within the expected armature. If the bone"
                    " has a parent, it will be listed on the right side of the corresponding row."
                ),
            )
            yield SplitRowOptionList(
                self._bone_entries(spec),
                readonly=True,
                id="required-bones",
                classes="max-five-rows gap-below",
            )
            yield DescribedButton(
                label="Sync Bones",
                description=Content.from_markup(
                    (
                        "Use this button to [$warning]override[/] the current list of bones in"
                        " the [b $primary]$armature[/] armature. This will use the currently-connected"
                        " Blender scene and populate this list if it finds a matching armature. The"
                        " currently-connected Blender file (if any) is listed at the top of this page."
                    ),
                    armature=spec.armature.object_name if spec else "",
                ),
                button_classes=["secondary"],
                id="sync-bones",
            )
            yield SubSectionHeading(
                heading="Mesh Roles",
                description=(
                    "The expected meshes in your model, grouped by their logical 'role'; for example, a vehicle"
                    " with 4 repeating wheel meshes should place them all within a 'wheel' role. 'roles' are "
                    " concepts within model-meta that group together related meshes. "
                ),
            )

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
            async with aclosing(subscribe_armatures()) as messages:
                async for message in messages:
                    if isinstance(message, OpenFile):
                        self.open_file = message.path
                        self.bridge_connected = True
                        self._scene_armatures = None
                    elif isinstance(message, Armatures):
                        self._scene_armatures = message.armatures
        except BridgeError:
            pass
        self.bridge_connected = False
        self.open_file = None
        self._scene_armatures = None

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
        if action == "save":
            return self.editing and self.has_edits
        if action == "delete_spec":
            return not self.editing
        return super().check_action(action, parameters)

    def watch_editing(self, editing: bool) -> None:
        fields = self.query(EditableField)
        for field in fields:
            field.disabled = not editing
        self.query_one("#required-bones", SplitRowOptionList).readonly = not editing
        if editing and fields:
            fields.first().focus()

    def action_edit(self) -> None:
        self.editing = True

    def action_back(self) -> None:
        if not self.editing:
            super().action_back()
        elif self.has_edits:
            self._confirm_discard()
        else:
            self.editing = False

    @work(exclusive=True, group="confirm-discard")
    async def _confirm_discard(self) -> None:
        if await self.app.push_screen_wait(ConfirmModal("Discard unsaved changes?")):
            for field in self.query(EditableField):
                field.revert()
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
    def _on_edits_changed(self) -> None:
        self.has_edits = any(field.has_edits for field in self.query(EditableField))

    def action_save(self) -> None:
        edited = [field for field in self.query(EditableField) if field.has_edits]
        if invalid := [field.label for field in edited if not field.is_valid]:
            self.notify(f"Fix before saving: {', '.join(invalid)}", severity="error")
            return
        for field in edited:
            value = field.value.strip()
            try:
                self._writers[field.id](value)
            except (OSError, ValueError) as error:
                self.notify(f"Could not save {field.label}: {error}", severity="error")
                return
            field.mark_saved(value)
        self._refresh_bones()
        self.editing = False
        self.notify("Spec saved.")

    @on(Button.Pressed, "#sync-bones Button")
    def _on_sync_bones(self) -> None:
        self._sync_bones()

    @work(exclusive=True, group="sync-bones")
    async def _sync_bones(self) -> None:
        plan = self._sync_plan()
        if plan is None:
            return
        parents, changes = plan
        accepted = await self.app.push_screen_wait(
            ConfirmModal(
                details=[
                    DiffsList(
                        [self._diff(c) for c in changes],
                        classes="fill-width max-ten-rows",
                    )
                ],
                heading=[
                    LabeledField(label="Blender file", val=self._open_file_name()),
                    LabeledField(
                        label="Spec", val=f"[$primary]{escape(self.path.stem)}[/]"
                    ),
                ],
                config=ConfirmModalConfig(
                    modal_title="Sync Bones", labels=("Decline", "Accept")
                ),
            )
        )
        if accepted:
            self._write_bones(parents)

    def _sync_plan(
        self,
    ) -> tuple[dict[str, str], list[parenting.BoneChange]] | None:
        """The scene armature's bone → parent map and its changes to the spec, or
        `None` (after a notice) when there is nothing to sync."""
        armatures = self._connected_armatures()
        if armatures is None:
            return None
        spec = self._load()
        if spec is None:
            return None
        name = spec.armature.object_name
        if not name:
            self.notify("Set an armature name before syncing bones.", severity="error")
            return None
        found = next((a for a in armatures if a.name == name), None)
        if found is None:
            self.notify(
                f"The open Blender file has no armature named [b $primary]{escape(name)}[/].",
                severity="error",
            )
            return None
        parents = {b.name: b.parent or parenting.NO_PARENT for b in found.bones}
        changes = parenting.changes(spec.armature.required_bones, parents)
        if not changes:
            self.notify(
                "Required Bones setup matches the current scene armature configuration"
                f" for [b $primary]{escape(name)}[/]! No changes made."
            )
            return None
        return parents, changes

    def _connected_armatures(self) -> list[SceneArmature] | None:
        """`None` (after a notice) when the bridge is down or Blender is busy."""
        if not self.bridge_connected:
            self.notify(
                "Blender must be running with the model-meta-bridge addon installed",
                severity="error",
            )
            return None
        if self._scene_armatures is None:
            self.notify("Blender is busy. Try again in a moment.", severity="warning")
        return self._scene_armatures

    def _write_bones(self, parents: dict[str, str]) -> None:
        try:
            store.replace_required_bones(self.path, parenting.from_parents(parents))
        except (OSError, ValueError) as error:
            self.notify(f"Could not sync bones: {error}", severity="error")
            return
        self._refresh_bones()
        self.notify("Required Bones synced.")

    def _refresh_bones(self) -> None:
        try:
            self.query_one("#required-bones", SplitRowOptionList).set_entries(
                self._bone_entries(self._load())
            )
        except NoMatches:
            pass

    def _open_file_name(self) -> str:
        if self.open_file is None:
            return "[$warning]Unsaved file[/]"
        return f"[$secondary]{escape(Path(self.open_file).name)}[/]"

    @staticmethod
    def _diff(change: parenting.BoneChange) -> Diff:
        if change.parent == parenting.NO_PARENT:
            return Diff(change.added, change.bone, "none", "$text-muted")
        return Diff(change.added, change.bone, change.parent)

    @staticmethod
    def _bone_entries(spec: Spec | None) -> list[ListOption]:
        if spec is None:
            return []
        if not spec.armature.object_name:
            return [
                ListOption("No armature set", "no-armature", label_style="b $error")
            ]
        return [
            ListOption(bone, bone, parent)
            if parent != parenting.NO_PARENT
            else ListOption(bone, bone, "none", "$text-muted")
            for bone, parent in parenting.parent_of(
                spec.armature.required_bones
            ).items()
        ]

    def _load(self) -> Spec | None:
        try:
            return Spec.load(self.path)
        except (OSError, ValueError) as error:
            self.notify(f"Could not read the spec: {error}", severity="error")
            return None
