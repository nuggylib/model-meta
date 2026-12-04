from textual import on
from textual.message import Message
from textual.reactive import reactive
from textual.widgets import Input

from model_meta.tui.widgets.labeled_input import LabeledInput


class EditableField(LabeledInput):
    has_edits: reactive[bool] = reactive(False)

    class EditsChanged(Message):
        def __init__(self, field: "EditableField") -> None:
            super().__init__()
            self.field = field

        @property
        def control(self) -> "EditableField":
            return self.field

    @property
    def saved_value(self) -> str:
        return self._initial

    def mark_saved(self, value: str) -> None:
        """Sets the Input to `value` too, so a trimmed save shows what was written."""
        self._initial = value
        self.value = value
        self._refresh_edits()

    def revert(self) -> None:
        self.mark_saved(self._initial)

    @on(Input.Changed)
    def _on_changed(self) -> None:
        self._refresh_edits()

    def _refresh_edits(self) -> None:
        self.has_edits = self.value != self._initial
        self.query_one(Input).set_class(self.has_edits, "-unsaved")

    def watch_has_edits(self) -> None:
        self.post_message(self.EditsChanged(self))
