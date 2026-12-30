from textual.containers import VerticalGroup
from textual.content import Content

from model_meta.core.results import MeshRolesResult
from model_meta.core.spec import MeshRolesSpec
from model_meta.tui.widgets.model_report.tests_section import (
    TestResult,
    TestRow,
    TestsSection,
)


class MeshRoleReport(VerticalGroup):
    def __init__(
        self,
        mesh_roles_spec: MeshRolesSpec,
        mesh_roles_result: MeshRolesResult,
    ):
        super().__init__()
        self._mesh_roles_spec = mesh_roles_spec
        self._mesh_roles_result = mesh_roles_result

    def compose(self):
        yield TestsSection(
            title="Mesh Roles",
            description="Health checks to ensure all meshes in your model are setup properly for export.",
            rows=self._generate_rows(),
            fixes=self._collect_fixes(),
        )

    def _generate_rows(self) -> list[TestRow]:
        mesh_rows: list[TestRow] = []
        vtx_grp_rows: list[TestRow] = []
        weight_rows: list[TestRow] = []
        uv_unwrap_rows: list[TestRow] = []
        for role in self._mesh_roles_spec:  # remember: role is just the name for the mesh role and is not something in Blender
            for result in self._mesh_roles_result.get(role, []):
                mesh_rows.append(
                    TestRow(
                        f"mesh > {role}",
                        f"expects {result.mesh}",
                        TestResult.of(result.exists),
                    )
                )
                vtx_grp_rows.append(
                    TestRow(
                        f"vertex group > {result.mesh}",
                        "vertices assigned",
                        TestResult.of(result.vtx_grp.passed),
                    )
                )
                weight_rows.append(
                    TestRow(
                        f"weight > {result.mesh}",
                        "correct weight",
                        TestResult.of(result.weight.passed),
                    )
                )
                if result.uv_unwrap is not None:
                    # A failure without a mesh (an add-on too old for UVs) fails every mesh.
                    if not result.uv_unwrap.passed:
                        uv_result = TestResult.FAIL
                    elif result.uv_unwrap.warnings:
                        uv_result = TestResult.WARN
                    else:
                        uv_result = TestResult.PASS
                    uv_unwrap_rows.append(
                        TestRow(f"UV > {result.mesh}", "has a UV map", uv_result)
                    )

        return [
            *mesh_rows,
            *vtx_grp_rows,
            *weight_rows,
            *uv_unwrap_rows,
        ]

    def _collect_fixes(self) -> list[str | Content]:
        spec_issues: list[str | Content] = []
        missing_mesh_issues: list[str | Content] = []
        vtx_grp_issues: list[str | Content] = []
        weight_issues: list[str | Content] = []
        uv_unwrap_issues: list[str | Content] = []
        for role, entries in self._mesh_roles_spec.items():
            # Results can predate a spec edit, so match entries by mesh name.
            specs = {entry.mesh: entry for entry in entries}
            for result in self._mesh_roles_result.get(role, []):
                entry = specs.get(result.mesh)
                if entry is not None:
                    if entry.vtx_grp is None:
                        spec_issues.append(
                            Content.from_markup(
                                "[$warning]Set a vertex group for mesh [b $primary]$mesh[/] in the spec.[/]",
                                mesh=result.mesh,
                            )
                        )
                    if entry.weight is None:
                        spec_issues.append(
                            Content.from_markup(
                                "[$warning]Set a weight for mesh [b $primary]$mesh[/] in the spec.[/]",
                                mesh=result.mesh,
                            )
                        )
                if not result.exists:
                    missing_mesh_issues.append(
                        Content.from_markup(
                            "[b $warning]Missing mesh [$error]$mesh[/] for [$primary]$role[/]; Cannot complete evaluation.[/]",
                            mesh=result.mesh,
                            role=role,
                        )
                    )
                    continue
                if (
                    entry is not None
                    and entry.vtx_grp is not None
                    and not result.vtx_grp.passed
                ):
                    vtx_grp_issues.append(
                        Content.from_markup(
                            "Add vertices for mesh [b $primary]$mesh[/] to vertex group [b $primary]$vtx_grp[/].",
                            mesh=result.mesh,
                            vtx_grp=entry.vtx_grp,
                        )
                    )

        return [
            *spec_issues,
            *missing_mesh_issues,
            *vtx_grp_issues,
            *weight_issues,
            *uv_unwrap_issues,
        ]
