"""Port map widget (spec §3.4).

Shows localhost LISTEN ports with owning process name
and matching project name when available.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.widgets import Static

from ...core.sysinfo import listening_ports, resolve_project_name
from ...core import config as config_core
from ...core import projects as projects_core
from pathlib import Path

_MAX_SHOWN = 6
_POLL_INTERVAL = 10.0


class PortMapWidget(Static):
    """Localhost port → process + project mapping."""

    DEFAULT_CSS = ""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._entries: list[str] = []
        self._poll_interval = _POLL_INTERVAL

    def compose(self) -> ComposeResult:
        self._update_content()
        yield Static(self._format_content(), id="port-content")

    def on_mount(self) -> None:
        self._poll()
        self.set_interval(self._poll_interval, self._poll)

    def _poll(self) -> None:
        self._update_content()
        self.query_one("#port-content", Static).update(self._format_content())

    def _update_content(self) -> None:
        ports = listening_ports()
        project_paths = self._resolve_project_paths()
        self._entries = []
        for p in ports[:_MAX_SHOWN]:
            proj = resolve_project_name(p, project_paths)
            label = proj or p.process_name or "unknown"
            self._entries.append(f"  :{p.port}  {label}")

    def _resolve_project_paths(self) -> set:
        roots = [Path(r).expanduser() for r in config_core.AppConfig().scan_roots]
        projects = projects_core.detect_projects(roots=roots)
        return {p.path for p in projects}

    def _format_content(self) -> str:
        if not self._entries:
            return ""
        return "\n".join(self._entries)
