from textual.widgets import Button

from model_meta.tui.widgets.editable_field import EditableField


class RemovableField(EditableField):
    def compose(self):
        yield from super().compose()
        yield Button("-", variant="error", tooltip="Remove", classes="fit")
