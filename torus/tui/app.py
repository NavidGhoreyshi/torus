"""Torus app — Slice 2: tmux & agents.

Live agents panel with auto-detection of running harness sessions,
launch/attach capabilities, and project-level session indicators.
"""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Static

from ..core import backlog as backlog_core
from ..core import config as config_core
from ..core import projects as projects_core
from ..core import tmuxctl
from ..core.models import AgentSession, AppConfig, Project
from .theme import theme_css
from .widgets.agents_panel import AgentsPanel
from .widgets.backlog_panel import BacklogPanel
from .widgets.project_card import ProjectCard


class TorusApp(App):
    """Personal mission-control dashboard."""

    TITLE = "torus"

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
                yield Static("BACKLOG", classes="panel-title")
                yield BacklogPanel(id="backlog")
        yield Static(id="statusbar")

    def on_mount(self) -> None:
        self.stylesheet.add_source(theme_css(self.cfg.accent), read_from=("theme", "generated"))
        self._load_data()
        self._render_agents()
        self._render_header()
        self._render_statusbar()
        self.set_interval(2.0, self._refresh_agents)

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

    def _build_session_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for s in self.agent_sessions:
            if s.project_path:
                counts[s.project_path] = counts.get(s.project_path, 0) + 1
        return counts

    def _render_agents(self) -> None:
        self.query_one("#agents", AgentsPanel).render_agents(self.agent_sessions)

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
            "[dim]tab:next panel  j/k:navigate  enter:attach  x:kill  q:quit[/dim]"
        )

    def launch_harness(
        self,
        project: Project,
        harness: str,
    ) -> bool:
        """Launch a harness in a new tmux window for the given project."""
        win_name = f"{project.name}:{harness}"
        return tmuxctl.new_window(
            session=self.cfg.tmux_session,
            name=win_name,
            cwd=str(project.path),
            command=harness,
        )


def main() -> None:
    TorusApp().run()


if __name__ == "__main__":
    main()
