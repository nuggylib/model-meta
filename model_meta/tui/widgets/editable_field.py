from rich.markup import escape
from textual import on
from textual.containers import HorizontalGroup
from textual.message import Message
from textual.reactive import reactive
from textual.validation import Validator
from textual.widgets import Input, Static


class EditableField(HorizontalGroup):
    has_edits: reactive[bool] = reactive(False)

    class EditsChanged(Message):
        def __init__(self, field: "EditableField") -> None:
            super().__init__()
            self.field = field

        @property
        def control(self) -> "EditableField":
            return self.field

    def __init__(
        self,
        label: str,
        value: str,
        validators: list[Validator] | None = None,
        id: str | None = None,
        disabled: bool = False,
    ) -> None:
        super().__init__(id=id, disabled=disabled)
        self._label = label
        self._saved = value
        self._validators = validators or []

    def compose(self):
        yield Static(f"[b $secondary]{escape(self._label)}:[/]", classes="field-label")
        yield Input(self._saved, validators=self._validators, classes="fill-width")

    @property
    def label(self) -> str:
        return self._label

    @property
    def value(self) -> str:
        return self.query_one(Input).value

    @property
    def is_valid(self) -> bool:
        return self.query_one(Input).is_valid

    def mark_saved(self, value: str) -> None:
        """Sets the Input to `value` too, so a trimmed save shows what was written."""
        self._saved = value
        self.query_one(Input).value = value
        self._refresh_edits()

    def revert(self) -> None:
        self.mark_saved(self._saved)

    @on(Input.Changed)
    def _on_changed(self, event: Input.Changed) -> None:
        event.stop()
        self._refresh_edits()

    def _refresh_edits(self) -> None:
        self.has_edits = self.value != self._saved
        self.query_one(Input).set_class(self.has_edits, "-unsaved")

    def watch_has_edits(self) -> None:
        self.post_message(self.EditsChanged(self))
