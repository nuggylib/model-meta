from pathlib import Path
from typing import cast

from rich.markup import escape
from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.containers import VerticalGroup
from textual.reactive import reactive
from textual.widgets import Button, DataTable, Input, Static

from model_meta.core.blender_bridge import SceneMesh
from model_meta.core.spec import MeshRolesSpec, RoleMesh, Spec
from model_meta.specs import mesh_roles, naming, store
from model_meta.tui.screens.confirm_modal import ConfirmModal, ConfirmModalConfig
from model_meta.tui.screens.role_mesh_modal import RoleMeshModal
from model_meta.tui.theme import MODEL_META
from model_meta.tui.widgets.button_input import ButtonInput
from model_meta.tui.widgets.editable_field import EditableField
from model_meta.tui.widgets.labeled_field import LabeledField
from model_meta.tui.widgets.pick_list import Pick, PickList
from model_meta.tui.widgets.section_description import SectionDescription
from model_meta.tui.widgets.spec_screen.role_group import RoleGroup
from model_meta.tui.widgets.spec_screen.scene_section import SceneSection


class MeshRolesSection(SceneSection):
    scene_meshes: reactive[list[SceneMesh] | None] = reactive(None, init=False)

    def __init__(self, path: Path, mesh_roles_spec: MeshRolesSpec | None):
        super().__init__(path)
        self._mesh_roles_spec = mesh_roles_spec

    def compose(self) -> ComposeResult:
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
                RoleGroup(role, meshes, editing=self.editing)
                for role, meshes in (self._mesh_roles_spec or {}).items()
            ),
            id="mesh-roles",
            classes="gap-between",
        )

    def watch_editing(self, editing: bool) -> None:
        for control in self.query("#add-role, .role-name, .delete-role, .add-meshes"):
            control.disabled = not editing

    async def save(self) -> bool:
        edited = [
            field
            for field in self.query("EditableField.role-name").results(EditableField)
            if field.has_edits
        ]
        try:
            for field in edited:
                group = field.query_ancestor(RoleGroup)
                value = field.value.strip()
                try:
                    self._rename_role(group.role, value)
                except (OSError, ValueError) as error:
                    self.notify(
                        f"Could not save {field.label}: {error}", severity="error"
                    )
                    return False
                await self._replace_role_group(group, value)
        finally:
            # A replaced group's field never posts that its edits are gone.
            self.post_message(self.EditsChanged())
        return True

    def revert(self) -> None:
        for field in self.query("EditableField.role-name").results(EditableField):
            field.revert()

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
        await self.query_one("#mesh-roles").mount(
            RoleGroup(name, [], editing=self.editing)
        )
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

    def _rename_role(self, role: str, new_name: str) -> None:
        """Raises `ValueError` for a bad name, or like `store.update_mesh_role`."""
        spec = Spec.load(self.path)
        others = {name: m for name, m in spec.mesh_roles.items() if name != role}
        if problem := self._role_name_problem(new_name, others):
            raise ValueError(problem)
        store.update_mesh_role(self.path, role, new_name, lambda meshes: meshes)

    async def _replace_role_group(self, group: RoleGroup, role: str) -> None:
        # Rebuilt, not patched: Textual can't change a mounted table's id.
        spec = self._load()
        meshes = spec.mesh_roles.get(role, []) if spec else []
        container = self.query_one("#mesh-roles")
        index = container.children.index(group)
        # Removed first: a rename that only changes case or punctuation keeps the id.
        await group.remove()
        replacement = RoleGroup(role, meshes, editing=self.editing)
        if index < len(container.children):
            await container.mount(replacement, before=index)
        else:
            await container.mount(replacement)

    def _find_role_group(self, role: str) -> RoleGroup | None:
        return next(
            (group for group in self.query(RoleGroup) if group.role == role), None
        )

    @on(Button.Pressed, ".delete-role")
    def _on_delete_role(self, event: Button.Pressed) -> None:
        self._delete_role(event.button.query_ancestor(RoleGroup).role)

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
        group = self._find_role_group(role)
        if group is None:
            return
        await group.remove()
        self.notify(f"Deleted role [b $secondary]{escape(role)}[/].")

    @on(Button.Pressed, ".add-meshes")
    def _on_add_meshes(self, event: Button.Pressed) -> None:
        self._add_meshes(event.button.query_ancestor(RoleGroup).role)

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
        self._edit_mesh(event.data_table.query_ancestor(RoleGroup).role, mesh)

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
        if group := self._find_role_group(role):
            group.set_meshes(spec.mesh_roles.get(role, []))
