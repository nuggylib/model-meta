from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

from textual import on
from textual.widgets import OptionList

from model_meta.tui.widgets.split_row_option_list import ListOption, SplitRowOptionList


@dataclass(frozen=True)
class Pick:
    label: str
    # Already saved: shown, never toggled
    locked: bool = False
    detail: str | None = None


class PickList(SplitRowOptionList):
    def __init__(
        self,
        picks: Sequence[Pick] = (),
        *,
        id: str | None = None,
        classes: str | None = None,
    ):
        """Pass labels that are unique: each is its row's value."""
        self._picks = {pick.label: pick for pick in picks}
        self._picked: set[str] = set()
        super().__init__([self._entry(pick) for pick in picks], id=id, classes=classes)

    @property
    def picked(self) -> list[str]:
        return [label for label in self._picks if label in self._picked]

    @on(OptionList.OptionSelected)
    def _toggle(self, event: OptionList.OptionSelected) -> None:
        pick = self._picks[cast(str, event.option_id)]
        if pick.locked:
            return
        self._picked ^= {pick.label}
        self.replace_entry(self._entry(pick))

    def _entry(self, pick: Pick) -> ListOption:
        if pick.locked:
            row_style = "on $success-muted"
        elif pick.label in self._picked:
            row_style = "on $accent-muted"
        else:
            row_style = ""
        return ListOption(
            pick.label,
            pick.label,
            pick.detail,
            detail_style="$text-muted",
            row_style=row_style,
        )
