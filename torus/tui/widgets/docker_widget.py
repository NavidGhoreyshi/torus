"""Docker containers widget (spec §3.4).

Premium command-center style: status-based color coding
for container states (up=green, exited=red, paused=amber).
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.widgets import Static
from rich.markup import escape

from ...core.sysinfo import docker_ps
from ..theme import icon, panel_heading

_MAX_SHOWN = 6


def _status_style(status: str) -> str:
    """Return a Rich style for a Docker status string."""
    s = status.lower()
    if "up" in s:
        return "green"
    if "exit" in s or "dead" in s:
        return "red"
    if "paus" in s:
        return "yellow"
    return "dim"


class DockerWidget(Static):
    """Running Docker containers, rendered as a colored text table."""

    DEFAULT_CSS = ""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._lines: list[str] = []
        self._available = False

    def compose(self) -> ComposeResult:
        yield Static(panel_heading("DOCKER", "inactive", "containers"), classes="widget-title")
        yield Static("", id="docker-content")

    def on_mount(self) -> None:
        self._poll()

    def _poll(self) -> None:
        containers = docker_ps()
        if containers is None:
            self._available = False
            return
        self._available = True
        self._lines = []
        for c in containers[:_MAX_SHOWN]:
            status_short = (
                c.status.split(",")[-1].strip()
                if "," in c.status
                else c.status
            )
            sty = _status_style(c.status)
            self._lines.append(
                f"  {escape(c.name[:18])}  [{sty}]{escape(c.image[:18])}  {escape(status_short)}[/]"
            )
        self._update()

    def _update(self) -> None:
        content = self.query_one("#docker-content", Static)
        if not self._available:
            content.update(f"  [dim]{icon('idle')} docker unavailable[/]")
            return
        if not self._lines:
            content.update(f"  [dim]{icon('idle')} no containers[/]")
        else:
            content.update("\n".join(self._lines))
