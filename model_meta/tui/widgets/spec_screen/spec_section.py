from pathlib import Path

from textual.containers import VerticalGroup
from textual.message import Message
from textual.reactive import reactive

from model_meta.core.spec import Spec


class SpecSection(VerticalGroup):
    class EditsChanged(Message):
        """For a write that changes edits without a field or list posting its own message."""

    editing: reactive[bool] = reactive(False, init=False)

    def __init__(self, path: Path):
        # The section's gap; its own last child must end with no margin.
        super().__init__(classes="gap-below")
        self.path = path

    async def save(self) -> bool:
        """`False` after an error notice."""
        raise NotImplementedError

    def revert(self) -> None:
        raise NotImplementedError

    def _load(self) -> Spec | None:
        try:
            return Spec.load(self.path)
        except (OSError, ValueError) as error:
            self.notify(f"Could not read the spec: {error}", severity="error")
            return None
