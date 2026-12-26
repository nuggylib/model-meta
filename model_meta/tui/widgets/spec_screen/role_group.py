from rich.text import Text
from textual.app import ComposeResult
from textual.containers import HorizontalGroup, VerticalGroup
from textual.widgets import Button, DataTable

from model_meta.core.spec import RoleMesh
from model_meta.specs import mesh_roles, naming
from model_meta.tui.widgets.editable_field import EditableField


class RoleGroup(VerticalGroup):
    def __init__(self, role: str, meshes: list[RoleMesh], *, editing: bool):
        super().__init__()
        self.role = role
        self._meshes = meshes
        self._editing = editing

    def compose(self) -> ComposeResult:
        with HorizontalGroup():
            yield EditableField(
                label="Role", value=self.role, disabled=not self._editing
            ).add_class("role-name", "fill-width")
            yield Button(
                "DELETE",
                variant="error",
                classes="delete-role",
                disabled=not self._editing,
            )
        yield Button(
            "Add Mesh",
            compact=True,
            classes="add-meshes gap-below",
            disabled=not self._editing,
        )
        table = DataTable(
            cursor_type="row",
            id=self._table_id(self.role),
            classes="five-table-rows",
        )
        table.add_columns("mesh", "vtx_grp", "weight", "material_slots")
        table.add_rows(self._mesh_rows(self._meshes))
        yield table

    def set_meshes(self, meshes: list[RoleMesh]) -> None:
        table = self.query_one(DataTable)
        table.clear()
        table.add_rows(self._mesh_rows(meshes))

    @staticmethod
    def _table_id(role: str) -> str:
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
