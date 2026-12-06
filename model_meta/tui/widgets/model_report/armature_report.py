from textual.containers import VerticalGroup
from textual.content import Content

from model_meta.core.results import ArmatureResult
from model_meta.core.spec import ArmatureSpec
from model_meta.specs import parenting
from model_meta.tui.widgets.model_report.tests_section import (
    TestResult,
    TestRow,
    TestsSection,
)


class ArmatureReport(VerticalGroup):
    def __init__(self, armature_spec: ArmatureSpec, armature_result: ArmatureResult):
        super().__init__()
        self._armature_spec = armature_spec
        self._armature_result = armature_result

    def compose(self):
        yield TestsSection(
            title="Armature",
            description="Health checks to ensure your model's armature is properly configured for export.",
            rows=self._generate_rows(),
            fixes=self._collect_fixes(),
        )

    def _generate_rows(self) -> list[TestRow]:
        armature_rows: list[TestRow] = []
        bone_existence_rows: list[TestRow] = []
        expected_children_rows: list[TestRow] = []
        expected_parents_rows: list[TestRow] = []
        armature_rows.append(
            TestRow(
                self._armature_spec.object_name,
                "exists in blender scene",
                TestResult.of(self._armature_result.exists),
            )
        )
        for bone in self._armature_spec.bones:
            bone_existence_rows.append(
                TestRow(
                    bone,
                    "exists in armature",
                    TestResult.of(bone not in self._armature_result.missing_bones),
                )
            )
        for parent, children in self._armature_spec.required_bones.items():
            if parent == parenting.NO_PARENT or not children:
                continue
            unparented = self._armature_result.missing_parenting_rules.get(parent, [])
            expected_children_rows.append(
                TestRow(
                    parent,
                    "has expected children",
                    TestResult.of(not unparented),
                )
            )
            for child in children:
                expected_parents_rows.append(
                    TestRow(
                        child,
                        f"child of {parent}",
                        TestResult.of(child not in unparented),
                    )
                )
        return [
            *armature_rows,
            *bone_existence_rows,
            *expected_children_rows,
            *expected_parents_rows,
        ]

    # Bone names go in as template variables, which are inserted as plain text,
    # because escape() misses uppercase tags like [L].
    def _collect_fixes(self) -> list[str | Content]:
        armature_fixes: list[str | Content] = []
        if not self._armature_result.exists:
            armature_fixes.append(
                Content.from_markup(
                    "Add armature to the scene named [b $primary]$armature[/].",
                    armature=self._armature_spec.object_name,
                )
            )
        for missing_bone in self._armature_result.missing_bones:
            armature_fixes.append(
                Content.from_markup(
                    "Add bone [b $primary]$bone[/] to the armature.",
                    bone=missing_bone,
                )
            )
        for parent, children in self._armature_result.missing_parenting_rules.items():
            for child in children:
                armature_fixes.append(
                    Content.from_markup(
                        "Set [b $primary]$parent[/] as parent for [$primary]$child[/].",
                        parent=parent,
                        child=child,
                    )
                )
        return armature_fixes
