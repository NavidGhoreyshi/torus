"""Docker containers widget (spec §3.4).

Shows `docker ps` output. Hidden gracefully if Docker
is unavailable or the socket is missing.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.widgets import Static

from ...core.sysinfo import docker_ps

_MAX_SHOWN = 6
_POLL_INTERVAL = 15.0


class DockerWidget(Static, can_focus=False):
    """Running Docker containers, rendered as a text table."""

    DEFAULT_CSS = ""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._lines: list[str] = []
        self._available = False
        self._poll_interval = _POLL_INTERVAL

    def compose(self) -> ComposeResult:
        yield Static("", id="docker-content")

    def on_mount(self) -> None:
        self._poll()
        self.set_interval(self._poll_interval, self._poll)

    def _poll(self) -> None:
        containers = docker_ps()
        if containers is None:
            self._available = False
            return
        self._available = True
        self._lines = []
        for c in containers[:_MAX_SHOWN]:
            status_short = c.status.split(",")[-1].strip() if "," in c.status else c.status
            self._lines.append(f"  {c.name[:20]}  {c.image[:20]}  {status_short}")
        self._update()

    def _update(self) -> None:
        content = self.query_one("#docker-content", Static)
        if not self._available:
            content.update("")
            return
        if not self._lines:
            content.update("  (no containers)")
        else:
            content.update("\n".join(self._lines))
