from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from typing import NamedTuple

from textual import on, work
from textual.containers import VerticalGroup
from textual.content import Content
from textual.css.query import NoMatches
from textual.widget import Widget
from textual.widgets import Button, Input, Static

from model_meta.tui.screens.confirm_modal import ConfirmModal, ConfirmModalConfig
from model_meta.tui.widgets.button_input import ButtonInput


class Override(NamedTuple):
    note: Content
    label: str
    phrase: str
    # On True the override is removed and stops blocking yes.
    run: Callable[[], bool]


_LOCKED_PLACEHOLDER = "Clear model links to unlock..."


def _override_panel(override: Override) -> VerticalGroup:
    return VerticalGroup(
        Static(override.note, classes="text-center"),
        ButtonInput(
            override.label,
            placeholder=override.phrase,
            unlock_text=override.phrase,
            variant="warning",
        ),
        id="override",
        classes="panel",
    )


class OverrideConfirmModal(ConfirmModal):
    def __init__(
        self,
        question: str | Content | None = None,
        details: Sequence[Widget] = (),
        *,
        find_override: Callable[[], Override | None],
        config: ConfirmModalConfig,
    ) -> None:
        """`find_override` runs in a thread. `None` means nothing blocks yes, and
        an `OSError` keeps yes blocked."""
        super().__init__(question, details, config=config)
        self._find_override = find_override
        self._scanned = False
        self._override: Override | None = None

    # Textual also runs ConfirmModal.on_mount, in either order: both end on
    # _focus_first, which reads the lock.
    def on_mount(self) -> None:
        self.query_one("#confirm-yes", Button).loading = True
        self._sync_lock()
        self._focus_first()
        self._scan()

    def _blocked(self) -> bool:
        return not self._scanned or self._override is not None

    def _sync_lock(self) -> None:
        pending = self._override is not None
        for detail in self._details:
            detail.set_class(pending, "muted")
        self.query_one("#confirm-no", Button).disabled = pending
        for name_input in self.query("#confirm-input").results(Input):
            name_input.disabled = self._blocked()
            name_input.placeholder = (
                _LOCKED_PLACEHOLDER if pending else self._confirm_text or ""
            )

    def _focus_first(self) -> None:
        if not self._blocked():
            super()._focus_first()
            return
        phrase_inputs = self.query("#override Input")
        target = (
            phrase_inputs.first() if phrase_inputs else self.query_one("#confirm-no")
        )
        target.focus()

    @work(exclusive=True, group="override-scan")
    async def _scan(self) -> None:
        try:
            override = await asyncio.to_thread(self._find_override)
        except OSError as error:
            self.notify(
                f"Couldn't check for linked models: {error.strerror or error}",
                severity="error",
            )
            override = None
        else:
            self._scanned = True
        self._override = override
        try:
            if override is not None:
                centered = self.query_one(".centered")
                if self.question is None:
                    await centered.mount(_override_panel(override), before=0)
                else:
                    await centered.mount(
                        _override_panel(override), after="#confirm-question"
                    )
            self.query_one("#confirm-yes", Button).loading = False
            self._sync_lock()
            self._sync_yes()
            self._focus_first()
        except NoMatches:
            return  # dismissed before the scan returned

    def _can_confirm(self) -> bool:
        return not self._blocked() and super()._can_confirm()

    @on(Button.Pressed, "#override Button")
    def _on_override_pressed(self) -> None:
        if self._override is None or not self._override.run():
            return
        self._override = None
        self.query("#override").remove()
        self._sync_lock()
        self._sync_yes()
        self._focus_first()
