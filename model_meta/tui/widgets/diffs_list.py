from collections.abc import Sequence
from dataclasses import dataclass

from model_meta.tui.widgets.split_row_option_list import ListOption, SplitRowOptionList


@dataclass(frozen=True)
class Diff:
    # True for an addition, False for a removal
    added: bool
    label: str
    detail: str | None = None
    # A removal's detail is always $text-muted
    detail_style: str = "$secondary"


class DiffsList(SplitRowOptionList):
    def __init__(
        self,
        diffs: Sequence[Diff] = (),
        *,
        id: str | None = None,
        classes: str | None = None,
    ):
        super().__init__(_entries(diffs), readonly=True, id=id, classes=classes)

    def set_diffs(self, diffs: Sequence[Diff]) -> None:
        self.set_entries(_entries(diffs))


def _entries(diffs: Sequence[Diff]) -> list[ListOption]:
    return [_entry(diff) for diff in diffs]


def _entry(diff: Diff) -> ListOption:
    if diff.added:
        return ListOption(
            label=f"+ {diff.label}",
            value=f"+{diff.label}",
            detail=diff.detail,
            detail_style=diff.detail_style,
            label_style="b $primary",
            row_style="on $success 50%",
        )
    return ListOption(
        label=f"- {diff.label}",
        value=f"-{diff.label}",
        detail=diff.detail,
        detail_style="$text-muted",
        label_style="b $text-muted",
        row_style="on $error 50%",
    )
