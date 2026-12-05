from __future__ import annotations

from textual import on
from textual.app import ComposeResult
from textual.widgets import OptionList, Static
from textual.widgets.option_list import Option

from model_meta.tui.templates.modal import Modal

_NO_SPECS = "No specs yet. Create one on the Specs page."


class LinkSpecModal(Modal[str | None]):
    def __init__(self, model_name: str, specs: list[str]) -> None:
        super().__init__(f"Link {model_name} to a spec…")
        self.model_name = model_name
        self.specs = specs

    def compose_body(self) -> ComposeResult:
        if self.specs:
            yield OptionList(
                *(Option(spec, id=spec) for spec in self.specs),
                id="spec-options",
                classes="max-five-rows",
            )
        else:
            yield Static(_NO_SPECS, id="no-specs", classes="config-detail")

    def on_mount(self) -> None:
        if self.specs:
            options = self.query_one("#spec-options", OptionList)
            options.highlighted = 0
            options.focus()

    @on(OptionList.OptionSelected, "#spec-options")
    def _on_selected(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(event.option.id)
