from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from typing import NamedTuple

from textual import on, work
from textual.app import ComposeResult
from textual.containers import VerticalGroup
from textual.content import Content
from textual.css.query import NoMatches
from textual.widget import Widget
from textual.widgets import Button, Input, LoadingIndicator, Static

from model_meta.tui.screens.confirm_modal import ConfirmModal, ConfirmModalConfig
from model_meta.tui.widgets.button_input import ButtonInput


class Override(NamedTuple):
    note: Content
    label: str
    phrase: str
    # On True the override is removed and stops blocking yes.
    run: Callable[[], bool]


def _override_panel(override: Override) -> VerticalGroup:
    return VerticalGroup(
        Static(override.note, classes="text-center"),
        ButtonInput(
            override.label,
            placeholder=override.phrase,
            unlock_text=override.phrase,
            variant="error",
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
        self._scanning = True
        self._scanned = False
        self._override: Override | None = None

    def compose_body(self) -> ComposeResult:
        yield LoadingIndicator(id="override-scan")
        # Hidden at compose time, so the prompt never paints before the scan.
        prompt = VerticalGroup(id="confirm-prompt")
        prompt.display = False
        with prompt:
            yield from super().compose_body()

    def on_mount(self) -> None:
        self._scan()

    def _blocked(self) -> bool:
        return not self._scanned or self._override is not None

    def _sync_lock(self) -> None:
        self.query_one("#override-scan").display = self._scanning
        self.query_one("#confirm-prompt").display = (
            not self._scanning and self._override is None
        )
        for name_input in self.query("#confirm-input").results(Input):
            name_input.disabled = self._blocked()

    def _focus_first(self) -> None:
        if self._scanning:
            return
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
        self._scanning = False
        self._override = override
        try:
            if override is not None:
                await self.query_one(".modal-body").mount(
                    _override_panel(override), after="#override-scan"
                )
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
