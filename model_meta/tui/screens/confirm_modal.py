from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import HorizontalGroup, VerticalGroup
from textual.content import Content
from textual.widget import Widget
from textual.widgets import Button, Input, Static
from textual.widgets.button import ButtonVariant

from model_meta.tui.templates.layout import Layout


class ConfirmModalConfig(NamedTuple):
    page_title: str = "Confirm"
    labels: tuple[str, str] = ("No", "Yes")
    # Yes stays disabled until the Input matches it exactly.
    confirm_text: str | None = None
    yes_variant: ButtonVariant = "default"


_DEFAULT_CONFIG = ConfirmModalConfig()


class ConfirmModal(Layout):
    BINDINGS = [
        ("escape", "cancel", "Cancel"),
        Binding("left", "app.focus_previous", show=False),
        Binding("right", "app.focus_next", show=False),
        Binding("q", "noop", show=False),
    ]

    def __init__(
        self,
        question: str | Content | None = None,
        details: Sequence[Widget] = (),
        *,
        heading: Sequence[Widget] = (),
        config: ConfirmModalConfig = _DEFAULT_CONFIG,
    ) -> None:
        page_title, labels, confirm_text, yes_variant = config
        super().__init__(page_title=page_title)
        self.question = question
        self._details = details
        self._heading = heading
        self._no_label, self._yes_label = labels
        self._confirm_text = confirm_text
        self._yes_variant = yes_variant

    def compose_heading(self) -> ComposeResult:
        yield from self._heading

    def compose_body(self) -> ComposeResult:
        with VerticalGroup(classes="centered"):
            if self.question is not None:
                yield Static(self.question, id="confirm-question", markup=False)
            yield from self._details
            if self._confirm_text is not None:
                yield Input(
                    placeholder=self._confirm_text,
                    id="confirm-input",
                    classes="fill-width",
                )
            with HorizontalGroup(id="confirm-buttons"):
                yield Button(self._no_label, id="confirm-no", classes="field-label")
                yield Button(
                    self._yes_label,
                    id="confirm-yes",
                    variant=self._yes_variant,
                    disabled=self._confirm_text is not None,
                )

    def on_mount(self) -> None:
        self._sync_yes()
        self._focus_first()

    def _focus_first(self) -> None:
        first = "#confirm-no" if self._confirm_text is None else "#confirm-input"
        self.query_one(first).focus()

    def _can_confirm(self) -> bool:
        if self._confirm_text is None:
            return True
        return self.query_one("#confirm-input", Input).value == self._confirm_text

    def _sync_yes(self) -> None:
        self.query_one("#confirm-yes", Button).disabled = not self._can_confirm()

    @on(Input.Changed, "#confirm-input")
    def _on_confirm_input_changed(self) -> None:
        self._sync_yes()

    def action_cancel(self) -> None:
        self.dismiss(False)

    def action_noop(self) -> None:
        """Absorb `q` so the app's global quit can't fire from the dialog."""

    @on(Button.Pressed, "#confirm-yes")
    def _on_yes(self) -> None:
        self.dismiss(True)

    @on(Button.Pressed, "#confirm-no")
    def _on_no(self) -> None:
        self.dismiss(False)
