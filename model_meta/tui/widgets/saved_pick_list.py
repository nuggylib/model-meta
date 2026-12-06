from collections.abc import Sequence

from textual.message import Message

from model_meta.tui.widgets.pick_list import Pick, PickList
from model_meta.tui.widgets.split_row_option_list import ListOption


class SavedPickList(PickList):
    class Changed(Message):
        def __init__(self, pick_list: "SavedPickList") -> None:
            super().__init__()
            self.pick_list = pick_list

        @property
        def control(self) -> "SavedPickList":
            return self.pick_list

    def __init__(
        self,
        picks: Sequence[Pick] = (),
        saved: Sequence[str] = (),
        *,
        readonly: bool = False,
        id: str | None = None,
        classes: str | None = None,
    ):
        # Before super(): it styles every row with _entry.
        self._saved = list(dict.fromkeys(saved))
        super().__init__(picks, saved, readonly=readonly, id=id, classes=classes)

    @property
    def removed(self) -> list[str]:
        """Saved labels that aren't picked, or aren't offered any more."""
        picked = set(self.picked)
        return [label for label in self._saved if label not in picked]

    @property
    def has_edits(self) -> bool:
        return set(self.picked) != set(self._saved)

    def is_saved(self, label: str) -> bool:
        return label in self._saved

    def set_picks(self, picks: Sequence[Pick]) -> None:
        """Picks survive a row leaving, and show again if it returns."""
        same = [pick.label for pick in picks] == list(self._picks)
        self._picks = {pick.label: pick for pick in picks}
        if same:
            self._restyle()
        else:
            self.set_entries([self._entry(pick) for pick in picks])

    def mark_saved(self, saved: Sequence[str]) -> None:
        self._saved = list(dict.fromkeys(saved))
        self._picked = set(self._saved)
        self._restyle()

    def revert(self) -> None:
        self._picked = set(self._saved)
        self._restyle()

    def _restyle(self) -> None:
        for pick in self._picks.values():
            self.replace_entry(self._entry(pick))

    def _toggle(self, pick: Pick) -> None:
        super()._toggle(pick)
        self.post_message(self.Changed(self))

    def _entry(self, pick: Pick) -> ListOption:
        return ListOption(
            pick.label,
            pick.label,
            pick.detail,
            detail_style="$text-muted",
            label_style=self._style(pick),
        )

    def _style(self, pick: Pick) -> str:
        if pick.locked:
            return "$text-muted"
        if pick.label in self._picked:
            return "$success" if pick.label in self._saved else "$accent"
        return "$error" if pick.label in self._saved else ""
