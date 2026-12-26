from pathlib import Path

from rich.markup import escape
from textual import on, work
from textual.app import ComposeResult
from textual.content import Content
from textual.reactive import reactive
from textual.validation import Function
from textual.widgets import Button

from model_meta.core.blender_bridge import SceneArmature
from model_meta.core.spec import ArmatureSpec
from model_meta.specs import bones, parenting, store
from model_meta.tui.screens.confirm_modal import ConfirmModal, ConfirmModalConfig
from model_meta.tui.theme import MODEL_META
from model_meta.tui.widgets.described_button import DescribedButton
from model_meta.tui.widgets.diffs_list import Diff, DiffsList
from model_meta.tui.widgets.editable_field import EditableField
from model_meta.tui.widgets.section_description import SectionDescription
from model_meta.tui.widgets.spec_screen.scene_section import SceneSection
from model_meta.tui.widgets.split_row_option_list import ListOption, SplitRowOptionList
from model_meta.tui.widgets.sub_section_heading import SubSectionHeading


class ArmatureSection(SceneSection):
    scene_armatures: reactive[list[SceneArmature] | None] = reactive(None, init=False)

    def __init__(self, path: Path, armature_spec: ArmatureSpec | None):
        super().__init__(path)
        self._armature_spec = armature_spec

    def compose(self) -> ComposeResult:
        name = self._armature_spec.object_name if self._armature_spec else ""
        yield SectionDescription(
            label="Armature Configuration",
            description=(
                "Armature specification for your model. This section describes what your expected armature is, how"
                " many bones it should have, and how those bones should be parented within the armature itself."
                f" {MODEL_META} assumes that you are wiring up this armature for animation driven by Godot, which is ideal"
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
            value=name,
            validators=[
                Function(
                    lambda name: len(name.strip().encode("utf-8")) <= bones.MAX_BYTES,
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
            self._bone_entries(self._armature_spec),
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
                armature=name,
            ),
            button_classes=["secondary"],
            id="sync-bones",
            disabled=True,
        )

    def watch_editing(self, editing: bool) -> None:
        self.query_one("#armature-name", EditableField).disabled = not editing
        self.query_one("#sync-bones").disabled = not editing
        self.query_one("#required-bones", SplitRowOptionList).readonly = not editing

    async def save(self) -> bool:
        field = self.query_one("#armature-name", EditableField)
        if field.has_edits:
            value = field.value.strip()
            try:
                store.update_armature(self.path, store.ArmaturePatch(object_name=value))
            except (OSError, ValueError) as error:
                self.notify(f"Could not save {field.label}: {error}", severity="error")
                return False
            field.mark_saved(value)
        self._refresh_bones()
        return True

    def revert(self) -> None:
        self.query_one("#armature-name", EditableField).revert()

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
                heading=self._scene_heading(),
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
        """`None` after a notice when there is nothing to sync."""
        armatures = self._from_scene(self.scene_armatures)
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

    def _write_bones(self, parents: dict[str, str]) -> None:
        try:
            store.replace_required_bones(self.path, parenting.from_parents(parents))
        except (OSError, ValueError) as error:
            self.notify(f"Could not sync bones: {error}", severity="error")
            return
        self._refresh_bones()
        self.notify("Required Bones synced.")

    def _refresh_bones(self) -> None:
        spec = self._load()
        self.query_one("#required-bones", SplitRowOptionList).set_entries(
            self._bone_entries(spec.armature if spec else None)
        )

    @staticmethod
    def _diff(change: parenting.BoneChange) -> Diff:
        if change.parent == parenting.NO_PARENT:
            return Diff(change.added, change.bone, "none", "$text-muted")
        return Diff(change.added, change.bone, change.parent)

    @staticmethod
    def _bone_entries(armature: ArmatureSpec | None) -> list[ListOption]:
        if armature is None:
            return []
        if not armature.object_name:
            return [
                ListOption("No armature set", "no-armature", label_style="b $error")
            ]
        return [
            ListOption(bone, bone, parent)
            if parent != parenting.NO_PARENT
            else ListOption(bone, bone, "none", "$text-muted")
            for bone, parent in parenting.parent_of(armature.required_bones).items()
        ]
