"""Port map widget (spec §3.4).

Premium command-center style: project-resolved ports get
colored labels, unknown processes stay dimmed.
"""

from __future__ import annotations

from pathlib import Path

from textual.app import ComposeResult
from textual.widgets import Static
from rich.markup import escape

from ...core import config as config_core
from ...core import projects as projects_core
from ...core.sysinfo import listening_ports, resolve_project_name
from ..theme import icon, panel_heading

_MAX_SHOWN = 6


class PortMapWidget(Static):
    """Localhost port → process + project mapping."""

    DEFAULT_CSS = ""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._entries: list[str] = []

    def compose(self) -> ComposeResult:
        self._update_content()
        yield Static(panel_heading("PORTS", "system", "localhost"), classes="widget-title")
        yield Static(self._format_content(), id="port-content")

    def on_mount(self) -> None:
        self._poll()

    def _poll(self) -> None:
        self._update_content()
        self.query_one("#port-content", Static).update(self._format_content())

    def _update_content(self) -> None:
        ports = listening_ports()
        project_paths = self._resolve_project_paths()
        self._entries = []
        for p in ports[:_MAX_SHOWN]:
            proj = resolve_project_name(p, project_paths)
            if proj:
                label = f"[cyan]{escape(proj)}[/cyan] ({escape(p.process_name)})"
            elif p.process_name:
                label = f"[dim]{escape(p.process_name)}[/dim]"
            else:
                label = "[dim]unknown[/dim]"
            self._entries.append(f"  :{p.port:5d}  {label}")

    def _resolve_project_paths(self) -> set:
        roots = [Path(r).expanduser() for r in config_core.AppConfig().scan_roots]
        projects = projects_core.detect_projects(roots=roots)
        return {p.path for p in projects}

    def _format_content(self) -> str:
        if not self._entries:
            return f"  [dim]{icon('idle')} no listening ports[/]"
        return "\n".join(self._entries)
