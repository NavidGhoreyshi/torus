"""Compact right-rail workspace for the Torus dashboard."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Button, ContentSwitcher, Static

from ..theme import icon, panel_heading
from .agents_panel import AgentsPanel
from .backlog_panel import BacklogPanel
from .cpu_ram import CpuRamWidget
from .docker_widget import DockerWidget
from .notes_panel import NotesPanel
from .port_map import PortMapWidget
from .tmux_windows_panel import TmuxWindowsPanel


class Sidebar(Widget, can_focus=True):
    """One bounded rail: windows, live ops, work queue, notes, and stack."""

    class TabChanged(Message):
        def __init__(self, tab: str) -> None:
            super().__init__()
            self.tab = tab

    TABS = (
        ("overview", "OPS", "system"),
        ("windows", "WINDOWS", "selected"),
        ("backlog", "QUEUE", "project"),
        ("notes", "NOTES", "inactive"),
        ("stack", "STACK", "active"),
    )

    def __init__(self, tmux_session: str = "main", **kwargs) -> None:
        super().__init__(**kwargs)
        self.tmux_session = tmux_session
        self._active_tab = "windows"

    def compose(self) -> ComposeResult:
        yield Static(panel_heading("COMMAND DECK", "system", "5 views"), id="sidebar-title")
        with Horizontal(id="sidebar-tabs"):
            for tab_id, label, icon_name in self.TABS:
                yield Button(
                    f"{icon(icon_name)} {label}",
                    id=f"tab-{tab_id}",
                    classes="sidebar-tab" + (" active" if tab_id == self._active_tab else ""),
                    variant="default",
                )
        with ContentSwitcher(initial="sidebar-windows", id="sidebar-switcher"):
            with Vertical(id="sidebar-overview", classes="sidebar-view"):
                yield AgentsPanel(id="agents", tmux_session=self.tmux_session)
                yield CpuRamWidget(id="cpu-ram")
                yield PortMapWidget(id="port-map")
            with Vertical(id="sidebar-windows", classes="sidebar-view"):
                yield TmuxWindowsPanel(tmux_session=self.tmux_session)
            with Vertical(id="sidebar-backlog", classes="sidebar-view"):
                yield BacklogPanel(id="backlog")
            with Vertical(id="sidebar-notes", classes="sidebar-view"):
                yield NotesPanel(id="notes")
            with Vertical(id="sidebar-stack", classes="sidebar-view"):
                yield DockerWidget(id="docker")
                yield Static(
                    "[dim]Container state is polled with the rest of the dashboard.[/dim]",
                    classes="stack-hint",
                )

    @property
    def active_tab(self) -> str:
        return self._active_tab

    def show_tab(self, tab_id: str) -> None:
        if tab_id not in {tab[0] for tab in self.TABS}:
            return
        self._active_tab = tab_id
        self.query_one(ContentSwitcher).current = f"sidebar-{tab_id}"
        if tab_id == "stack":
            self.poll_docker()
        for current_id, _, _ in self.TABS:
            button = self.query_one(f"#tab-{current_id}", Button)
            button.set_class(current_id == tab_id, "active")
        self.post_message(self.TabChanged(tab_id))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id and event.button.id.startswith("tab-"):
            self.show_tab(event.button.id.removeprefix("tab-"))
            event.stop()

    def on_key(self, event) -> None:
        if event.key in {str(i) for i in range(1, len(self.TABS) + 1)}:
            self.show_tab(self.TABS[int(event.key) - 1][0])
            event.stop()
        elif event.key in ("left", "h"):
            self._cycle(-1)
            event.stop()
        elif event.key in ("right", "l"):
            self._cycle(1)
            event.stop()

    def _cycle(self, delta: int) -> None:
        ids = [tab[0] for tab in self.TABS]
        index = (ids.index(self._active_tab) + delta) % len(ids)
        self.show_tab(ids[index])

    def render_agents(self, sessions, tmux_session: str | None = None) -> None:
        agents = self.query_one("#agents", AgentsPanel)
        if tmux_session:
            agents.tmux_session = tmux_session
        agents.render_agents(sessions)

    def render_windows(self, windows, tmux_session: str) -> None:
        self.query_one(TmuxWindowsPanel).render_windows(windows, tmux_session)

    def render_backlog(self, backlog) -> None:
        self.query_one("#backlog", BacklogPanel).render_backlog(backlog)

    def poll_system(self) -> None:
        self.query_one("#cpu-ram", CpuRamWidget)._poll()
        self.query_one("#port-map", PortMapWidget)._poll()

    def poll_docker(self) -> None:
        self.query_one("#docker", DockerWidget)._poll()

    def refresh_notes(self) -> None:
        self.query_one("#notes", NotesPanel)._refresh()
