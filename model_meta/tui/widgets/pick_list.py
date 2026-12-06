from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import cast

from textual import on
from textual.widgets import OptionList

from model_meta.tui.widgets.split_row_option_list import ListOption, SplitRowOptionList


@dataclass(frozen=True)
class Pick:
    label: str
    # Shown, never toggled. PickList styles it as already saved.
    locked: bool = False
    detail: str | None = None


class PickList(SplitRowOptionList):
    def __init__(
        self,
        picks: Sequence[Pick] = (),
        picked: Collection[str] = (),
        *,
        readonly: bool = False,
        id: str | None = None,
        classes: str | None = None,
    ):
        """Pass labels that are unique: each is its row's value."""
        self._picks = {pick.label: pick for pick in picks}
        self._picked = set(picked)
        super().__init__(
            [self._entry(pick) for pick in picks],
            readonly=readonly,
            id=id,
            classes=classes,
        )

    @property
    def picked(self) -> list[str]:
        return [label for label in self._picks if label in self._picked]

    @on(OptionList.OptionSelected)
    def _on_selected(self, event: OptionList.OptionSelected) -> None:
        pick = self._picks[cast(str, event.option_id)]
        if not pick.locked:
            self._toggle(pick)

    def _toggle(self, pick: Pick) -> None:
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


class SinglePickList(PickList):
    """Picking a row unpicks the other; picking it again unpicks it."""

    @property
    def pick(self) -> str | None:
        return next(iter(self.picked), None)

    def _toggle(self, pick: Pick) -> None:
        others = [self._picks[label] for label in self._picked - {pick.label}]
        super()._toggle(pick)
        for other in others:
            self._picked.discard(other.label)
            self.replace_entry(self._entry(other))
