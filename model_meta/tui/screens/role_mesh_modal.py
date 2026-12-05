from collections.abc import Collection, Sequence
from dataclasses import replace

from textual import on
from textual.containers import VerticalGroup
from textual.validation import Function
from textual.widget import Widget
from textual.widgets import Button, Input

from model_meta.core.spec import RoleMesh
from model_meta.specs import mesh_roles
from model_meta.tui.screens.confirm_modal import ConfirmModal, ConfirmModalConfig
from model_meta.tui.widgets.button_input import ButtonInput
from model_meta.tui.widgets.editable_field import EditableField
from model_meta.tui.widgets.labeled_input import LabeledInput
from model_meta.tui.widgets.pick_list import Pick, SinglePickList
from model_meta.tui.widgets.removable_field import RemovableField
from model_meta.tui.widgets.split_row_option_list import ListOption, SplitRowOptionList
from model_meta.tui.widgets.sub_section_heading import SubSectionHeading


class RoleMeshModal(ConfirmModal):
    def __init__(
        self,
        entry: RoleMesh,
        taken: Collection[str],
        bones: Sequence[str],
        *,
        heading: Sequence[Widget] = (),
    ) -> None:
        """`taken` is the role's other mesh names, `bones` the armature's required
        bones. `edited` holds the result after Save."""
        self._entry = entry
        self.edited: RoleMesh | None = None
        super().__init__(
            details=[
                EditableField(
                    "mesh",
                    entry.mesh,
                    [
                        _NOT_BLANK,
                        Function(
                            lambda name: name.strip() not in taken,
                            "That mesh is already in this role.",
                        ),
                    ],
                    id="mesh",
                ),
                SubSectionHeading(
                    heading="vtx_grp",
                    description=(
                        "Select the bone this mesh should move with. model-meta will expect that "
                        " all vertices in the mesh belong to AT LEAST one vertex group with the exact same string"
                        " as the name of the bone."
                    ),
                ),
                _vtx_grp_list(entry.vtx_grp, bones),
                SubSectionHeading(
                    heading="weight",
                    description=(
                        "The weight that model-meta will expect ALL vertices in this mesh to have for the specified"
                        " vertex group."
                    ),
                ),
                EditableField(
                    "weight",
                    mesh_roles.format_weight(
                        mesh_roles.DEFAULT_WEIGHT
                        if entry.weight is None
                        else entry.weight
                    ),
                    [Function(_is_weight, "Use a decimal from 0 to 1.")],
                    id="weight",
                ),
                SubSectionHeading(
                    heading="material_slots",
                    description=(
                        "Arbitrary material slots for things like specifying categories of faces"
                        " for dynamic re-coloring within Godot (ideal for custom color system)."
                    ),
                ),
                VerticalGroup(
                    *(
                        RemovableField(_slot_label(index), slot, [_NOT_BLANK])
                        for index, slot in enumerate(entry.material_slots)
                    ),
                    ButtonInput("Add", placeholder="Material slot name", id="add-slot"),
                    id="material-slots",
                ),
            ],
            heading=heading,
            config=ConfirmModalConfig(
                modal_title="Edit mesh",
                labels=("Cancel", "Save"),
                yes_classes=["secondary"],
            ),
        )

    def on_mount(self) -> None:
        self.query_one("#weight Input", Input).restrict = mesh_roles.WEIGHT_TYPING

    # Runs before ConfirmModal's own Save handler dismisses: a popped modal's
    # widgets can't be queried.
    @on(Button.Pressed, "#confirm-yes")
    def _keep_edits(self) -> None:
        weight = self.query_one("#weight", EditableField).value.strip()
        vtx_grp = self.query("#vtx-grp").only_one()
        self.edited = replace(
            self._entry,
            mesh=self.query_one("#mesh", EditableField).value.strip(),
            vtx_grp=vtx_grp.pick if isinstance(vtx_grp, SinglePickList) else None,
            weight=mesh_roles.parse_weight(weight),
            material_slots=self._slot_names(),
        )

    def _slot_names(self) -> list[str]:
        return [field.value.strip() for field in self.query(RemovableField)]

    def _can_confirm(self) -> bool:
        names = self._slot_names()
        return (
            super()._can_confirm()
            and all(field.is_valid for field in self.query(LabeledInput))
            and len(names) == len(set(names))
        )

    @on(Input.Changed)
    def _on_input_changed(self) -> None:
        self._sync_yes()

    @on(Button.Pressed, "#add-slot Button")
    async def _on_add_slot(self) -> None:
        add = self.query_one("#add-slot Input", Input)
        name = add.value.strip()
        names = self._slot_names()
        if not name:
            self.notify("Enter a material slot name.", severity="error")
            return
        if name in names:
            self.notify(f"'{name}' is already a material slot.", severity="error")
            return
        field = RemovableField(_slot_label(len(names)), "", [_NOT_BLANK])
        await self.query_one("#material-slots").mount(field, before="#add-slot")
        # After mounting, so it differs from the saved "" and shows as unsaved.
        field.value = name
        add.value = ""

    @on(Button.Pressed, "RemovableField Button")
    async def _on_remove_slot(self, event: Button.Pressed) -> None:
        field = event.button.parent
        if field is not None:
            await field.remove()
        for index, remaining in enumerate(self.query(RemovableField)):
            remaining.label = _slot_label(index)
        self._sync_yes()


_NOT_BLANK = Function(lambda text: bool(text.strip()), "Enter a name.")


def _vtx_grp_list(vtx_grp: str | None, bones: Sequence[str]) -> SplitRowOptionList:
    picks = [Pick(bone) for bone in bones]
    # Listed so a Save keeps a hand-written group that isn't a required bone.
    if vtx_grp is not None and vtx_grp not in bones:
        picks.append(Pick(vtx_grp, detail="not a required bone"))
    if not picks:
        row = ListOption("No required bones", "no-bones", label_style="$secondary")
        return SplitRowOptionList(
            [row], readonly=True, id="vtx-grp", classes="fill-width muted"
        )
    return SinglePickList(
        picks,
        [vtx_grp] if vtx_grp is not None else [],
        id="vtx-grp",
        classes="fill-width max-five-rows",
    )


def _slot_label(index: int) -> str:
    return f"Slot {index + 1}"


def _is_weight(text: str) -> bool:
    try:
        mesh_roles.parse_weight(text.strip())
    except ValueError:
        return False
    return True
