"""Torus app — Slice 3: Interactivity.

Action menus on project cards, backlog add/toggle/cancel/edit,
notes append, command palette (Ctrl+P), mouse support.
"""

from __future__ import annotations

import subprocess
from datetime import datetime

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Input, Static

from ..core import backlog as backlog_core
from ..core import config as config_core
from ..core import projects as projects_core
from ..core import sysinfo as sysinfo_core
from ..core import tmuxctl
from ..core.models import AgentSession, AppConfig, Project, PortEntry
from ..core.tmuxctl import new_window, select_window
from .palette import TorusCommands
from .theme import theme_css
from .widgets.action_menu import ActionMenu
from .widgets.agents_panel import AgentsPanel
from .widgets.backlog_panel import BacklogPanel
from .widgets.cpu_ram import CpuRamWidget
from .widgets.docker_widget import DockerWidget
from .widgets.notes_panel import NotesPanel
from .widgets.port_map import PortMapWidget
from .widgets.project_card import ProjectCard


class _InputModal(ModalScreen[str | None]):
    """Modal with a single-line input, returns the entered text or None."""

    def __init__(self, title: str, placeholder: str = "") -> None:
        super().__init__()
        self._prompt = title
        self._placeholder = placeholder

    def compose(self) -> ComposeResult:
        with Vertical(id="input-modal"):
            yield Static(self._prompt, id="input-modal-title")
            yield Input(placeholder=self._placeholder, id="input-modal-field")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value)

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.dismiss(None)
            event.stop()

    def on_mount(self) -> None:
        self.query_one("#input-modal-field", Input).focus()


class TorusApp(App):
    """Personal mission-control dashboard."""

    TITLE = "torus"
    ENABLE_COMMAND_PALETTE = True
    COMMANDS = {TorusCommands}
    BINDINGS = [
        Binding("ctrl+p", "command_palette", "Commands", show=True),
        Binding("tab", "focus_next", "Next", show=True),
        Binding("shift+tab", "focus_previous", "Prev", show=True),
        Binding("q", "quit", "Quit", show=True),
        Binding("?", "show_help", "Help", show=False),
    ]

    def __init__(self) -> None:
        super().__init__()
        config_core.ensure_files()
        self.cfg: AppConfig = config_core.load_config()
        self.projects: list[Project] = []
        self.backlog: backlog_core.BacklogFile | None = None
        self.agent_sessions: list[AgentSession] = []
        self._project_session_counts: dict[str, int] = {}

    def compose(self) -> ComposeResult:
        yield Static(id="header")
        with Horizontal(id="main"):
            with VerticalScroll(id="projects-area"):
                yield Static("PROJECTS", classes="panel-title")
                yield Vertical(id="projects-grid")
            with VerticalScroll(id="sidebar"):
                yield AgentsPanel(
                    id="agents",
                    tmux_session=self.cfg.tmux_session,
                )
                yield CpuRamWidget(id="cpu-ram")
                yield PortMapWidget(id="port-map")
                yield DockerWidget(id="docker")
                yield Static("BACKLOG", classes="panel-title")
                yield BacklogPanel(id="backlog")
                yield NotesPanel(id="notes")
        yield Static(id="statusbar")

    def on_mount(self) -> None:
        self.stylesheet.add_source(theme_css(self.cfg.accent), read_from=("theme", "generated"))
        self._load_data()
        self._render_agents()
        self._render_sysinfo()
        self._render_header()
        self._render_statusbar()
        self.set_interval(2.0, self._refresh_agents)
        self.set_interval(10.0, self._refresh_sysinfo)

    def _load_data(self) -> None:
        self.projects = projects_core.enrich_all(
            config_core.load_projects(self.cfg.scan_roots)
        )
        self.backlog = backlog_core.load(config_core.BACKLOG_FILE)

        grid = self.query_one("#projects-grid", Vertical)
        if not self.projects:
            grid.mount(
                Static(
                    "(no projects — add entries to ~/.config/torus/projects.yaml)",
                    classes="commit",
                )
            )
        for project in self.projects:
            grid.mount(ProjectCard(project))

        self.query_one("#backlog", BacklogPanel).render_backlog(self.backlog)

    def _refresh_agents(self) -> None:
        self.agent_sessions = tmuxctl.detect_agent_sessions(
            session=self.cfg.tmux_session,
            harnesses=self.cfg.harnesses,
        )
        self._project_session_counts = self._build_session_counts()
        self._render_agents()
        self._update_project_cards()
        self._render_header()
        self._refresh_sysinfo()

    def _build_session_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for s in self.agent_sessions:
            if s.project_path:
                counts[s.project_path] = counts.get(s.project_path, 0) + 1
        return counts

    def _render_agents(self) -> None:
        self.query_one("#agents", AgentsPanel).render_agents(self.agent_sessions)

    def _render_sysinfo(self) -> None:
        cpu_ram = self.query_one("#cpu-ram", CpuRamWidget)
        cpu_ram._poll()

        port_map = self.query_one("#port-map", PortMapWidget)
        port_map._poll()

        docker = self.query_one("#docker", DockerWidget)
        docker._poll()

    def _update_project_cards(self) -> None:
        for card in self.query(ProjectCard):
            count = self._project_session_counts.get(str(card.project.path), 0)
            card.update_sessions(count)

    def _render_header(self) -> None:
        git_projects = sum(1 for p in self.projects if p.last_commit_time)
        pending = (
            sum(1 for i in self.backlog.items if i.status.value == "pending")
            if self.backlog
            else 0
        )
        agent_count = len(self.agent_sessions)
        parts = [
            f"[b]TORUS[/b]",
            f"{len(self.projects)} projects [dim]({git_projects} git)[/dim]",
        ]
        if agent_count:
            parts.append(f"[bold]{agent_count} agent{'s' if agent_count != 1 else ''}[/bold]")
        parts.append(f"{pending} todos")
        parts.append(f"anim:{self.cfg.animation}")
        self.query_one("#header", Static).update(" [dim]▪[/dim] ".join(parts))

    def _render_statusbar(self) -> None:
        self.query_one("#statusbar", Static).update(
            "[dim]tab:next  enter:actions  space:toggle  a:add todo  n:add note  ctrl+p:commands  q:quit[/dim]"
        )

    # ---- Project card action menu (Enter on card) ----

    def on_project_card_action_requested(self, event: ProjectCard.ActionRequested) -> None:
        card = event.card
        project = card.project
        self._show_project_menu(project)

    def _show_project_menu(self, project: Project) -> None:
        items: list[tuple[str, callable]] = []

        sessions_for_project = [
            s for s in self.agent_sessions
            if s.project_path and str(project.path) == s.project_path
        ]
        if len(sessions_for_project) == 1:
            s = sessions_for_project[0]
            items.append(("Jump to session", lambda s=s: self._do_jump(s)))
        elif len(sessions_for_project) > 1:
            items.append(("Jump to session →", lambda: self._show_session_submenu(sessions_for_project)))

        items.append(("Launch harness →", lambda: self._show_harness_submenu(project)))

        items.append(("Open in VS Code", lambda: self.code_open(project)))
        items.append(("New shell window", lambda: self.new_shell(project)))

        self.push_screen(ActionMenu(f"Actions — {project.name}", items))

    def _show_session_submenu(self, sessions: list[AgentSession]) -> None:
        items = [(f"  {s.window_name}", lambda s=s: self._do_jump(s)) for s in sessions]
        self.push_screen(ActionMenu("Jump to session", items))

    def _show_harness_submenu(self, project: Project) -> None:
        items = [
            (h, lambda h=h: self.launch_harness(project, h))
            for h in self.cfg.harnesses
        ]
        self.push_screen(ActionMenu("Launch harness", items))

    def _do_jump(self, session: AgentSession) -> None:
        select_window(self.cfg.tmux_session, session.tmux_window_id)

    def jump_to_session(self, project: Project) -> None:
        sessions = [
            s for s in self.agent_sessions
            if s.project_path and str(project.path) == s.project_path
        ]
        if sessions:
            select_window(self.cfg.tmux_session, sessions[0].tmux_window_id)

    def code_open(self, project: Project) -> None:
        try:
            subprocess.Popen(["code", str(project.path)])
        except OSError:
            pass

    def new_shell(self, project: Project) -> None:
        new_window(
            session=self.cfg.tmux_session,
            name=project.name,
            cwd=str(project.path),
        )

    def launch_harness(self, project: Project, harness: str) -> bool:
        win_name = f"{project.name}:{harness}"
        return new_window(
            session=self.cfg.tmux_session,
            name=win_name,
            cwd=str(project.path),
            command=harness,
        )

    # ---- Backlog helpers (used by command palette) ----

    def add_todo(self) -> None:
        async def on_input(text: str | None) -> None:
            if text and text.strip():
                backlog_core.add_item(self.backlog, text.strip())
                backlog_core.save(config_core.BACKLOG_FILE, self.backlog)
                self.query_one("#backlog", BacklogPanel).render_backlog(self.backlog)
                self._render_header()
        self.push_screen(_InputModal("Add todo", "Enter todo text…"), on_input)

    # ---- Notes helpers (used by command palette) ----

    def add_note(self) -> None:
        async def on_input(text: str | None) -> None:
            if text and text.strip():
                now = datetime.now().strftime("%H:%M")
                line = f"- [{now}] {text.strip()}\n"
                with open(config_core.NOTES_FILE, "a") as f:
                    f.write(line)
                self.query_one("#notes", NotesPanel)._refresh()
        self.push_screen(_InputModal("Add note", "Enter note text…"), on_input)

    # ---- Config reload ----

    def action_reload_config(self) -> None:
        self.cfg = config_core.load_config()
        self.stylesheet.add_source(theme_css(self.cfg.accent), read_from=("theme", "generated"))
        self._load_data()
        self._render_header()
        self._render_statusbar()
        self.notify("Config reloaded", timeout=2)

    # ---- Show help ----

    def action_show_help(self) -> None:
        help_text = (
            "[bold]Torus keybindings[/bold]\n\n"
            "  [bold]Tab[/bold] / [bold]Shift+Tab[/bold]  Cycle panels\n"
            "  [bold]j/k[/bold] or [bold]↑/↓[/bold]  Navigate within panel\n"
            "  [bold]Enter[/bold]       Open action menu (on project card) / attach (agents)\n"
            "  [bold]Space[/bold]      Toggle todo done/pending\n"
            "  [bold]a[/bold]           Add todo item\n"
            "  [bold]n[/bold]           Add scratch note\n"
            "  [bold]c[/bold]           Cancel selected todo\n"
            "  [bold]e[/bold]           Open backlog in editor\n"
            "  [bold]x[/bold]           Kill agent session\n"
            "  [bold]Ctrl+P[/bold]     Command palette\n"
            "  [bold]q[/bold]           Quit\n"
            "  [bold]?[/bold]           This help\n"
        )
        self.notify(help_text, title="Help", timeout=10)


def main() -> None:
    TorusApp().run()


if __name__ == "__main__":
    main()
