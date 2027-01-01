"""Terminal gallery with optional live HTML rendering."""

from __future__ import annotations

from PIL import Image as Bitmap
from rich.text import Text
from textual.screen import ModalScreen
from textual.widgets import Static

from . import preview
from .banner import Image


class Gallery(ModalScreen):
    DEFAULT_CSS = """
    Gallery { background: #0e0c1a; padding: 1 2; }
    Gallery #gallery-image { height: 1fr; width: 100%; }
    Gallery Static { height: auto; max-height: 4; color: #63dafa; }
    """
    BINDINGS = [
        ("escape", "dismiss", "Zurück"),
        ("left", "move(-1)", "Zurück"),
        ("right", "move(1)", "Weiter"),
        ("r", "reload", "Neu laden"),
    ]

    def __init__(self, root, name, paths, live, *, cached=False):
        super().__init__()
        self.root, self.filename, self.paths, self.live = root, name, paths, live
        self.cached = cached
        self.index = 0
        self.loading = False

    def compose(self):
        yield Static(id="gallery-title")
        yield Image(id="gallery-image")
        yield Static("Esc Schließen" if self.cached else "← → Bild wechseln   R Aktualisieren   Esc Schließen")

    def on_mount(self):
        self.show_page()
        if self.live:
            self.set_interval(5, self.action_reload)

    def show_page(self):
        path = self.paths[self.index]
        with Bitmap.open(path) as raw:
            bitmap = raw.convert("RGB")
        self.query_one("#gallery-image", Image).image = bitmap
        self.query_one("#gallery-title", Static).update(
            Text(
                f"{'LIVE · ' if self.live else ''}{self.filename} · {self.index + 1}/{len(self.paths)} · {bitmap.width} × {bitmap.height}"
            )
        )

    def action_move(self, delta):
        self.index = (self.index + delta) % len(self.paths)
        self.show_page()

    def action_reload(self):
        if not self.cached and not self.loading:
            self.loading = True
            self.run_worker(self.reload_pages(), exclusive=True)

    async def reload_pages(self):
        try:
            notes, paths = await preview.generate(self.root, self.filename)
            if paths:
                self.paths = paths
                self.index %= len(paths)
                self.show_page()
        except Exception as exc:
            self.query_one("#gallery-title", Static).update(Text(f"Vorschau veraltet · {exc}"))
        finally:
            self.loading = False
