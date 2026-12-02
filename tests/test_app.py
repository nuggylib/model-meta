"""Boot-routing integration tests.

Drive the app through Textual's headless ``run_test()`` pilot (no TTY). Config is
always seeded/pointed through an injected ``config_path`` so tests never touch
the developer's real ``platformdirs`` directory. Textual 8.x applies a ~50ms
screen-switch delay, so we ``await pilot.pause()`` before asserting the screen.

Windows-path serialization round-tripping is covered in ``test_config.py``.
"""

from model_meta.app import ModelMetaApp
from model_meta.config import store
from model_meta.config.settings import Settings
from model_meta.core.blender_connection import BlenderConnection
from model_meta.core.godot_connection import GodotConnection
from model_meta.tui.screens.dashboard import DashboardScreen


def _seed_valid_config(path):
    store.save(
        path,
        Settings(
            blender_executable="blender",
            blender_version="4.5.0",
            models_directories=(str(path.parent),),
            godot_projects_root=str(path.parent),
        ),
    )


async def test_valid_config_boots_dashboard(tmp_path):
    """Scenario 4 — a valid config boots straight to the dashboard."""
    cfg = tmp_path / "config.toml"
    _seed_valid_config(cfg)
    app = ModelMetaApp(config_path=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert isinstance(app.screen, DashboardScreen)
        await pilot.press("q")
    assert app.return_code == 0


async def test_v1_config_boots_dashboard_and_is_upgraded(tmp_path, monkeypatch):
    """A pre-v2 config upgrades with no visible disruption: the app boots the
    dashboard (not a recovery notice), the dashboard shows the migrated
    directory, and the file is v2 afterwards.

    Nothing in the config chain is mocked here — the point is that boot → load →
    migration → render works end to end on a real file.
    """
    monkeypatch.setattr(GodotConnection, "find_projects", lambda self, max_depth=4: [])
    cfg = tmp_path / "config.toml"
    models = tmp_path / "models"
    models.mkdir()
    cfg.write_text(
        "schema_version = 1\n"
        '[blender]\nexecutable = "blender"\nversion = "4.5.0"\n'
        f'[models]\ndirectory = "{models}"\n'
        f'[godot]\nprojects_root = "{tmp_path}"\n'
    )

    app = ModelMetaApp(config_path=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert isinstance(app.screen, DashboardScreen)
        assert app.settings.models_directories == (str(models),)
        rows = [str(row.render()) for row in app.screen.query(".models-value")]
        assert rows == [f"{models}  ✓ found"]

    state, settings = store.load(cfg)
    assert state == store.VALID  # upgraded on disk, so the second load is a no-op
    assert settings.models_directories == (str(models),)
    assert "schema_version = 2" in cfg.read_text()


async def test_specs_dir_is_app_level_state_in_every_config_state(tmp_path):
    """Screens read `self.app.specs_dir`, never `paths` directly. It comes off
    the config *path*, so it resolves for a corrupt config too — which is what
    lets the Specs page work without any settings at all."""
    cfg = tmp_path / "config.toml"
    cfg.write_text("this is not valid toml {{{")
    app = ModelMetaApp(config_path=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.settings is None
        assert app.specs_dir == tmp_path / "specs"
        assert app.results_dir == tmp_path / "results"


async def test_absent_config_writes_a_default_and_boots_dashboard(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(BlenderConnection, "default_path", lambda: "/fake/blender")
    cfg = tmp_path / "config.toml"
    app = ModelMetaApp(config_path=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert isinstance(app.screen, DashboardScreen)
        assert app.settings == Settings(blender_executable="/fake/blender")
    assert store.load(cfg) == (store.VALID, app.settings)


async def test_corrupt_config_boots_dashboard_and_is_not_overwritten(tmp_path):
    """Scenario 3 — a corrupt config boots the dashboard (with a recovery notice)
    and is never auto-overwritten."""
    cfg = tmp_path / "config.toml"
    cfg.write_text("this is not valid toml {{{")
    app = ModelMetaApp(config_path=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert isinstance(app.screen, DashboardScreen)
    assert cfg.read_text() == "this is not valid toml {{{"
