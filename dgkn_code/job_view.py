"""Live job viewer for the Textual app."""
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Static

from . import theme as T
from .jobs import Job, Jobs


class JobScreen(ModalScreen):
    DEFAULT_CSS = f"""
    JobScreen {{ align: center middle; background: #000000 65%; }}
    JobScreen > Vertical {{ width: 96%; height: 92%; background: {T.NIGHT};
                             border: round {T.CYAN}; padding: 0 1; }}
    JobScreen #job-head {{ height: auto; color: {T.CYAN}; text-style: bold; }}
    JobScreen #job-scroll {{ height: 1fr; margin: 1 0; }}
    JobScreen #job-foot {{ height: auto; color: {T.SOFT}; }}
    """
    BINDINGS = [
        Binding("escape", "close", show=False, priority=True),
        Binding("left", "step(-1)", show=False, priority=True),
        Binding("right", "step(1)", show=False, priority=True),
        Binding("f", "follow", show=False),
        Binding("ctrl+x", "stop_job", show=False),
    ]

    def __init__(self, pool: Jobs, job: Job):
        super().__init__()
        self.pool = pool
        self.job = job
        self.follow = True
        self.last = None

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(id="job-head")
            with VerticalScroll(id="job-scroll"):
                yield Static(id="job-body")
            yield Static(id="job-foot")

    def on_mount(self):
        self.refresh_job()
        self.set_interval(0.25, self.refresh_job)

    def refresh_job(self):
        job = self.job
        self.query_one("#job-head", Static).update(Text(job.summary()))
        content = ("… ältere Ausgabe gekürzt …\n" if job.clipped else "") + job.output
        if content != self.last:
            self.query_one("#job-body", Static).update(Text(content or "Noch keine Ausgabe."))
            self.last = content
            if self.follow:
                self.query_one("#job-scroll").scroll_end(animate=False)
        status = "an" if self.follow else "aus"
        self.query_one("#job-foot", Static).update(
            f"← → Job wechseln   F Folgen {status}   Strg+X Job stoppen   Esc Schließen")

    def action_step(self, delta):
        ids = list(self.pool.items)
        self.job = self.pool.items[ids[(ids.index(self.job.number) + delta) % len(ids)]]
        self.last = None
        self.refresh_job()

    def action_follow(self):
        self.follow = not self.follow
        self.last = None
        self.refresh_job()

    async def action_stop_job(self):
        await self.pool.stop(self.job)
        self.refresh_job()

    def action_close(self):
        self.dismiss()


class MissionScreen(ModalScreen):
    """Live overview. The detailed view owns log navigation and cancellation."""
    DEFAULT_CSS = f"""
    MissionScreen {{ align: center middle; background: #000000 65%; }}
    MissionScreen > Vertical {{ width: 94%; height: 85%; background: {T.NIGHT};
        border: round {T.CYAN}; padding: 1 2; }}
    MissionScreen Static {{ height: auto; }}
    """
    BINDINGS = [("escape", "dismiss", "Zurück"), ("up", "step(-1)", "Zurück"),
                ("down", "step(1)", "Vor"), ("enter", "open", "Log")]

    def compose(self):
        with Vertical():
            yield Static(id="overview")
            yield Static("↑ ↓ wählen   Enter Log & Stopp   Esc zurück")

    def on_mount(self):
        self.selected = 0
        self.redraw()
        self.set_interval(0.5, self.redraw)

    def rows(self):
        return list(reversed(self.app.job_pool.items.values()))

    def redraw(self):
        pool = self.app.job_pool
        text = Text(f"MISSION CONTROL    {len(pool.active)}/4 aktiv    {self.app.cfg.get('model')}\n", style=T.CYAN)
        live = self.app.hw_live
        if live:
            text.append(f"GPU {live.gpu_util} %   VRAM {live.vram_used/2**30:.1f} / {live.vram_total/2**30:.1f} GiB"
                        f"   RAM {(live.ram_total-live.ram_avail)/2**30:.1f} / {live.ram_total/2**30:.1f} GiB\n")
        count = max(1, self.size.height * 8 // 10 - 9)
        start = max(0, self.selected - count + 1)
        for i, job in enumerate(self.rows()[start:start+count], start):
            text.append("\n" + ("▶ " if i == self.selected else "  ") +
                        job.summary().splitlines()[0][:max(12, self.size.width-16)],
                        style="bold white" if i == self.selected else T.SOFT)
        if not pool.items:
            text.append("\nNoch keine Jobs. Starte /verify oder /agents.\n")
        self.query_one("#overview", Static).update(text)

    def action_step(self, delta):
        self.selected = max(0, min(len(self.rows())-1, self.selected + delta))
        self.redraw()

    def action_open(self):
        if self.selected < len(self.rows()):
            self.app.push_screen(JobScreen(self.app.job_pool, self.rows()[self.selected]))
