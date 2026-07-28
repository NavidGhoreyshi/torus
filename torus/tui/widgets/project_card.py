"""Project card widget (spec §3.1) — name, path, last commit, running state."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.message import Message
from textual.widgets import Static

from ...core.models import Project
from ...core.projects import relative_time


class ProjectCard(Vertical, can_focus=True):
    """One project: name, path, last commit, relative time, running state."""

    class ActionRequested(Message):
        """Bubbled when the user presses Enter on a focused card."""

        def __init__(self, card: ProjectCard) -> None:
            super().__init__()
            self.card = card

    DEFAULT_CSS = ""

    def __init__(self, project: Project, **kwargs) -> None:
        super().__init__(**kwargs)
        self.project = project
        self._session_count = 0

    def compose(self) -> ComposeResult:
        p = self.project
        yield Static(p.name, classes="name")
        yield Static(str(p.path), classes="commit")
        commit = p.last_commit_msg or "not a git repo"
        yield Static(f'"{_truncate(commit, 40)}"', classes="commit")
        self._time_w = Static(relative_time(p.last_commit_time), classes="time")
        yield self._time_w
        self._running_w = Static("", classes="running")
        yield self._running_w

    def update_sessions(self, count: int) -> None:
        self._session_count = count
        if count > 0:
            self._running_w.update(f"● {count} session{'s' if count != 1 else ''}")
        else:
            self._running_w.update("")

    def on_mount(self) -> None:
        self._time_w.update(relative_time(self.project.last_commit_time))

    def on_key(self, event) -> None:
        if event.key == "enter":
            self.post_message(self.ActionRequested(self))
            event.stop()
        elif event.key == "escape":
            # Let focus move away naturally; handled by screen
            pass


def _truncate(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"
