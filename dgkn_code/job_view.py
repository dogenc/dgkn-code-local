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
