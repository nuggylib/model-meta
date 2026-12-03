from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypeAlias

from textual.binding import Binding
from textual.content import Content
from textual.css.styles import RulesMap
from textual.reactive import reactive
from textual.strip import Strip
from textual.style import Style
from textual.visual import RenderOptions, Visual
from textual.widgets import OptionList
from textual.widgets.option_list import Option


@dataclass(frozen=True)
class ListOption:
    # The label to display per option
    label: str
    # The value that the options corresponds to
    value: str
    # Shown against the row's right edge
    detail: str | None = None
    detail_style: str = "$secondary"
    label_style: str = ""
    # Under the label and detail styles, across the whole row
    row_style: str = ""


# None is excluded as an option since the component adds them automatically between rows; callers
# should not have to set up the dividers.
ListEntry: TypeAlias = ListOption


class _SplitRow(Visual):
    def __init__(self, left: Content, right: Content, row_style: str):
        self._left = left
        self._right = right
        self._row_style = row_style

    def render_strips(
        self, width: int, height: int | None, style: Style, options: RenderOptions
    ) -> list[Strip]:
        room = max(width - self._right.cell_length - 2, 0)
        row = Content.assemble(
            self._left.truncate(room, ellipsis=True, pad=True), " ", self._right, " "
        ).stylize_before(self._row_style)
        return row.render_strips(width, height, style, options)

    def get_optimal_width(self, rules: RulesMap, container_width: int) -> int:
        return self._left.cell_length + 2 + self._right.cell_length

    def get_height(self, rules: RulesMap, width: int) -> int:
        return 1


class SplitRowOptionList(OptionList):
    # `OptionList` hides its own `enter`; the footer shows the focused widget's first.
    BINDINGS = [
        Binding("enter", "select", "Select"),
        Binding("down", "cursor_down", "Move", key_display="↑↓/jk"),
        Binding("up", "cursor_up", "Move", show=False),
        Binding("j", "cursor_down", "Move", show=False),
        Binding("k", "cursor_up", "Move", show=False),
    ]

    readonly: reactive[bool] = reactive(False)

    _delimiter: str | None

    def __init__(
        self,
        entries: Sequence[ListEntry] = (),
        delimiter: str | None = None,
        *,
        readonly: bool = False,
        id: str | None = None,
        classes: str | None = None,
    ):
        """`delimiter` highlights each label's text after its last occurrence."""
        # Not constructor args: those highlight the first option.
        super().__init__(id=id, classes=classes)
        self._delimiter = delimiter
        # set_reactive skips watch_readonly, even at mount.
        self.set_reactive(SplitRowOptionList.readonly, readonly)
        self.can_focus = not readonly
        self.add_options(self._build(entries))

    def watch_readonly(self, readonly: bool) -> None:
        self.can_focus = not readonly
        if readonly and self.has_focus:
            self.blur()

    # A click selects even without focus.
    def action_select(self) -> None:
        if not self.readonly:
            super().action_select()

    def set_entries(self, entries: Sequence[ListEntry]) -> None:
        self.clear_options()
        self.add_options(self._build(entries))

    def replace_entry(self, entry: ListEntry) -> None:
        """Restyles the row whose value is `entry.value`, keeping the highlight."""
        self.replace_option_prompt(entry.value, self._row(entry))

    def _build(self, entries: Sequence[ListEntry]) -> list[Option | None]:
        built: list[Option | None] = []
        for idx, entry in enumerate(entries):
            # Add a separator before every entry EXCEPT the first one (idx = 0 fails the check)
            if idx:
                built.append(None)
            built.append(Option(self._row(entry), id=entry.value))
        return built

    def _row(self, entry: ListEntry) -> Content | _SplitRow:
        prompt = self._prompt(entry.label).stylize_before(entry.label_style)
        if entry.detail is None and not entry.row_style:
            return prompt
        right = (
            Content.styled(f"({entry.detail})", entry.detail_style)
            if entry.detail is not None
            else Content()
        )
        return _SplitRow(prompt, right, entry.row_style)

    def _prompt(self, label: str) -> Content:
        if self._delimiter is None:
            return Content(label)
        head, delimiter, last = label.rpartition(self._delimiter)
        return Content.assemble(head + delimiter, (last, "$primary"))
