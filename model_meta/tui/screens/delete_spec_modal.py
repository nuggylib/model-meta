from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from pathlib import Path

from textual.app import App
from textual.content import Content
from textual.widgets import Static

from model_meta.core.results import Results, linked_specs
from model_meta.models import discovery
from model_meta.specs import store as specs_store
from model_meta.tui.screens.confirm_modal import ConfirmModalConfig
from model_meta.tui.screens.override_confirm_modal import (
    Override,
    OverrideConfirmModal,
)


def clear_links(app: App, results_paths: Sequence[Path]) -> bool:
    """`False` (after an error notice) at the first file it can't clear."""
    for results_path in results_paths:
        try:
            Results.load(results_path).unlink().save()
        except (OSError, ValueError) as error:
            app.notify(f"Couldn't clear {results_path.name}: {error}", severity="error")
            return False
    return True


class DeleteSpecModal(OverrideConfirmModal):
    YES_VARIANT = "error"
    YES_CLASSES = ""

    def __init__(self, spec: Path, results_dir: Path, models_dir: Path) -> None:
        """`models_dir` is the spec's namespace: only its models can block the delete."""
        name = spec.stem
        super().__init__(
            Content.from_markup(
                "[b $warning]Delete spec [$primary]$name[/]?[/]", name=name
            ),
            details=(
                Static(
                    Content.from_markup(
                        "Type [b $primary]$name[/] to confirm.", name=name
                    )
                ),
            ),
            find_override=partial(self._find_links, results_dir, models_dir, name),
            config=ConfirmModalConfig(confirm_text=name),
        )

    def _find_links(
        self, results_dir: Path, models_dir: Path, spec: str
    ) -> Override | None:
        """Walks `models_dir`; run it in a thread. Raises `OSError` when it's unreadable."""
        if not models_dir.is_dir():
            return None
        models = discovery.find_blend_files(models_dir)
        linked = [
            Results.path_for(results_dir, model)
            for model, model_spec in linked_specs(results_dir, models).items()
            if model_spec == spec
        ]
        if not linked:
            return None
        phrase = f"CLEAR {len(linked)} LINKS"
        return Override(
            note=Content.from_markup(
                "[b]Delete blocked:[/] $count linked model(s). Clear the links to"
                " delete [b $primary]$name[/]. Type '[$secondary]$phrase[/]' to clear"
                " all links for this spec.",
                count=str(len(linked)),
                name=spec,
                phrase=phrase,
            ),
            label="Clear links",
            phrase=phrase,
            run=lambda: clear_links(self.app, linked),
        )


async def confirm_delete_spec(
    app: App, spec: Path, results_dir: Path, models_dir: Path
) -> bool:
    """Run it in a worker. `True` once the spec file is gone."""
    if not await app.push_screen_wait(DeleteSpecModal(spec, results_dir, models_dir)):
        return False
    try:
        deleted = specs_store.delete(spec)
    except OSError as error:
        app.notify(
            f"Couldn't delete {spec.name}: {error.strerror or error}",
            severity="error",
        )
        return False
    if not deleted:
        app.notify(f"{spec.name} was already deleted.")
    return True
