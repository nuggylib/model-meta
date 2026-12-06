from collections.abc import Collection, Sequence
from pathlib import Path

from textual import on, work
from textual.app import ComposeResult
from textual.containers import HorizontalGroup, VerticalScroll
from textual.content import Content
from textual.widgets import Button, Static

from model_meta.core.spec import ModifiersSpec
from model_meta.specs import modifiers, schema, store
from model_meta.tui.screens.confirm_modal import ConfirmModal, ConfirmModalConfig
from model_meta.tui.theme import MODEL_META
from model_meta.tui.widgets.described_button import DescribedButton
from model_meta.tui.widgets.pick_list import Pick
from model_meta.tui.widgets.saved_pick_list import SavedPickList
from model_meta.tui.widgets.section_description import SectionDescription
from model_meta.tui.widgets.spec_screen.spec_section import SpecSection
from model_meta.tui.widgets.sub_section_heading import SubSectionHeading

_MODIFIER_HEADINGS = {
    "skinned_meshes": (
        "required.skinned_meshes",
        "Modifiers every role mesh must have. Only allowed modifiers can be required.",
    ),
    "allowed": ("allowed", "Modifiers a role mesh may have."),
    "warn": ("warn", "Modifiers that give a role mesh a warning."),
    "fail": ("fail", "Modifiers that fail a role mesh."),
}


class ModifiersSection(SpecSection):
    def __init__(self, path: Path, modifiers_spec: ModifiersSpec | None):
        super().__init__(path)
        self._modifiers_spec = modifiers_spec
        self._modifier_order = (
            modifiers.choices(modifiers_spec)
            if modifiers_spec
            else list(schema.MODIFIERS)
        )

    def compose(self) -> ComposeResult:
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
            key: modifiers.get(self._modifiers_spec, key)
            if self._modifiers_spec
            else []
            for key in modifiers.LISTS
        }
        for key in modifiers.LISTS:
            heading, description = _MODIFIER_HEADINGS[key]
            yield SubSectionHeading(heading=heading, description=description)
            yield self._modifier_group(key, saved)

    def watch_editing(self, editing: bool) -> None:
        self.query_one("#reset-modifiers").disabled = not editing
        for picker in self.query(SavedPickList):
            picker.readonly = not editing

    async def save(self) -> bool:
        pickers = self._modifier_pickers()
        if not any(picker.has_edits for picker in pickers.values()):
            return True
        return self._write_modifiers(
            {key: picker.picked for key, picker in pickers.items()}
        )

    def revert(self) -> None:
        for picker in self._modifier_pickers().values():
            picker.revert()
        self._refresh_modifiers()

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

    def _write_modifiers(self, picks: modifiers.Picks) -> bool:
        """`False` after an error notice."""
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
        self.post_message(self.EditsChanged())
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
