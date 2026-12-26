from collections.abc import Sequence

from textual.containers import HorizontalGroup
from textual.content import Content
from textual.widgets import Button, Static


class DescribedButton(HorizontalGroup):
    def __init__(
        self,
        label: str,
        description: str | Content,
        button_classes: Sequence[str] = (),
        id: str | None = None,
        disabled: bool = False,
    ) -> None:
        super().__init__(id=id, disabled=disabled)
        self._label = label
        self._description = description
        self._button_classes = button_classes

    def compose(self):
        yield Button(self._label).add_class("field-label", *self._button_classes)
        yield Static(self._description, classes="fill-width")
