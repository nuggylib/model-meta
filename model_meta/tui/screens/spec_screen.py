import asyncio
from collections.abc import AsyncIterator, Callable, Collection, Sequence
from contextlib import aclosing
from pathlib import Path
from typing import TYPE_CHECKING, TypeVar, cast

from rich.markup import escape
from rich.text import Text
from textual import on, work
from textual.binding import Binding
from textual.containers import HorizontalGroup, VerticalGroup, VerticalScroll
from textual.content import Content
from textual.css.query import NoMatches
from textual.reactive import reactive
from textual.validation import Function
from textual.widgets import Button, DataTable, Input, Static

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
from model_meta.core.spec import MeshRolesSpec, ModifiersSpec, RoleMesh, Spec
from model_meta.specs import (
    bones,
    mesh_roles,
    modifiers,
    naming,
    parenting,
    schema,
    store,
)
from model_meta.tui.screens.confirm_modal import ConfirmModal, ConfirmModalConfig
from model_meta.tui.screens.delete_spec_modal import confirm_delete_spec
from model_meta.tui.screens.role_mesh_modal import RoleMeshModal
from model_meta.tui.templates.layout import Layout
from model_meta.tui.theme import MODEL_META, MODEL_META_BRIDGE
from model_meta.tui.widgets.app_footer import BlenderStatus
from model_meta.tui.widgets.button_input import ButtonInput
from model_meta.tui.widgets.described_button import DescribedButton
from model_meta.tui.widgets.diffs_list import Diff, DiffsList
from model_meta.tui.widgets.editable_field import EditableField
from model_meta.tui.widgets.labeled_field import LabeledField
from model_meta.tui.widgets.pick_list import Pick, PickList
from model_meta.tui.widgets.saved_pick_list import SavedPickList
from model_meta.tui.widgets.section_description import SectionDescription
from model_meta.tui.widgets.split_row_option_list import ListOption, SplitRowOptionList
from model_meta.tui.widgets.sub_section_heading import SubSectionHeading

if TYPE_CHECKING:
    from model_meta.app import ModelMetaApp

SceneData = TypeVar("SceneData", Armatures, MeshReport)
SceneItems = TypeVar("SceneItems", list[SceneArmature], list[SceneMesh])

_MODIFIER_HEADINGS = {
    "skinned_meshes": (
        "required.skinned_meshes",
        "Modifiers every role mesh must have. Only allowed modifiers can be required.",
    ),
    "allowed": ("allowed", "Modifiers a role mesh may have."),
    "warn": ("warn", "Modifiers that give a role mesh a warning."),
    "fail": ("fail", "Modifiers that fail a role mesh."),
}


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

    def __init__(self, path: Path, models_dir: Path):
        super().__init__(page_title=f"Spec > {path.stem}")
        self.path = path
        self.models_dir = models_dir
        # None until the bridge reports them, and while Blender is busy.
        self._scene_armatures: list[SceneArmature] | None = None
        self._scene_meshes: list[SceneMesh] | None = None
        # Every modifier list's rows, in order. Set in compose_body.
        self._modifier_order: list[str] = []
        self.description = (
            f"This is the spec defintion for [b $primary]{path.stem}[/]. Specs define the expected attributes"
            " for all linked models. While it is possible to create a spec from scratch, it's better to have a"
            f" complete (or partially complete) model file so that {MODEL_META} can use the live Blender scene to"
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
                disabled=True,
            )
            yield SubSectionHeading(
                heading="Mesh Roles",
                description=(
                    "The expected meshes in your model, grouped by their logical 'role'; for example, a vehicle"
                    " with 4 repeating wheel meshes should place them all within a 'wheel' role. 'roles' are "
                    f" concepts within {MODEL_META} that group together related meshes. "
                ),
            )
            yield Static(
                "To add a new mesh role, provide a name for the new role, then click the 'Add Role' button.",
                classes="gap-below",
            )
            add_role = ButtonInput(
                btn_label="Add Role", placeholder="Mesh role name", id="add-role"
            )
            # Set, not passed: one more ButtonInput argument trips ruff's PLR0913.
            add_role.disabled = True
            yield add_role
            yield VerticalGroup(
                *(
                    self._role_group(role, meshes)
                    for role, meshes in (spec.mesh_roles if spec else {}).items()
                ),
                id="mesh-roles",
            )
            yield SectionDescription(
                label="Modifiers",
                description=(
                    "The modifier configuration for the spec. You don't have as much liberty with modifier choices"
                    f" given the limitations from Godot; most of them are not supported in Godot. {MODEL_META} keeps your"
                    " base configuration to settings that are compatible with Godot. You are able to alter these settings,"
                    " but do so at your own risk. [$warning]It's up to you to ensure your model is compatible with atypical"
                    " selections.[/]"
                ),
            )
            yield DescribedButton(
                label="Reset to Defaults",
                description=(
                    "Use this button to [$warning]override[/] this spec's Modifiers settings with"
                    f" the {MODEL_META} defaults. A confirmation shows every change first."
                ),
                button_classes=["secondary"],
                id="reset-modifiers",
                disabled=True,
            )
            saved = {
                key: modifiers.get(spec.modifiers, key) if spec else []
                for key in modifiers.LISTS
            }
            self._modifier_order = (
                modifiers.choices(spec.modifiers) if spec else list(schema.MODIFIERS)
            )
            for key in modifiers.LISTS:
                heading, description = _MODIFIER_HEADINGS[key]
                yield SubSectionHeading(heading=heading, description=description)
                yield self._modifier_group(key, saved)

    def on_mount(self) -> None:
        self._follow_scene()
        # init=False: the _follow_scene above already covers the status at mount.
        self.watch(self.app, "blender_status", self._on_blender_status, init=False)

    def _modifier_group(self, key: str, picks: modifiers.Picks) -> HorizontalGroup:
        picker = SavedPickList(
            self._modifier_picks(key, picks),
            list(picks[key]),
            readonly=not self.editing,
            id=f"modifiers-{key}",
            classes="max-five-rows",
        )
        return HorizontalGroup(
            picker,
            self._selections_panel(
                self._selections(picker.picked, picker.saved),
                id=f"modifiers-{key}-panel",
            ),
            classes="columns gap-below",
        )

    @staticmethod
    def _selections_panel(content: Content, id: str | None = None) -> VerticalScroll:
        return VerticalScroll(Static(content, id=id), classes="panel max-five-rows")

    def _modifier_picks(self, key: str, picks: modifiers.Picks) -> list[Pick]:
        if key == "skinned_meshes":
            return [
                Pick(name) for name in self._modifier_order if name in picks["allowed"]
            ]
        locked = modifiers.locked(picks, key)
        return [
            Pick(name, locked=name in locked, detail=self._level_detail(picks, name))
            for name in self._modifier_order
        ]

    @staticmethod
    def _level_detail(picks: modifiers.Picks, name: str) -> str | None:
        level = modifiers.level_of(picks, name)
        return None if level is None else f"level: {level}"

    @staticmethod
    def _selections(picked: Sequence[str], saved: Collection[str]) -> Content:
        groups = (
            ("Saved:", "$success", [n for n in picked if n in saved]),
            ("Unsaved:", "$warning", [n for n in picked if n not in saved]),
            ("Unsaved Removals:", "$error", [n for n in saved if n not in picked]),
        )
        lines = [
            line
            for heading, style, names in groups
            if names
            for line in (
                Content.styled(heading, f"bold {style}"),
                *(Content(f"- {name}") for name in names),
            )
        ]
        if not lines:
            return Content.styled("No modifiers", "$text-muted")
        return Content("\n").join(lines)

    def _modifier_pickers(self) -> dict[str, SavedPickList]:
        return {
            key: self.query_one(f"#modifiers-{key}", SavedPickList)
            for key in modifiers.LISTS
        }

    def _refresh_modifiers(self) -> None:
        pickers = self._modifier_pickers()
        picks = {key: picker.picked for key, picker in pickers.items()}
        for key, picker in pickers.items():
            picker.set_picks(self._modifier_picks(key, picks))
            self.query_one(f"#modifiers-{key}-panel", Static).update(
                self._selections(picker.picked, picker.saved)
            )

    @on(SavedPickList.Changed)
    def _on_modifier_picked(self) -> None:
        self._refresh_modifiers()
        self._on_edits_changed()

    def _role_group(self, role: str, meshes: list[RoleMesh]) -> VerticalGroup:
        return VerticalGroup(
            HorizontalGroup(
                EditableField(
                    label="Role", value=role, disabled=not self.editing
                ).add_class("role-name", "fill-width"),
                Button(
                    "DELETE",
                    variant="error",
                    name=role,
                    classes="delete-role",
                    disabled=not self.editing,
                ),
            ),
            Button(
                "Add Mesh",
                compact=True,
                name=role,
                classes="add-meshes gap-below",
                disabled=not self.editing,
            ),
            self._role_table(role, meshes),
        )

    @on(Button.Pressed, "#add-role Button")
    async def _on_add_role(self) -> None:
        field = self.query_one("#add-role Input", Input)
        name = field.value.strip()
        spec = self._load()
        if spec is None:
            return
        if problem := self._role_name_problem(name, spec.mesh_roles):
            self.notify(problem, severity="error")
            return
        try:
            store.add_mesh_role(self.path, name, [])
        except (OSError, ValueError) as error:
            self.notify(f"Could not add the role: {error}", severity="error")
            return
        await self.query_one("#mesh-roles").mount(self._role_group(name, []))
        field.value = ""
        self.notify(f"Added role [b $secondary]{escape(name)}[/].")

    @staticmethod
    def _role_name_problem(name: str, roles: MeshRolesSpec) -> str | None:
        if problem := mesh_roles.validate_name(name, roles):
            return problem
        # Two names with one kebab form would share a table id.
        if any(naming.kebab(role) == naming.kebab(name) for role in roles):
            return f"'{name}' is too close to an existing role name."
        return None

    def _role_table(self, role: str, meshes: list[RoleMesh]) -> DataTable:
        table = DataTable(
            cursor_type="row",
            name=role,
            id=self._role_table_id(role),
            classes="gap-below five-table-rows",
        )
        table.add_columns("mesh", "vtx_grp", "weight", "material_slots")
        table.add_rows(self._mesh_rows(meshes))
        return table

    @staticmethod
    def _role_table_id(role: str) -> str:
        # A prefix: an id can't start with a digit, and a role name can.
        return f"mesh-role-{naming.kebab(role)}"

    def _mesh_rows(self, meshes: list[RoleMesh]) -> list[tuple[Text, ...]]:
        # DataTable renders Rich Text, which can't resolve theme variables.
        not_set = Text("<not set>", style=self.app.theme_variables["accent"])
        return [
            (
                Text(m.mesh),
                not_set if m.vtx_grp is None else Text(m.vtx_grp),
                not_set
                if m.weight is None
                else Text(mesh_roles.format_weight(m.weight)),
                Text(mesh_roles.format_material_slots(m.material_slots)),
            )
            for m in meshes
        ]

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
        self._scene_armatures = None if message is None else message.armatures

    def _keep_meshes(self, message: MeshReport | None) -> None:
        self._scene_meshes = None if message is None else message.meshes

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
        for field in fields:
            field.disabled = not editing
        for control in self.query(
            "#sync-bones, #add-role, #reset-modifiers, .delete-role, .add-meshes"
        ):
            control.disabled = not editing
        self.query_one("#required-bones", SplitRowOptionList).readonly = not editing
        for picker in self.query(SavedPickList):
            picker.readonly = not editing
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
            for field in self.query(EditableField):
                field.revert()
            for picker in self.query(SavedPickList):
                picker.revert()
            self._refresh_modifiers()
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
    def _on_edits_changed(self) -> None:
        self.has_edits = any(
            field.has_edits for field in self.query(EditableField)
        ) or any(picker.has_edits for picker in self.query(SavedPickList))

    async def action_save(self) -> None:
        edited = [field for field in self.query(EditableField) if field.has_edits]
        if invalid := [field.label for field in edited if not field.is_valid]:
            self.notify(f"Fix before saving: {', '.join(invalid)}", severity="error")
            return
        try:
            for field in edited:
                value = field.value.strip()
                renames_role = field.has_class("role-name")
                try:
                    if renames_role:
                        self._rename_role(field.saved_value, value)
                    else:
                        self._writers[cast(str, field.id)](value)
                except (OSError, ValueError) as error:
                    self.notify(
                        f"Could not save {field.label}: {error}", severity="error"
                    )
                    return
                if renames_role:
                    await self._replace_role_group(field, value)
                else:
                    field.mark_saved(value)
        finally:
            # A replaced group's field never posts that its edits are gone.
            self._on_edits_changed()
        if not self._save_modifiers():
            return
        self._refresh_bones()
        self.notify("Spec saved.")

    def _save_modifiers(self) -> bool:
        """`False` after an error notice."""
        pickers = self._modifier_pickers()
        if not any(picker.has_edits for picker in pickers.values()):
            return True
        return self._write_modifiers(
            {key: picker.picked for key, picker in pickers.items()}
        )

    def _write_modifiers(self, picks: modifiers.Picks) -> bool:
        """Every list ends up showing the file as written, unsaved picks dropped.
        `False` after an error notice."""
        try:
            store.update_modifiers(self.path, lambda mods: modifiers.apply(mods, picks))
        except (OSError, ValueError) as error:
            self.notify(f"Could not save Modifiers: {error}", severity="error")
            return False
        spec = self._load()
        if spec is None:
            return False
        # A hand edit may have added a name the rows don't list yet.
        self._modifier_order = list(
            dict.fromkeys([*self._modifier_order, *modifiers.choices(spec.modifiers)])
        )
        for key, picker in self._modifier_pickers().items():
            picker.mark_saved(modifiers.get(spec.modifiers, key))
        self._refresh_modifiers()
        self._on_edits_changed()
        return True

    @staticmethod
    def _differs_from_defaults(
        saved: ModifiersSpec, defaults: ModifiersSpec, key: str
    ) -> bool:
        return set(modifiers.get(saved, key)) != set(modifiers.get(defaults, key))

    @classmethod
    def _reset_selections(
        cls, saved: ModifiersSpec, defaults: ModifiersSpec, key: str
    ) -> Content:
        if not cls._differs_from_defaults(saved, defaults, key):
            return Content.styled("No change", "$text-muted")
        return cls._selections(modifiers.get(defaults, key), modifiers.get(saved, key))

    @on(Button.Pressed, "#reset-modifiers Button")
    def _on_reset_modifiers(self) -> None:
        self._reset_modifiers()

    @work(exclusive=True, group="reset-modifiers")
    async def _reset_modifiers(self) -> None:
        spec = self._load()
        if spec is None:
            return
        defaults = ModifiersSpec.from_dict(schema.default_modifiers())
        if not any(
            self._differs_from_defaults(spec.modifiers, defaults, key)
            for key in modifiers.LISTS
        ):
            self.notify(
                f"Modifiers settings already match the {MODEL_META} defaults! No changes made."
            )
            return
        changes = [
            widget
            for key in modifiers.LISTS
            for widget in (
                SubSectionHeading(*_MODIFIER_HEADINGS[key]),
                self._selections_panel(
                    self._reset_selections(spec.modifiers, defaults, key)
                ),
            )
        ]
        confirmed = await self.app.push_screen_wait(
            ConfirmModal(
                Content.from_markup(
                    "[b $warning]Reset Modifiers settings for spec [$primary]$name[/]"
                    " to default?[/]",
                    name=self.path.stem,
                ),
                details=[
                    Static(
                        "Do you want to reset this spec's Modifiers settings to the"
                        f" {MODEL_META} default settings? The default settings are configured"
                        " to ensure compatibility when exported to Godot;"
                        f" {MODEL_META} is not able to preserve unique configurations that"
                        " may conflict with the default settings. The following changes"
                        " will be made:"
                    ),
                    *changes,
                ],
                config=ConfirmModalConfig(
                    modal_title="Reset Modifiers", labels=("Cancel", "Confirm")
                ),
            )
        )
        if confirmed and self._write_modifiers(
            {key: modifiers.get(defaults, key) for key in modifiers.LISTS}
        ):
            self.notify("Modifiers reset to defaults.")

    def _rename_role(self, role: str, new_name: str) -> None:
        """Raises `ValueError` for a bad name, or like `store.update_mesh_role`."""
        spec = Spec.load(self.path)
        others = {name: m for name, m in spec.mesh_roles.items() if name != role}
        if problem := self._role_name_problem(new_name, others):
            raise ValueError(problem)
        store.update_mesh_role(self.path, role, new_name, lambda meshes: meshes)

    async def _replace_role_group(self, field: EditableField, role: str) -> None:
        # Rebuilt, not patched: Textual can't change a mounted table's id.
        group = cast(VerticalGroup, cast(HorizontalGroup, field.parent).parent)
        spec = self._load()
        meshes = spec.mesh_roles.get(role, []) if spec else []
        await self.query_one("#mesh-roles").mount(
            self._role_group(role, meshes), before=group
        )
        await group.remove()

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

    @on(Button.Pressed, ".delete-role")
    def _on_delete_role(self, event: Button.Pressed) -> None:
        self._delete_role(cast(str, event.button.name))

    @work(exclusive=True, group="delete-role")
    async def _delete_role(self, role: str) -> None:
        confirmed = await self.app.push_screen_wait(
            ConfirmModal(
                f"Delete role {role}?",
                config=ConfirmModalConfig(modal_title="Delete Role"),
            )
        )
        if not confirmed:
            return
        try:
            store.delete_mesh_role(self.path, role)
        except (OSError, ValueError) as error:
            self.notify(f"Could not delete the role: {error}", severity="error")
            return
        try:
            table = self.query_one(f"#{self._role_table_id(role)}", DataTable)
        except NoMatches:
            return
        if table.parent is not None:
            await table.parent.remove()
        self.notify(f"Deleted role [b $secondary]{escape(role)}[/].")

    @on(Button.Pressed, ".add-meshes")
    def _on_add_meshes(self, event: Button.Pressed) -> None:
        self._add_meshes(cast(str, event.button.name))

    @work(exclusive=True, group="add-meshes")
    async def _add_meshes(self, role: str) -> None:
        meshes = self._from_scene(self._scene_meshes)
        if meshes is None:
            return
        spec = self._load()
        if spec is None:
            return
        picker = PickList(
            [self._pick(mesh.name, role, spec.mesh_roles) for mesh in meshes],
            classes="fill-width max-ten-rows",
        )
        saved = await self.app.push_screen_wait(
            ConfirmModal(
                details=[picker],
                heading=self._role_heading(role),
                config=ConfirmModalConfig(
                    modal_title="Add meshes", labels=("Cancel", "Save")
                ),
            )
        )
        if saved and picker.picked:
            self._write_meshes(role, picker.picked)

    @staticmethod
    def _pick(mesh: str, role: str, roles: MeshRolesSpec) -> Pick:
        others = sum(
            any(entry.mesh == mesh for entry in entries)
            for name, entries in roles.items()
            if name != role
        )
        return Pick(
            mesh,
            locked=any(entry.mesh == mesh for entry in roles.get(role, [])),
            detail=f"{others} other role{'' if others == 1 else 's'}"
            if others
            else None,
        )

    def _write_meshes(self, role: str, meshes: list[str]) -> None:
        def add(entries: list[RoleMesh]) -> list[RoleMesh]:
            # Against the file as just read, so a hand edit can't duplicate one.
            known = {entry.mesh for entry in entries}
            return [
                *entries,
                *(
                    RoleMesh(mesh, weight=mesh_roles.DEFAULT_WEIGHT)
                    for mesh in meshes
                    if mesh not in known
                ),
            ]

        try:
            store.update_mesh_role(self.path, role, role, add)
        except (OSError, ValueError) as error:
            self.notify(f"Could not add meshes: {error}", severity="error")
            return
        self._refresh_role(role)
        self.notify(f"Meshes added to [b $secondary]{escape(role)}[/].")

    @on(DataTable.RowSelected)
    def _on_mesh_selected(self, event: DataTable.RowSelected) -> None:
        if not self.editing:
            return
        mesh = cast(Text, event.data_table.get_row(event.row_key)[0]).plain
        self._edit_mesh(cast(str, event.data_table.name), mesh)

    @work(exclusive=True, group="edit-mesh")
    async def _edit_mesh(self, role: str, mesh: str) -> None:
        spec = self._load()
        if spec is None:
            return
        entries = spec.mesh_roles.get(role, [])
        entry = next((e for e in entries if e.mesh == mesh), None)
        if entry is None:
            self.notify(
                f"[b $primary]{escape(mesh)}[/] is no longer in [b $secondary]{escape(role)}[/].",
                severity="error",
            )
            return
        modal = RoleMeshModal(
            entry,
            {e.mesh for e in entries if e.mesh != mesh},
            spec.armature.bones,
            heading=self._role_heading(role),
        )
        if await self.app.push_screen_wait(modal) and modal.edited is not None:
            self._write_mesh(role, mesh, modal.edited)

    def _write_mesh(self, role: str, mesh: str, edited: RoleMesh) -> None:
        def swap(entries: list[RoleMesh]) -> list[RoleMesh]:
            # Against the file as just read, so a hand edit isn't overwritten.
            names = [entry.mesh for entry in entries]
            if mesh not in names:
                raise ValueError(f"'{mesh}' is no longer in this role.")
            if edited.mesh != mesh and edited.mesh in names:
                raise ValueError(f"'{edited.mesh}' is already in this role.")
            return [edited if entry.mesh == mesh else entry for entry in entries]

        try:
            store.update_mesh_role(self.path, role, role, swap)
        except (OSError, ValueError) as error:
            self.notify(f"Could not save {mesh}: {error}", severity="error")
            return
        self._refresh_role(role)
        self.notify(f"Saved [b $primary]{escape(edited.mesh)}[/].")

    def _role_heading(self, role: str) -> list[LabeledField]:
        return [
            *self._scene_heading(),
            LabeledField(label="Role", val=f"[$secondary]{escape(role)}[/]"),
        ]

    def _refresh_role(self, role: str) -> None:
        spec = self._load()
        if spec is None:
            return
        try:
            table = self.query_one(f"#{self._role_table_id(role)}", DataTable)
        except NoMatches:
            return
        table.clear()
        table.add_rows(self._mesh_rows(spec.mesh_roles.get(role, [])))

    def _sync_plan(
        self,
    ) -> tuple[dict[str, str], list[parenting.BoneChange]] | None:
        """The scene armature's bone → parent map and its changes to the spec, or
        `None` (after a notice) when there is nothing to sync."""
        armatures = self._from_scene(self._scene_armatures)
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

    def _from_scene(self, data: SceneItems | None) -> SceneItems | None:
        """Pass `_scene_armatures` or `_scene_meshes`. `None` (after a notice) when
        the bridge is down or Blender is busy."""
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
