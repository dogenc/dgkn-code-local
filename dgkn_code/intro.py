"""Start-Intro: blauer Matrix-Regen verdichtet sich zum beleuchteten dgkn Code-Schriftzug.
Jede Taste oder ein Klick überspringt es. Abschaltbar mit `dgkn --no-intro` oder /intro aus."""
from __future__ import annotations

import random
import time

from rich.text import Text
from textual.app import ComposeResult
from textual.events import Click, Key
from textual.screen import Screen
from textual.widget import Widget

from .config import APP_NAME, VERSION

# Zehn Pixelreihen passen mit Halbblöcken in fünf Terminalzeilen.
FONT = {
    "d": ('....##', '....##', '....##', '.#####', '######', '##..##', '##..##', '##..##', '######', '.#####'),
    "g": ('......', '.#####', '######', '##..##', '##..##', '######', '.#####', '....##', '#####.', '.####.'),
    "k": ('##....', '##....', '##....', '##..##', '##.##.', '####..', '####..', '##.##.', '##..##', '##..##'),
    "n": ('......', '......', '......', '#####.', '######', '##..##', '##..##', '##..##', '##..##', '##..##'),
    " ": ('...', '...', '...', '...', '...', '...', '...', '...', '...', '...'),
    "C": ('.#####', '######', '##....', '##....', '##....', '##....', '##....', '##....', '######', '.#####'),
    "o": ('......', '......', '......', '.####.', '######', '##..##', '##..##', '##..##', '######', '.####.'),
    "e": ('......', '......', '......', '.####.', '######', '##..##', '######', '##....', '######', '.#####'),
}
LOGO_TEXT = APP_NAME
NAME = f"v{VERSION}"
COPYRIGHT = "© DGKN@Labs"

# Halbbreite Katakana + Ziffern wie im Film (jeweils 1 Terminal-Zelle breit)
GLYPHS = "ｦｱｳｴｵｶｷｹｺｻｼｽｾｿﾀﾂﾃﾅﾆﾇﾈﾊﾋﾎﾏﾐﾑﾒﾓﾔﾕﾗﾘﾜ0123456789Z:.=*+-<>¦"
# Spur: hell -> dunkel (Index 0 = Kopf)
BLUES = ("#d5faff", "#7fe6ff", "#31baff", "#258bff", "#2565d8", "#18459e", "#102e65", "#0a1939")
FACE = ("#cefbff", "#8ceaff", "#4dccff", "#37a9ff", "#4385ff")
CODE_FACE = ("#f0ebff", "#cfcfff", "#a9baff", "#859cff", "#727cff")
BG = "#030916"

# Zeitplan (Sekunden)
T_LOGO_START, T_LOGO_END = 0.5, 1.65
T_NAME, T_COPY = 1.65, 2.45
T_FADE, T_END = 2.6, 4.0
FPS = 18


def logo_rows() -> list[str]:
    pixels = [".".join(FONT[ch][y] for ch in LOGO_TEXT) for y in range(10)]
    return ["".join(" ▄▀█"[(upper == "#") * 2 + (lower == "#")]
                    for upper, lower in zip(pixels[y], pixels[y + 1])) for y in range(0, 10, 2)]


class MatrixRain(Widget):
    DEFAULT_CSS = f"MatrixRain {{ width: 1fr; height: 1fr; background: {BG}; }}"

    def __init__(self, seed: int | None = None, clock=time.monotonic, **kw):
        super().__init__(**kw)
        self.rng = random.Random(seed)
        self.clock = clock
        self.t0 = clock()
        self.cols: list[dict] = []
        self.glyph_grid: list[list[str]] = []
        self.logo = logo_rows()
        self.code_start = sum(len(FONT[ch][0]) + 1 for ch in LOGO_TEXT[:LOGO_TEXT.index("C")])
        self.lock_at: dict[tuple[int, int], float] = {}
        self._grid = (0, 0)

    @property
    def t(self) -> float:
        return self.clock() - self.t0

    def on_mount(self) -> None:
        self.set_interval(1 / FPS, self._tick)

    def _tick(self) -> None:
        for c in self.cols:
            c["y"] += c["speed"]
            if c["y"] - c["trail"] > self._grid[1]:
                self._respawn(c, top=True)
        # einzelne Zeichen flackern
        h = len(self.glyph_grid)
        if h:
            for _ in range(max(1, self._grid[0] // 3)):
                y, x = self.rng.randrange(h), self.rng.randrange(self._grid[0])
                self.glyph_grid[y][x] = self.rng.choice(GLYPHS)
        self.refresh()

    def _respawn(self, c: dict, top: bool) -> None:
        h = max(1, self._grid[1])
        c["speed"] = self.rng.uniform(0.35, 1.1)
        c["trail"] = self.rng.randint(6, max(8, h // 2))
        c["y"] = -self.rng.uniform(0, h) if top else self.rng.uniform(-h, h)

    def _setup(self, w: int, h: int) -> None:
        self._grid = (w, h)
        self.cols = []
        for _ in range(w):
            c: dict = {}
            self._respawn(c, top=False)
            self.cols.append(c)
        self.glyph_grid = [[self.rng.choice(GLYPHS) for _ in range(w)] for _ in range(h)]
        # Logo-Pixel bekommen zufällige „Einrast“-Zeitpunkte -> Logo kristallisiert aus dem Regen
        self.lock_at = {}
        lw = len(self.logo[0])
        ox, oy = (w - lw) // 2, max(0, h // 2 - 5)
        self.logo_origin = (ox, oy)
        for r, row in enumerate(self.logo):
            for x, ch in enumerate(row):
                if ch != " ":
                    # links früher als rechts, mit Streuung
                    base = T_LOGO_START + (x / max(1, lw)) * (T_LOGO_END - T_LOGO_START) * 0.6
                    self.lock_at[(ox + x, oy + r)] = base + self.rng.uniform(0, (T_LOGO_END - T_LOGO_START) * 0.4)

    def render(self) -> Text:
        w, h = self.size.width, self.size.height
        if not w or not h:
            return Text()
        if (w, h) != self._grid:
            self._setup(w, h)
        t = self.t
        fade = max(0, min(5, int((t - T_FADE) * 4)))
        ox, oy = self.logo_origin
        lw = len(self.logo[0])
        show_logo = w >= lw + 4 and h >= 12
        if not show_logo:
            lw = len(LOGO_TEXT)
            ox, oy = max(0, (w - lw) // 2), max(0, h // 2 - 2)
        glint = (t - T_LOGO_END) * (lw + 8) / 0.85 - 4
        box = (ox - 2, oy - 1, ox + lw + 2, oy + 10)  # Logo + Name + Copyright: Regen dort gedämpft

        # Zeilen für Name und Copyright
        name_y, copy_y = (oy + 7, oy + 9) if show_logo else (oy + 2, oy + 3)
        caption = NAME
        n_typed = 0 if t < T_NAME else min(len(caption), int((t - T_NAME) / 0.07) + 1)
        name = caption[:n_typed]
        name_x = max(0, (w - len(caption)) // 2)
        copy_x = max(0, (w - len(COPYRIGHT)) // 2)

        out = Text(no_wrap=True, overflow="crop")
        for y in range(h):
            run_style, run = None, []

            def flush():
                if run:
                    out.append("".join(run), style=run_style)

            for x in range(w):
                ch, style = " ", None
                # 1) Logo
                lt = self.lock_at.get((x, y)) if show_logo else None
                if lt is not None and t >= lt:
                    col, row = x - ox, y - oy
                    ch = self.logo[row][col]
                    palette = CODE_FACE if col >= self.code_start else FACE
                    highlight = t - lt < 0.09 or abs(col - glint + 0.6 * row) < 2
                    style = "bold #ffffff" if highlight else f"bold {palette[row]}"
                elif show_logo and t >= T_LOGO_END and (x - 1, y - 1) in self.lock_at:
                    ch, style = "░", "#183c77"
                elif not show_logo and t >= T_LOGO_START and y == oy and ox <= x < ox + lw:
                    ch = LOGO_TEXT[x - ox]
                    style = "bold #ffffff" if abs(x - ox - glint) < 1 else f"bold {FACE[2]}"
                elif y == name_y and name_x <= x < name_x + len(caption) and t >= T_NAME:
                    i = x - name_x
                    if i < len(name):
                        ch, style = name[i], "bold #ffffff"
                    elif i == len(name) and n_typed < len(caption):
                        ch, style = "▌", f"bold {FACE[2]}"
                elif y == copy_y and copy_x <= x < copy_x + len(COPYRIGHT) and t >= T_COPY:
                    ch, style = COPYRIGHT[x - copy_x], "#92b8dd"
                else:
                    # 2) Regen
                    c = self.cols[x]
                    d = c["y"] - y
                    if 0 <= d < c["trail"]:
                        level = 0 if d < 1 else 1 + int((d - 1) / max(1, c["trail"] - 1) * (len(BLUES) - 1))
                        in_box = box[0] <= x < box[2] and box[1] <= y < box[3]
                        if in_box and t >= T_NAME - 0.1 and y in (name_y, copy_y):
                            level = len(BLUES)
                        elif in_box and t >= T_LOGO_END:
                            level = max(level, len(BLUES) - 2)
                        level += fade
                        if level < len(BLUES):
                            ch = self.glyph_grid[y][x]
                            style = BLUES[level] + (" bold" if level == 0 else "")
                if style != run_style:
                    flush()
                    run_style, run = style, []
                run.append(ch)
            flush()
            if y < h - 1:
                out.append("\n")
        return out


class IntroScreen(Screen[None]):
    """Vollbild-Intro. Endet von selbst nach ~4 s oder bei Taste/Klick."""
    DEFAULT_CSS = f"IntroScreen {{ background: {BG}; }}"

    def compose(self) -> ComposeResult:
        yield MatrixRain()

    def on_mount(self) -> None:
        self.set_timer(T_END, self._done)

    def _done(self) -> None:
        if self.is_current:
            self.dismiss(None)

    def on_key(self, event: Key) -> None:
        event.stop()
        self._done()

    def on_click(self, event: Click) -> None:
        event.stop()
        self._done()
