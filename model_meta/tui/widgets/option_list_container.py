from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple

from textual import events
from textual.app import ComposeResult
from textual.containers import VerticalGroup
from textual.content import Content
from textual.widget import Widget
from textual.widgets import OptionList, TabbedContent, TabPane

from model_meta.tui.widgets.section_description import SectionDescription
from model_meta.tui.widgets.split_row_option_list import (
    ListEntry,
    ListOption,
    SplitRowOptionList,
)

ADD_TAB_LABEL = "+"


@dataclass(frozen=True)
class ListTab:
    # The label to display on the tab
    label: str
    # The entries listed in this tab's OptionList
    entries: Sequence[ListEntry]


class OptionsListContainerConfig(NamedTuple):
    label: str
    description: str
    highlight_last: bool
    delimiter: str | None
    # With no tabs, the placeholder tab's one unfocusable row
    empty_text: str | None = None


class OptionListContainer(VerticalGroup):
    _label: str
    _description: str
    _tabs: Sequence[ListTab]
    _empty_text: str | None
    _delimiter: str | None
    _details: Sequence[Widget]

    def __init__(
        self,
        tabs: Sequence[ListTab],
        details: Sequence[Widget] = (),
        config: OptionsListContainerConfig = None,
    ):
        """Raises `ValueError` when `highlight_last` is set without a `delimiter`."""
        label, description, highlight_last, delimiter, empty_text = config
        super().__init__()
        if highlight_last and not delimiter:
            raise ValueError("highlight_last requires a delimiter")
        self._label = label
        self._description = description
        self._empty_text = None if tabs else empty_text
        self._tabs = tuple(tabs) or (ListTab(ADD_TAB_LABEL, ()),)
        self._delimiter = delimiter if highlight_last else None
        self._details = tuple(details)

    def compose(self) -> ComposeResult:
        with VerticalGroup(classes=("options-list-container")):
            yield SectionDescription(label=self._label, description=self._description)
            if self._details:
                with VerticalGroup():
                    yield from self._details
            with TabbedContent():
                for idx, tab in enumerate(self._tabs):
                    # Content, not str: a directory name like `cars[wip]` isn't markup.
                    with TabPane(Content(tab.label), id=f"tab-{idx}"):
                        if self._empty_text is None:
                            yield SplitRowOptionList(tab.entries, self._delimiter)
                        else:
                            yield self._placeholder(self._empty_text)

    @staticmethod
    def _placeholder(text: str) -> SplitRowOptionList:
        row = ListOption(text, "placeholder", label_style="$secondary")
        options = SplitRowOptionList([row], readonly=True)
        options.add_class("text-center", "muted")
        return options

    def on_descendant_blur(self, event: events.DescendantBlur) -> None:
        if isinstance(event.widget, OptionList):
            event.widget.highlighted = None

    def set_entries(self, idx: int, entries: Sequence[ListEntry]) -> None:
        """Replace tab `idx`'s entries. Raises `NoMatches` once unmounted."""
        options = self.query_one(f"#tab-{idx} SplitRowOptionList", SplitRowOptionList)
        options.set_entries(entries)

    @property
    def active_index(self) -> int:
        """Raises `NoMatches` once unmounted."""
        return int(self.query_one(TabbedContent).active.removeprefix("tab-"))
