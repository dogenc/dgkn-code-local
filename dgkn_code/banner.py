"""Pferdeporträt für die Kopfzeile und die große Logoansicht."""
from __future__ import annotations

from .language import tr

from functools import lru_cache
from pathlib import Path

from PIL import Image as Bitmap
from rich.text import Text
from textual.containers import Horizontal
from textual.widgets import Static
from textual_image.renderable import Image as Renderer, UnicodeImage
from textual_image.widget import HalfcellImage, Image as AutoImage

from . import theme as T
from .config import VERSION


# Das Pferd auch ohne Grafikprotokoll in Farbe anzeigen.
Image = HalfcellImage if Renderer is UnicodeImage else AutoImage


@lru_cache(maxsize=2)
def horse_portrait(background: str) -> Bitmap.Image:
    # Auch Renderer mit reinem RGB-Farbraum sollen die Fläche der TUI übernehmen.
    with Bitmap.open(Path(__file__).with_name("horse.png")) as horse:
        portrait = Bitmap.new("RGB", horse.size, background)
        portrait.paste(horse, mask=horse.getchannel("A"))
    return portrait


def build_banner(model: str = "", params: str = "", cwd: str = "") -> Horizontal:
    info = Text()
    info.append("dgkn", style=f"bold {T.CYAN}")
    info.append(" Code", style=f"bold {T.TEXT}")
    info.append(f"  v{VERSION}", style=f"bold {T.SILVER}")
    info.append("\n" + tr("Dein Coding-Agent, läuft komplett lokal auf Ollama.", "Your coding agent runs locally with Ollama.") + "\n\n", style=T.MUTED)
    for label, val in ((tr("Modell", "Model"), model), ("Setup", params), (tr("Ordner", "Folder"), cwd)):
        if val:
            info.append(f"{label:<8}", style=T.DIM)
            info.append(val + "\n", style=T.SOFT)
    info.append("\n" + tr("Schreib einfach, was du brauchst, zum Beispiel ", "Tell me what you need, for example "), style=T.MUTED)
    info.append(tr("„erklär mir dieses Projekt“", "“explain this project”"), style=T.CYAN)
    info.append(".", style=T.MUTED)

    return Horizontal(
        Image(horse_portrait(T.NIGHT), classes="banner-horse"),
        Static(info, classes="banner-info"),
        classes="banner",
    )
