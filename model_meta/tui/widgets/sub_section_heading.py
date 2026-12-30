from textual.containers import VerticalGroup
from textual.widgets import Static


class SubSectionHeading(VerticalGroup):
    def __init__(self, heading: str, description: str):
        super().__init__()
        self._heading = heading
        self._description = description

    def compose(self):
        with VerticalGroup():
            yield Static(self._heading, classes="sub-section-heading")
            yield Static(f"[$text-muted]{self._description}[/]")
