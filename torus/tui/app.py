"""Torus app — Slice 3+4: Interactivity, ops widgets, polish.

Action menus on project cards, backlog add/toggle/cancel/edit,
notes append, command palette (Ctrl+P), mouse support,
self-throttling pollers based on tmux window focus, animation controller.
"""

from __future__ import annotations

import time as _time
import subprocess
from datetime import datetime
from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Input, Static
from rich.markup import escape

from ..core import backlog as backlog_core
from ..core import config as config_core
from ..core import projects as projects_core
from ..core import tmuxctl
from ..core.models import AgentSession, AppConfig, Project
from ..core.tmuxctl import new_window, select_window
from .anim import AnimationController
from .palette import TorusCommands
from .theme import icon, panel_heading, pulse_icon, theme_css
from .widgets.action_menu import ActionMenu
from .widgets.agents_panel import AgentsPanel
from .widgets.project_card import ProjectCard
from .widgets.sidebar import Sidebar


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
        self.tmux_windows: list[dict[str, str]] = []
        self._project_session_counts: dict[str, int] = {}
        self.anim: AnimationController = AnimationController(self.cfg.animation)
        self._hub_focused: bool = True
        self._last_sysinfo_poll: float = 0.0
        self._last_agents_poll: float = 0.0
        self._pulse_frame: int = 0

    def compose(self) -> ComposeResult:
        yield Static(id="header")
        with Horizontal(id="main"):
            with Vertical(id="projects-area"):
                yield Static(panel_heading("PROJECTS", "project", "workspace"), classes="panel-title")
                yield Vertical(id="projects-grid")
            yield Sidebar(id="sidebar", tmux_session=self.cfg.tmux_session)
        yield Static(id="statusbar")

    async def on_mount(self) -> None:
        self.stylesheet.add_source(theme_css(self.cfg.accent), read_from=("theme", "generated"))
        await self._load_data()
        self._refresh_windows()
        self._render_agents()
        self._render_sysinfo()
        self._render_header()
        self._render_statusbar()
        self.set_interval(0.5, self._poll_loop)

    async def _load_data(self) -> None:
        self.projects = projects_core.enrich_all(
            config_core.load_projects(self.cfg.scan_roots, self.cfg.ignore_paths)
        )
        self.backlog = backlog_core.load(config_core.BACKLOG_FILE)

        grid = self.query_one("#projects-grid", Vertical)
        await grid.remove_children()
        if not self.projects:
            await grid.mount(
                Static(
                    f"[dim]{icon('inactive')}[/] [yellow]NO PROJECTS[/]\n"
                    "  Add entries to ~/.config/torus/projects.yaml",
                    classes="empty-state",
                )
            )
        # Two columns preserve readable tile widths while six compact rows fit
        # inside a short 24-row terminal (header/status included).
        for i in range(0, len(self.projects), 2):
            row = Horizontal(classes="card-row")
            await grid.mount(row)
            for project in self.projects[i : i + 2]:
                await row.mount(ProjectCard(project))

        self.query_one(Sidebar).render_backlog(self.backlog)

    def _poll_loop(self) -> None:
        # The first timer tick can race async composition in headless runs or
        # during a slow filesystem scan; wait until the chrome is attached.
        if not self.query("#header"):
            return
        if self.anim.spinners():
            self._pulse_frame += 1
            self._render_header()
        self._hub_focused = tmuxctl.is_hub_focused(
            self.cfg.tmux_session, self.cfg.tmux_hub_window
        )
        self._refresh_agents()
        if self.query(Sidebar):
            self._refresh_windows()
        self._render_sysinfo()

    def _refresh_agents(self) -> None:
        now = _time.time()
        interval = (
            self.cfg.poll_focused_ms / 1000
            if self._hub_focused
            else self.cfg.poll_unfocused_ms / 1000
        )
        if now - self._last_agents_poll < interval:
            return
        self._last_agents_poll = now
        self.agent_sessions = tmuxctl.detect_agent_sessions(
            session=tmuxctl.resolve_session(self.cfg.tmux_session),
            harnesses=self.cfg.harnesses,
        )
        self._project_session_counts = self._build_session_counts()
        self._render_agents()
        self._update_project_cards()
        self._render_header()

    def _refresh_windows(self) -> None:
        session = tmuxctl.resolve_session(self.cfg.tmux_session)
        self.tmux_windows = tmuxctl.list_windows(session)
        self.query_one(Sidebar).render_windows(self.tmux_windows, session)

    def _build_session_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for s in self.agent_sessions:
            if s.project_path:
                counts[s.project_path] = counts.get(s.project_path, 0) + 1
        return counts

    def _render_agents(self) -> None:
        self.query_one(Sidebar).render_agents(
            self.agent_sessions,
            tmuxctl.resolve_session(self.cfg.tmux_session),
        )

    def _render_sysinfo(self) -> None:
        now = _time.time()
        interval = 1.0 if self._hub_focused else 10.0
        if now - self._last_sysinfo_poll < interval:
            return
        self._last_sysinfo_poll = now
        sidebar = self.query_one(Sidebar)
        sidebar.poll_system()
        if sidebar.active_tab == "stack":
            sidebar.poll_docker()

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

        # Low-frequency pulse keeps the dashboard alive without blinking.
        pulse = pulse_icon(self._pulse_frame)
        live = f"[green]{pulse} ONLINE[/]" if self._hub_focused else f"[dim]{icon('idle')} OFFLINE[/]"

        parts = [
            "[bold cyan]TORUS[/] [dim]//[/] [bold white]MISSION CONTROL[/]",
            "[dim]developer command center[/]",
            live,
            f"[white]{len(self.projects)}[/] projects [dim]({git_projects} git)[/dim]",
        ]
        if agent_count:
            parts.append(
                f"[bold cyan]{icon('agent')} {agent_count} agent{'s' if agent_count != 1 else ''}[/]"
            )
        else:
            parts.append("[dim]no agents[/dim]")
        parts.append(f"[bold yellow]{icon('project')} {pending}[/] todos")
        parts.append(f"[dim]motion {self.anim.level_name}[/]")
        title = f"[bold cyan]{icon('project')} TORUS[/] [dim]//[/] [bold white]MISSION CONTROL[/]"
        metrics = "  [dim]│[/]  ".join(parts[1:])
        self.query_one("#header", Static).update(f"{title}\n{metrics}")

    def _render_statusbar(self) -> None:
        sb = (
            "[bold cyan]TAB[/] next  "
            "[bold cyan]ENTER[/] actions  "
            "[bold cyan]SPACE[/] toggle  "
            "[bold cyan]A[/] todo  "
            "[bold cyan]N[/] note  "
            "[bold cyan]CTRL+P[/] palette  "
            "[bold cyan]Q[/] quit"
        )
        self.query_one("#statusbar", Static).update(sb)

    # ---- Project card action menu (Enter on card) ----

    def on_project_card_action_requested(self, event: ProjectCard.ActionRequested) -> None:
        card = event.card
        project = card.project
        self._show_project_menu(project)

    def on_project_card_unpin_requested(self, event: ProjectCard.UnpinRequested) -> None:
        """Persist the card path as ignored and rebuild the board."""
        resolved = str(event.card.project.path.expanduser().resolve())
        ignored = {
            str(Path(raw_path).expanduser().resolve())
            for raw_path in self.cfg.ignore_paths
        }
        if resolved not in ignored:
            self.cfg.ignore_paths.append(resolved)
        config_core.save_config(self.cfg)
        self.notify(f"Unpinned {event.card.project.name}", timeout=2)
        self.run_worker(self._load_data(), exclusive=True)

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
            items.append(("Jump to session ->", lambda: self._show_session_submenu(sessions_for_project)))

        items.append(("Launch harness ->", lambda: self._show_harness_submenu(project)))

        items.append(("Open in VS Code", lambda: self.code_open(project)))
        items.append(("New shell window", lambda: self.new_shell(project)))

        self.push_screen(ActionMenu(f"Actions — {escape(project.name)}", items))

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
        select_window(
            tmuxctl.resolve_session(self.cfg.tmux_session),
            session.tmux_window_id,
        )

    def jump_to_session(self, project: Project) -> None:
        sessions = [
            s for s in self.agent_sessions
            if s.project_path and str(project.path) == s.project_path
        ]
        if sessions:
            select_window(
                tmuxctl.resolve_session(self.cfg.tmux_session),
                sessions[0].tmux_window_id,
            )

    def code_open(self, project: Project) -> None:
        try:
            subprocess.Popen(["code", str(project.path)])
        except OSError:
            pass

    def new_shell(self, project: Project) -> None:
        created = new_window(
            session=self.cfg.tmux_session,
            name=project.name,
            cwd=str(project.path),
        )
        if not created:
            detail = tmuxctl.last_tmux_error()
            message = f"Could not open a tmux window in session '{self.cfg.tmux_session}'"
            if detail:
                message += f": {detail}"
            self.notify(
                message,
                title="tmux unavailable",
                severity="error",
                timeout=5,
            )
        else:
            self.notify(f"Opened shell for {project.name}", timeout=2)

    def launch_harness(self, project: Project, harness: str) -> bool:
        win_name = f"{project.name}:{harness}"
        created = new_window(
            session=self.cfg.tmux_session,
            name=win_name,
            cwd=str(project.path),
            command=harness,
        )
        if not created:
            detail = tmuxctl.last_tmux_error()
            message = f"Could not launch {harness} in tmux session '{self.cfg.tmux_session}'"
            if detail:
                message += f": {detail}"
            self.notify(
                message,
                title="Harness launch failed",
                severity="error",
                timeout=5,
            )
        else:
            self.notify(f"Launched {harness} for {project.name}", timeout=2)
        return created

    # ---- Backlog helpers (used by command palette) ----

    def add_todo(self) -> None:
        async def on_input(text: str | None) -> None:
            if text and text.strip():
                backlog_core.add_item(self.backlog, text.strip())
                backlog_core.save(config_core.BACKLOG_FILE, self.backlog)
                self.query_one(Sidebar).render_backlog(self.backlog)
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
                self.query_one(Sidebar).refresh_notes()
        self.push_screen(_InputModal("Add note", "Enter note text…"), on_input)

    # ---- Config reload ----

    def set_animation_level(self, level: int) -> None:
        self.anim.level = max(0, min(3, level))
        self.cfg.animation = self.anim.level
        config_core.save_config(self.cfg)
        self._render_header()
        self.notify(f"Motion: {self.anim.level_name} (saved)", timeout=2)

    def action_reload_config(self) -> None:
        """Reload config through Textual's worker scheduler.

        Keeping this public action synchronous means key bindings and command
        palette callbacks behave identically while the mount work remains
        safely awaitable.
        """
        self.run_worker(self._reload_config(), exclusive=True)

    async def _reload_config(self) -> None:
        self.cfg = config_core.load_config()
        self.anim.level = self.cfg.animation
        self.stylesheet.add_source(theme_css(self.cfg.accent), read_from=("theme", "generated"))
        self.query_one(Sidebar).query_one("#agents", AgentsPanel).tmux_session = self.cfg.tmux_session
        await self._load_data()
        self._render_header()
        self._render_statusbar()
        self.notify("Config reloaded", timeout=2)

    # ---- Show help ----

    def action_show_help(self) -> None:
        help_text = (
            f"[bold cyan]{icon('project')} TORUS HELP[/]\n"
            "[dim]Keyboard controls for the command center[/]\n\n[/]"
            "  [bold]Tab[/bold] / [bold]Shift+Tab[/bold]  Cycle panels\n"
            "  [bold]j/k[/bold] or [bold]up/down[/bold]  Navigate within panel\n"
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
