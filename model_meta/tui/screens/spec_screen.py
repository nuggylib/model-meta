import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import aclosing
from pathlib import Path
from typing import TYPE_CHECKING, TypeVar, cast

from rich.markup import escape
from rich.text import Text
from textual import on, work
from textual.binding import Binding
from textual.containers import HorizontalGroup, VerticalGroup
from textual.css.query import NoMatches
from textual.reactive import reactive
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
from model_meta.core.spec import MeshRolesSpec, RoleMesh, Spec
from model_meta.specs import mesh_roles, naming, store
from model_meta.tui.screens.confirm_modal import ConfirmModal, ConfirmModalConfig
from model_meta.tui.screens.delete_spec_modal import confirm_delete_spec
from model_meta.tui.screens.role_mesh_modal import RoleMeshModal
from model_meta.tui.templates.layout import Layout
from model_meta.tui.theme import MODEL_META, MODEL_META_BRIDGE
from model_meta.tui.widgets.app_footer import BlenderStatus
from model_meta.tui.widgets.button_input import ButtonInput
from model_meta.tui.widgets.editable_field import EditableField
from model_meta.tui.widgets.labeled_field import LabeledField
from model_meta.tui.widgets.pick_list import Pick, PickList
from model_meta.tui.widgets.saved_pick_list import SavedPickList
from model_meta.tui.widgets.section_description import SectionDescription
from model_meta.tui.widgets.spec_screen.armature_section import ArmatureSection
from model_meta.tui.widgets.spec_screen.modifiers_section import ModifiersSection
from model_meta.tui.widgets.spec_screen.spec_section import SpecSection

if TYPE_CHECKING:
    from model_meta.app import ModelMetaApp

SceneData = TypeVar("SceneData", Armatures, MeshReport)
SceneItems = TypeVar("SceneItems", list[SceneArmature], list[SceneMesh])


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
            yield SectionDescription(
                label="Mesh Roles",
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
        for control in self.query("#add-role, .role-name, .delete-role, .add-meshes"):
            control.disabled = not editing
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
            for field in self.query("EditableField.role-name").results(EditableField):
                field.revert()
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
        edited = [field for field in self.query(EditableField) if field.has_edits]
        if invalid := [field.label for field in edited if not field.is_valid]:
            self.notify(f"Fix before saving: {', '.join(invalid)}", severity="error")
            return
        try:
            for field in edited:
                if not field.has_class("role-name"):
                    continue
                value = field.value.strip()
                try:
                    self._rename_role(field.saved_value, value)
                except (OSError, ValueError) as error:
                    self.notify(
                        f"Could not save {field.label}: {error}", severity="error"
                    )
                    return
                await self._replace_role_group(field, value)
        finally:
            # A replaced group's field never posts that its edits are gone.
            self._on_edits_changed()
        for section in self.query(SpecSection):
            if not await section.save():
                return
        self.notify("Spec saved.")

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
        meshes = self._from_scene(self.scene_meshes)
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

    def _load(self) -> Spec | None:
        try:
            return Spec.load(self.path)
        except (OSError, ValueError) as error:
            self.notify(f"Could not read the spec: {error}", severity="error")
            return None
