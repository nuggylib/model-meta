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

from model_meta.tui.bindings import MOVE
from model_meta.tui.templates.modal import Modal


class ConfirmModalConfig(NamedTuple):
    modal_title: str = "Confirm"
    labels: tuple[str, str] = ("No", "Yes")
    # Yes stays disabled until the Input matches it exactly.
    confirm_text: str | None = None
    yes_variant: ButtonVariant = "default"
    yes_classes: Sequence[str] = ()


_DEFAULT_CONFIG = ConfirmModalConfig()


class ConfirmModal(Modal[bool]):
    BINDINGS = [
        *MOVE,
        Binding("left", "app.focus_previous", show=False),
        Binding("right", "app.focus_next", show=False),
    ]

    def __init__(
        self,
        question: str | Content | None = None,
        details: Sequence[Widget] = (),
        *,
        heading: Sequence[Widget] = (),
        config: ConfirmModalConfig = _DEFAULT_CONFIG,
    ) -> None:
        modal_title, labels, confirm_text, yes_variant, yes_classes = config
        super().__init__(modal_title)
        self.question = question
        self._details = details
        self._heading = heading
        self._no_label, self._yes_label = labels
        self._confirm_text = confirm_text
        self._yes_variant = yes_variant
        self._yes_classes = yes_classes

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
                yes = Button(
                    self._yes_label,
                    id="confirm-yes",
                    variant=self._yes_variant,
                    disabled=self._confirm_text is not None,
                )
                yes.add_class(*self._yes_classes)
                yield yes

    def on_mount(self) -> None:
        self._sync_yes()
        self._focus_first()

    def _focus_first(self) -> None:
        if self._confirm_text is not None:
            self.query_one("#confirm-input").focus()
            return
        detail = next(
            (
                widget
                for detail in self._details
                for widget in (detail, *detail.query("*"))
                if widget.focusable
            ),
            None,
        )
        (detail or self.query_one("#confirm-no")).focus()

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

    @on(Button.Pressed, "#confirm-yes")
    def _on_yes(self) -> None:
        self.dismiss(True)

    @on(Button.Pressed, "#confirm-no")
    def _on_no(self) -> None:
        self.dismiss(False)
