"""Root Model Meta application and its entry point."""

import argparse
import asyncio
import sys
from dataclasses import replace
from pathlib import Path

from textual import work
from textual.app import App
from textual.reactive import reactive

from model_meta import __version__
from model_meta.config import legacy_dir, paths, store
from model_meta.config.settings import Settings
from model_meta.core.blender_bridge import BridgeError, fetch_version
from model_meta.core.blender_connection import BlenderConnection
from model_meta.diagnostics import run_headless_check
from model_meta.tui.screens.dashboard import DashboardScreen
from model_meta.tui.theme import MCNUGGIES
from model_meta.tui.widgets.app_footer import BlenderStatus


def _resource_path(name: str) -> Path:
    """Resolve a bundled data file both when frozen and from a source checkout.

    In a PyInstaller build ``sys.frozen`` is set and ``sys._MEIPASS`` points at
    the extracted bundle root; ``collect_data_files("model_meta")`` ships our
    data under the preserved ``model_meta/`` package prefix, so we join that
    explicitly rather than guessing from the filesystem. From a normal checkout
    the file sits next to this module.
    """
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "model_meta" / name  # type: ignore[attr-defined]
    return Path(__file__).parent / name


async def _bridge_version(running: bool) -> str | None:
    if not running:
        return None
    try:
        return await fetch_version()
    except BridgeError:
        return None


class ModelMetaApp(App):
    # Header text; Textual otherwise falls back to the class name.
    TITLE = f"model-meta (v{__version__})"
    CSS_PATH = _resource_path("app.tcss")
    BINDINGS = [("q", "quit", "Quit")]
    # Textual builds these with no arguments, so a screen that takes any is
    # pushed as an instance instead.
    SCREENS = {"dashboard": DashboardScreen}

    # The loaded config, surfaced to screens as app-level state (the house
    # convention: screens read app state, they don't touch TOML or the fs). The
    # dashboard watches this and re-renders when it changes; `None` means no valid
    # config (corrupt), which the dashboard renders as `#setup-prompt`.
    # Always *reassign* (never mutate) — `Settings` is frozen, and only a fresh
    # assignment fires the reactive.
    settings: reactive[Settings | None] = reactive(None)
    # `None` until the first probe finishes.
    blender_status: reactive[BlenderStatus | None] = reactive(None)
    BLENDER_POLL_SECONDS = 5.0

    def __init__(self, config_path: Path | None = None) -> None:
        super().__init__()
        self._config_path = config_path or paths.config_file()

    @property
    def specs_dir(self) -> Path:
        """Where spec files live, surfaced to screens as app-level state.

        Derived from the config *path*, not its contents, so it resolves even
        when the config is absent or corrupt — and the injected `config_path`
        test seam carries over for free.
        """
        return paths.specs_dir(self._config_path)

    @property
    def results_dir(self) -> Path:
        """Where results files live; resolved like `specs_dir`."""
        return paths.results_dir(self._config_path)

    def on_mount(self) -> None:
        self.register_theme(MCNUGGIES)
        self.theme = MCNUGGIES.name
        self._blender_poll = self.set_interval(
            self.BLENDER_POLL_SECONDS, self._check_blender_running
        )
        state, settings = store.load(self._config_path)
        if state == store.ABSENT:
            settings = self._create_config()
        self.settings = settings  # None when corrupt
        self.watch(self, "settings", self._detect_blender)
        self.push_screen("dashboard")
        if state == store.CORRUPT:
            self.notify("Config unreadable.", severity="warning", timeout=10)

    def _create_config(self) -> Settings:
        """Kept in memory even when the write fails."""
        settings = Settings(blender_executable=BlenderConnection.default_path())
        try:
            store.save(self._config_path, settings)
        except OSError as error:
            self.notify(
                f"Could not save config: {error.strerror or error}",
                severity="error",
                timeout=10,
            )
        return settings

    def _find_blender(self, settings: Settings | None) -> BlenderConnection | None:
        """The configured executable overrides the standard install locations."""
        if settings is not None and settings.blender_executable:
            return settings.blender
        return next(iter(BlenderConnection.candidates()), None)

    @work(exclusive=True, group="blender-detect")
    async def _detect_blender(self, settings: Settings | None) -> None:
        blender = self._find_blender(settings)
        probe = await asyncio.to_thread(blender.probe) if blender else None
        if probe is None or not probe.ok:
            self.blender_status = BlenderStatus(version=None)
            return
        running = await asyncio.to_thread(BlenderConnection.is_running)
        self.blender_status = BlenderStatus(
            probe.version, running, await _bridge_version(running)
        )

    def _check_blender_running(self) -> None:
        status = self.blender_status
        if status is None or status.version is None:
            return
        # Skip, not `exclusive`: cancelling the in-flight check on each tick would
        # starve it whenever `ps` outlasts the interval.
        if any(w.group == "blender-running" and w.is_running for w in self.workers):
            return
        self._update_blender_running(status)

    @work(group="blender-running")
    async def _update_blender_running(self, status: BlenderStatus) -> None:
        running = await asyncio.to_thread(BlenderConnection.is_running)
        bridge_version = await _bridge_version(running)
        if self.blender_status is status:  # a re-probe that landed meanwhile wins
            self.blender_status = replace(
                status, running=running, bridge_version=bridge_version
            )

    def on_app_blur(self) -> None:
        self._blender_poll.pause()

    def on_app_focus(self) -> None:
        self._blender_poll.resume()
        self._check_blender_running()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="model-meta",
        description=(
            "TUI for defining Godot-compatible 3D model specs and validating "
            "an open modeling scene against them."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Boot the app headlessly and exit 0 if it launches (smoke test).",
    )
    args = parser.parse_args(argv)

    if args.check:
        asyncio.run(run_headless_check(ModelMetaApp()))
        return

    legacy_dir.migrate()
    ModelMetaApp().run()


if __name__ == "__main__":
    main()
