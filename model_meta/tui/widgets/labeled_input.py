from rich.markup import escape
from textual.containers import HorizontalGroup
from textual.validation import Validator
from textual.widgets import Input, Static


class LabeledInput(HorizontalGroup):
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
        self._initial = value
        self._validators = validators or []

    def compose(self):
        yield Static(self._label_markup(), classes="field-label")
        yield Input(self._initial, validators=self._validators, classes="fill-width")

    @property
    def label(self) -> str:
        return self._label

    @label.setter
    def label(self, label: str) -> None:
        self._label = label
        self.query_one(".field-label", Static).update(self._label_markup())

    @property
    def value(self) -> str:
        return self.query_one(Input).value

    @value.setter
    def value(self, value: str) -> None:
        self.query_one(Input).value = value

    @property
    def is_valid(self) -> bool:
        return self.query_one(Input).is_valid

    def _label_markup(self) -> str:
        return f"[b $secondary]{escape(self._label)}:[/]"
