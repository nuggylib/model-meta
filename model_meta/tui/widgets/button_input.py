from textual import on
from textual.app import ComposeResult
from textual.containers import HorizontalGroup
from textual.widgets import Button, Input
from textual.widgets.button import ButtonVariant


class ButtonInput(HorizontalGroup):
    def __init__(
        self,
        btn_label: str,
        *,
        placeholder: str = "",
        unlock_text: str | None = None,
        variant: ButtonVariant = "default",
        id: str | None = None,
    ) -> None:
        """With `unlock_text`, the button stays disabled until the Input matches it exactly."""
        super().__init__(id=id)
        self._label = btn_label
        self._placeholder = placeholder
        self._unlock_text = unlock_text
        self._variant = variant

    def compose(self) -> ComposeResult:
        yield Button(
            self._label,
            variant=self._variant,
            classes="field-label gap-below",
            disabled=self._unlock_text is not None,
        )
        yield Input(placeholder=self._placeholder, classes="fill-width gap-below")

    @on(Input.Changed)
    def _on_changed(self, event: Input.Changed) -> None:
        if self._unlock_text is not None:
            self.query_one(Button).disabled = event.value != self._unlock_text
