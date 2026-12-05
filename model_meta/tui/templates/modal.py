from typing import TypeVar

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import VerticalGroup, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Static

from model_meta.tui.widgets.app_footer import AppFooter

ResultT = TypeVar("ResultT")


class Modal(ModalScreen[ResultT]):
    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
        Binding("q", "noop", show=False),
    ]

    def __init__(self, modal_title: str) -> None:
        super().__init__()
        self.modal_title = modal_title

    def compose(self) -> ComposeResult:
        with VerticalGroup(classes="modal-frame"):
            yield Static(self.modal_title, classes="section-title", markup=False)
            with VerticalGroup(classes="layout-heading-content"):
                yield from self.compose_heading()
            with VerticalScroll(classes="modal-body", can_focus=False):
                yield from self.compose_body()
        yield AppFooter()

    def compose_heading(self) -> ComposeResult:
        return
        yield

    def compose_body(self) -> ComposeResult:
        return
        yield

    def action_cancel(self) -> None:
        self.dismiss(None)

    def action_noop(self) -> None:
        """Absorb `q` so the app's global quit can't fire from the modal."""
