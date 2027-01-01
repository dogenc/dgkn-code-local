"""Mini-Dashboard oben: System (GPU/CPU/RAM live) + Kontext-Regler mit VRAM/RAM-Rechnung."""
from __future__ import annotations

from .language import tr

from typing import TYPE_CHECKING

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.events import Click, MouseDown, MouseMove, MouseScrollDown, MouseScrollUp, MouseUp
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Static

from . import theme as T
from .theme import CYAN as ACCENT2, MUTED
from .estimate import GB

if TYPE_CHECKING:
    from .app import DGKNApp

LEVEL_COLOR = {"gpu": "#3dffa8", "partial": "#ffc04d", "heavy": "#ff9f43", "oom": "#ff5470"}


def fmt_ctx(n: int) -> str:
    if n >= 1048576 and n % 1048576 == 0:
        return f"{n // 1048576}M"
    return f"{n // 1024}k" if n >= 1024 and n % 1024 == 0 else f"{n / 1000:.1f}k"


def gb(n: float) -> str:
    return f"{n / GB:.1f}"


def bar(frac: float, width: int, color: str, frac2: float = 0.0, color2: str = "#a77bff") -> Text:
    """Balken; optional zweiter Abschnitt (z.B. Anteil von Ollama)."""
    frac = max(0.0, min(1.0, frac))
    a = round(frac2 * width)
    b = max(0, round(frac * width) - a)
    t = Text()
    t.append("█" * a, style=color2)
    t.append("█" * b, style=color)
    t.append("░" * max(0, width - a - b), style=T.LINE2)
    return t


def level_of(fit: dict) -> str:
    if fit["level"] == "partial" and fit["cpu_pct"] > 0.35:
        return "heavy"
    return fit["level"]


class ClickLabel(Static):
    ALLOW_SELECT = False
    class Pressed(Message):
        def __init__(self, action: str):
            super().__init__()
            self.action = action

    def __init__(self, label: str, action: str, **kw):
        super().__init__(label, **kw)
        self.action = action

    def on_click(self, event: Click) -> None:
        event.stop()
        self.post_message(self.Pressed(self.action))


class CtxSlider(Widget, can_focus=True):
    """Schieberegler über diskrete Kontextstufen. Maus: klicken/ziehen/scrollen. Tastatur: ←/→ Pos1/Ende."""

    DEFAULT_CSS = "CtxSlider { height: 1; width: 1fr; }"
    ALLOW_SELECT = False  # Ziehen soll den Regler bewegen, nicht Text markieren
    BINDINGS = [Binding("left", "step(-1)", show=False), Binding("right", "step(1)", show=False),
                Binding("home", "jump(0)", show=False), Binding("end", "jump(-1)", show=False)]

    class Changed(Message):
        def __init__(self, value: int, final: bool):
            super().__init__()
            self.value, self.final = value, final

    def __init__(self, **kw):
        super().__init__(**kw)
        self.steps: list[int] = [16384]
        self.step_colors: list[str] = ["#3dffa8"]
        self.index = 0
        self.dragging = False

    def configure(self, steps: list[int], colors: list[str], value: int) -> None:
        self.steps, self.step_colors = steps or [value], colors or ["#3dffa8"] * len(steps)
        if not self.dragging:
            self.index = min(range(len(self.steps)), key=lambda i: abs(self.steps[i] - value))
        self.refresh()

    @property
    def value(self) -> int:
        return self.steps[self.index]

    def _x_to_index(self, x: int) -> int:
        w = max(2, self.size.width)
        n = len(self.steps)
        return max(0, min(n - 1, round(x / (w - 1) * (n - 1))))

    def _index_to_x(self, i: int) -> int:
        w = max(2, self.size.width)
        n = max(2, len(self.steps))
        return round(i / (n - 1) * (w - 1))

    def render(self) -> Text:
        w = max(2, self.size.width)
        pos = self._index_to_x(self.index)
        t = Text(no_wrap=True)
        for x in range(w):
            color = self.step_colors[self._x_to_index(x)]
            if x == pos:
                t.append("●", style=f"bold {'#ffffff' if self.has_focus or self.dragging else ACCENT2}")
            else:
                t.append("━" if x < pos else "─", style=color if x < pos else f"{color} dim")
        return t

    def _set(self, i: int, final: bool) -> None:
        i = max(0, min(len(self.steps) - 1, i))
        if i != self.index or final:
            self.index = i
            self.refresh()
            self.post_message(self.Changed(self.value, final))

    def on_mouse_down(self, event: MouseDown) -> None:
        event.stop()
        self.dragging = True
        self.capture_mouse()
        self.focus()
        self._set(self._x_to_index(event.x), False)

    def on_mouse_move(self, event: MouseMove) -> None:
        if self.dragging:
            self._set(self._x_to_index(event.x), False)

    def on_mouse_up(self, event: MouseUp) -> None:
        if self.dragging:
            self.dragging = False
            self.release_mouse()
            self._set(self._x_to_index(event.x), True)

    def on_mouse_scroll_up(self, event: MouseScrollUp) -> None:
        event.stop()
        self._set(self.index + 1, True)

    def on_mouse_scroll_down(self, event: MouseScrollDown) -> None:
        event.stop()
        self._set(self.index - 1, True)

    def action_step(self, d: int) -> None:
        self._set(self.index + d, True)

    def action_jump(self, i: int) -> None:
        self._set(len(self.steps) - 1 if i < 0 else i, True)


class HardwareLine(Static):
    """Keep live readings visible when the full system panel doesn't fit."""

    def render(self) -> Text:
        live = self.app.hw_live
        if live is None:
            return Text("Erkenne Hardware …", style=T.MUTED)
        gpu = f"{live.gpu_util}%" if live.ok else "–"
        ram = vram = "–"
        if live.ram_total:
            used = live.ram_total - live.ram_avail
            ram = f"{gb(used)}/{gb(live.ram_total)} GB"
        if live.ok and live.vram_total:
            vram = f"{gb(live.vram_used)}/{gb(live.vram_total)} GB"
        elif live.vram_total:
            vram = f"{gb(live.vram_total)} GB gesamt"
        if self.size.width < 54:
            if live.ram_total:
                ram = f"{1 - live.ram_avail / live.ram_total:.0%}"
            vram = f"{live.vram_used / live.vram_total:.0%}" if live.ok and live.vram_total else "–"
        if self.size.width >= 70 and live.ok:
            gpu += f" · {live.gpu_temp:.0f}°C"
        line = Text(no_wrap=True, overflow="ellipsis")
        for label, value, color in (("GPU", gpu, T.CYAN), ("RAM", ram, T.MINT), ("VRAM", vram, T.VIOLET)):
            if line:
                line.append("  ")
            line.append(label + " ", style=f"bold {color}")
            line.append(value, style=T.TEXT)
        static = self.app.hw_static
        if static and static.gpu_name and self.size.width >= line.cell_len + len(static.gpu_name) + 3:
            line.append(" · " + static.gpu_name, style=T.SOFT)
        return line


class Dashboard(Horizontal):
    DEFAULT_CSS = f"""
    Dashboard {{ height: 6; background: {T.NIGHT}; border-bottom: solid {T.LINE}; padding: 0 2; }}
    Dashboard #sys {{ width: 58; height: 5; padding: 0 2 0 0; border-right: solid {T.LINE}; }}
    Dashboard #ctx {{ width: 1fr; height: 5; padding: 0 0 0 2; }}
    Dashboard #ctx-row {{ height: 1; }}
    Dashboard #sys, Dashboard #ctx-head, Dashboard #ctx-info {{ text-wrap: nowrap; text-overflow: ellipsis; }}
    Dashboard .knob {{ width: 3; color: {ACCENT2}; text-style: bold; }}
    Dashboard .knob:hover {{ background: #2b2645; }}
    Dashboard #auto {{ width: auto; padding: 0 1; color: {T.SOFT}; background: {T.LINE}; text-style: bold; margin-left: 1; }}
    Dashboard #auto.on {{ background: {T.MINT}; color: {T.NIGHT}; }}
    Dashboard #auto:hover {{ background: {T.CYAN}; color: {T.NIGHT}; }}
    """

    def compose(self) -> ComposeResult:
        yield HardwareLine(id="hardware-line")
        yield Static("", id="sys")
        with Vertical(id="ctx"):
            yield Static("", id="ctx-head")
            with Horizontal(id="ctx-row"):
                yield ClickLabel(" − ", "dec", classes="knob")
                yield CtxSlider(id="slider")
                yield ClickLabel(" + ", "inc", classes="knob")
                yield ClickLabel("AUTO", "auto", id="auto")
            yield Static("", id="ctx-info")

    # ------------------------------------------------------------------ Aktualisieren
    def refresh_all(self, preview_ctx: int | None = None) -> None:
        app: DGKNApp = self.app  # type: ignore[assignment]
        self.query_one(HardwareLine).refresh()
        self.query_one("#sys", Static).update(self._sys_text(app))
        self._update_ctx(app, preview_ctx)

    def _sys_text(self, app: "DGKNApp") -> Text:
        s, li = app.hw_static, app.hw_live
        t = Text(no_wrap=True, overflow="ellipsis")
        if s is None:
            t.append("Erkenne Hardware …", style=MUTED)
            return t
        t.append("GPU  ", style=f"bold {T.CYAN}")
        t.append(s.gpu_name or "keine dedizierte GPU erkannt", style="bold white")
        if s.gpu_vram:
            t.append(f" · {gb(s.gpu_vram)} GB", style="#cfcaf0")
        if li and li.ok:
            tc = "#3dffa8" if li.gpu_temp < 70 else "#ffc04d" if li.gpu_temp < 85 else "#ff5470"
            t.append(f" · {li.gpu_temp:.0f}°C", style=tc)
            t.append(f" · {li.gpu_util}%", style="#cfcaf0")
        t.append("\nVRAM ", style=f"bold {T.VIOLET}")
        if li and li.ok and li.vram_total:
            ov = app.ollama_vram
            frac = li.vram_used / li.vram_total
            col = "#3dffa8" if frac < 0.75 else "#ffc04d" if frac < 0.92 else "#ff5470"
            t.append_text(bar(frac, 16, col, ov / li.vram_total))
            t.append(f" {gb(li.vram_used)}/{gb(li.vram_total)} GB", style=col)
            if ov:
                t.append(f"  Ollama {gb(ov)}", style="#a77bff")
        else:
            t.append("Belegung nicht verfügbar", style=MUTED)
        t.append("\nCPU  ", style=f"bold {T.MUTED}")
        t.append(s.cpu_name or "?", style="white")
        if s.cpu_cores:
            t.append(f" · {s.cpu_cores}C/{s.cpu_threads}T", style="#cfcaf0")
        t.append("\nRAM  ", style=f"bold {T.MINT}")
        if li and li.ram_total:
            used = li.ram_total - li.ram_avail
            frac = used / li.ram_total
            col = "#3dffa8" if frac < 0.75 else "#ffc04d" if frac < 0.9 else "#ff5470"
            t.append_text(bar(frac, 16, col))
            t.append(f" {gb(used)}/{gb(li.ram_total)} GB", style=col)
        t.append("\n     " + (s.ram_desc or ""), style=MUTED)
        return t

    def _update_ctx(self, app: "DGKNApp", preview_ctx: int | None) -> None:
        head = self.query_one("#ctx-head", Static)
        info = self.query_one("#ctx-info", Static)
        slider = self.query_one(CtxSlider)
        auto = self.query_one("#auto", ClickLabel)
        auto.set_class(bool(app.cfg.get("auto_ctx")), "on")
        arch, est = app.arch, app.estimator
        ctx = preview_ctx or app.cfg["num_ctx"]
        if arch is None or app.hw_live is None:
            head.update(Text("Kontext  " + fmt_ctx(ctx), style=f"bold {T.SOFT}"))
            info.update(Text(tr("Bedarf wird berechnet, sobald das Modell bekannt ist …", "Waiting for model memory data …"), style=T.DIM))
            return
        usable = app.usable_vram()
        ram_avail = app.hw_live.ram_avail + app.ollama_ram  # was Ollama belegt, wird beim Neuladen frei
        steps = est.steps(arch, app.cfg["num_ctx"])
        colors = [LEVEL_COLOR[level_of(est.fit(arch, s, usable, ram_avail))] for s in steps]
        slider.configure(steps, colors, ctx)
        rec, why = est.recommend(arch, usable, ram_avail)
        f = est.fit(arch, ctx, usable, ram_avail)
        lv = level_of(f)
        col = LEVEL_COLOR[lv]

        h = Text(no_wrap=True, overflow="ellipsis")
        h.append(tr("Kontext ", "Context "), style=f"bold {T.MUTED}")
        h.append(f"{fmt_ctx(ctx)}", style=f"bold {col}")
        h.append(f" ({ctx:,} Tokens)".replace(",", "."), style=MUTED)
        if preview_ctx and preview_ctx != app.cfg["num_ctx"]:
            h.append(tr("  ← loslassen zum Übernehmen", "  ← release to apply"), style="italic #ffc04d")
        else:
            h.append(tr("  · Empfehlung ", "  · Recommended "), style=MUTED)
            h.append(fmt_ctx(rec), style=f"bold {ACCENT2}")
            h.append(tr(" · Modell max ", " · Model max ") + f"{fmt_ctx(arch.max_ctx) if arch.max_ctx else '?'}", style=MUTED)
        head.update(h)

        t = Text(no_wrap=True, overflow="ellipsis")
        t.append(tr("Bedarf ", "Memory "), style=f"bold {T.MUTED}")
        t.append(f"{gb(f['total'])} GB", style=f"bold {col}")
        t.append(tr(" = Modell ", " = Model ") + f"{gb(f['base'])} + KV-Cache {gb(f['kv'])}", style="#cfcaf0")
        t.append(tr("  ✓ geeicht", "  ✓ calibrated") if f["calibrated"] else tr("  ≈ geschätzt", "  ≈ estimated"), style="#3dffa8" if f["calibrated"] else MUTED)
        kvpt = arch.kv_per_token * 2 / 1024
        hybrid = f", {arch.attn_layers}/{arch.total_layers} Attn" if arch.attn_layers < arch.total_layers else ""
        t.append(f"  · {kvpt:.0f} KB/Token{hybrid}", style=MUTED)
        t.append("\nGPU    ", style=f"bold {T.MUTED}")
        frac_gpu = f["gpu"] / f["total"] if f["total"] else 0
        t.append_text(bar(frac_gpu, 20, "#3dffa8"))
        t.append(f" {gb(f['gpu'])} GB VRAM", style="#3dffa8")
        if f["cpu"] > 0:
            t.append(f"  +  {gb(f['cpu'])} GB CPU/RAM ({f['cpu_pct']:.0%})", style=col)
        t.append(tr("   nutzbar ", "   usable ") + f"{gb(usable)} GB", style=MUTED)
        t.append("\n")
        if lv == "gpu":
            t.append(tr("✓ passt komplett in die GPU – volle Geschwindigkeit", "✓ Fits entirely in GPU memory"), style="#3dffa8")
        elif lv == "partial":
            t.append(f"⚠ {f['cpu_pct']:.0%}" + tr(" läuft auf der CPU – etwas langsamer", " on CPU – reduced speed"), style=col)
        elif lv == "heavy":
            t.append(f"⚠ {f['cpu_pct']:.0%}" + tr(" auf der CPU – deutlich langsamer", " on CPU – much slower"), style=col)
        else:
            t.append(tr("✖ passt nicht in VRAM + freien RAM – Laden kann fehlschlagen", "✖ Exceeds VRAM and available RAM · loading may fail"), style=col)
        if not preview_ctx and ctx != rec and lv != "gpu":
            t.append(f"  · {why}", style=MUTED)
        info.update(t)
