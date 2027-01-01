"""Terminalansichten für Modellkontext und Ausführungsbelege."""
from __future__ import annotations

from .language import tr

from collections import Counter

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, OptionList, Static

from . import context_view, theme as T
from .agent import Agent
from .report import TaskReport


class Inspector(ModalScreen):
    BINDINGS = [("escape", "dismiss", "Schließen")]
    DEFAULT_CSS = """
    Inspector { align: center middle; background: #000000 65%; }
    Inspector > Vertical { width: 94%; max-width: 120; height: 90%; padding: 0 1; background: #17142a; border: round #22b8ff; }
    Inspector OptionList { height: 1fr; min-height: 2; background: #17142a; }
    Inspector VerticalScroll { height: 2fr; border-top: solid #3a3460; }
    Inspector .actions { height: auto; }
    Inspector .inspect-title { color: #22b8ff; text-style: bold; margin-bottom: 1; }
    Inspector Button { min-width: 8; width: auto; margin-right: 1; }
    """

    def show_text(self, body: str) -> None:
        self.query_one("#detail", Static).update(Text(body))
        self.query_one(VerticalScroll).scroll_home(animate=False)


class ContextScreen(Inspector):
    def __init__(self, agent: Agent, readonly: bool):
        super().__init__()
        self.agent = agent
        self.readonly = readonly
        self.entries = context_view.entries(agent)
        self.preview = False
        self.preview_index = None

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(tr("Modellkontext  ·  Esc schließen", "Model context · Esc to close"), classes="inspect-title")
            yield Static(id="totals")
            yield OptionList(id="entries")
            with VerticalScroll():
                yield Static(id="detail")
            with Horizontal(classes="actions"):
                yield Button(tr("Merken", "Keep"), id="keep")
                yield Button(tr("Kürzung ansehen", "Preview trim"), id="trim")

    def on_mount(self) -> None:
        selected = next((i for i in reversed(range(len(self.entries))) if self.entries[i].tool), 0)
        self.fill(selected)
        self.query_one(OptionList).focus()

    def fill(self, index: int) -> None:
        self.entries = context_view.entries(self.agent)
        totals = Counter()
        for e in self.entries:
            totals[e.group] += len(e.text)
        used = self.agent.estimate_tokens()
        summary = tr("Geschätzt ", "Estimated ") + f"{used:,} / {self.agent.cfg['num_ctx']:,} Tokens\n".replace(",", ".")
        summary += "  ·  ".join(f"{k} ≈{round(v / 3.5)}" for k, v in totals.items())
        if self.readonly:
            summary += tr("\nMomentaufnahme während der Aufgabe", "\nSnapshot during the task")
        self.query_one("#totals", Static).update(Text(summary))
        listing = self.query_one(OptionList)
        listing.clear_options()
        listing.add_options([Text(f"{'★ ' if e.kept else ''}{e.group} · {e.title}  ≈{e.tokens}") for e in self.entries])
        listing.highlighted = index if self.entries else None
        self.select_entry()

    def on_option_list_option_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        # A queued highlight for the same row must not discard an active preview.
        if not self.preview or self.preview_index != self.query_one(OptionList).highlighted:
            self.select_entry()

    def select_entry(self) -> None:
        self.preview = False
        self.preview_index = None
        index = self.query_one(OptionList).highlighted
        if index is None or index >= len(self.entries):
            return
        e = self.entries[index]
        self.show_text(e.text)
        keep = self.query_one("#keep", Button)
        keep.label = tr("Lösen", "Unpin") if e.kept else tr("Merken", "Keep")
        keep.disabled = self.readonly or e.tool not in ("read_file", "run_shell")
        trim = self.query_one("#trim", Button)
        trim.label = tr("Kürzung ansehen", "Preview trim")
        trim.disabled = self.readonly or e.tool != "run_shell" or context_view.shortened(e.text) == e.text

    def on_button_pressed(self, event: Button.Pressed) -> None:
        index = self.query_one(OptionList).highlighted
        if index is None or self.readonly or self.app.busy or self.agent is not self.app.agent:
            return
        e = self.entries[index]
        if event.button.id == "keep" and e.tool in ("read_file", "run_shell"):
            keep = self.agent.messages[e.message].setdefault("_dgkn", {}).setdefault("keep", [])
            if e.kept:
                keep.remove(e.slot)
            else:
                keep.append(e.slot)
        elif event.button.id == "trim":
            if not self.preview or self.preview_index != index:
                self.preview = True
                self.preview_index = index
                compact = context_view.shortened(e.text)
                self.show_text(compact)
                event.button.label = tr("Übernehmen", "Apply") + f" (−≈{round((len(e.text) - len(compact)) / 3.5)})"
                return
            if not context_view.trim_entry(self.agent.messages, e):
                return
            self.agent.stats.ctx_used = self.agent.estimate_tokens()
        self.app.save_state()
        self.app.topbar.refresh()
        self.fill(index)


class ReportScreen(Inspector):
    def __init__(self, report: TaskReport):
        super().__init__()
        self.report = report
        self.items = [(f"Diff · {c['path']}", c["diff"]) for c in report.changes]
        for c in report.commands:
            when = ""
            if report.changes:
                when = f"nach Änderung {c['revision']} · " if c["revision"] else "vor erster Änderung · "
            self.items.append((f"{c['state'] if c['test'] else 'Shell'} · {when}{c['command']}",
                               f"$ {c['command']}\n{c['output']}"))
        for c in report.changes:
            if "syntax" in c:
                status = {True:"aktuell",False:"abweichend oder unprüfbar"}.get(c.get("current"),"offen")
                self.items.append((f"Prüfung · {c['path']}",f"Rücklesen nach Schreiben OK · Syntax {c['syntax']} · Endstand {status}\n{c['detail']}"))

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(tr("Aufgabenergebnis  ·  Esc schließen", "Task report · Esc to close"), classes="inspect-title")
            yield Static(Text(self.report.summary()))
            if self.items:
                yield OptionList(*(Text(label) for label, _ in self.items))
            with VerticalScroll():
                yield Static(Text(self.items[0][1] if self.items else tr("Keine Dateiänderungen oder Befehle erfasst.", "No file changes or commands recorded.")), id="detail")

    def on_option_list_option_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        self.show_text(self.items[event.option_index][1])


class ResultLine(Static, can_focus=True):
    BINDINGS = [("enter", "open", "Details")]
    DEFAULT_CSS = """
    ResultLine { height: auto; margin-top: 1; padding-left: 1; border-left: solid #22b8ff; }
    ResultLine:focus { background: #1d1935; }
    """

    def __init__(self, report: TaskReport):
        super().__init__(Text.assemble(("Ergebnis  ", f"bold {T.CYAN}"), report.summary(), ("  › Details", T.CYAN)))
        self.report = report

    def action_open(self) -> None:
        self.app.push_screen(ReportScreen(self.report))

    def on_click(self) -> None:
        self.action_open()
