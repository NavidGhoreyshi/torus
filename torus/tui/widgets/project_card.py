"""Compact project tile — identity, git context, and live activity at a glance."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.widgets import Button, Static
from rich.markup import escape

from ...core.models import Project
from ...core.projects import relative_time
from ..theme import icon


class ProjectCard(Vertical, can_focus=True):
    """A dense, keyboard-friendly project tile."""

    class ActionRequested(Message):
        """Bubbled when the user presses Enter on a focused card."""

        def __init__(self, card: ProjectCard) -> None:
            super().__init__()
            self.card = card

    class UnpinRequested(Message):
        """Bubbled when the user removes a project from the dashboard."""

        def __init__(self, card: ProjectCard) -> None:
            super().__init__()
            self.card = card

    def __init__(self, project: Project, **kwargs) -> None:
        super().__init__(**kwargs)
        self.project = project
        self._session_count = 0

    def compose(self) -> ComposeResult:
        p = self.project
        with Horizontal(classes="card-heading"):
            yield Static(f"{icon('project')} {escape(p.name)}", classes="name")
            yield Button("UNPIN", classes="pin-button", variant="default")

        branch = f"{icon('branch')} {p.git_branch}" if p.git_branch else "not a git repo"
        meta = f"{branch}  ·  {self._short_path(p.path)}"
        yield Static(escape(meta), classes="meta")

        self._detail_w = Static("", classes="detail")
        yield self._detail_w

    def _short_path(self, path) -> str:
        text = str(path)
        return text if len(text) <= 34 else f"…{text[-32:]}"

    def _render_detail(self) -> None:
        commit = self.project.last_commit_msg
        if commit:
            commit_text = _truncate(commit, 34)
            detail = f'"{commit_text}"  ·  {relative_time(self.project.last_commit_time)}'
        else:
            detail = f"{icon('inactive')} no commits"
        if self._session_count:
            detail += f"  ·  {icon('active')} {self._session_count} running"
        else:
            detail += f"  ·  {icon('idle')} idle"
        self._detail_w.update(escape(detail))

    def update_sessions(self, count: int) -> None:
        self._session_count = count
        if count:
            self.add_class("running-card")
        else:
            self.remove_class("running-card")
        self._render_detail()

    def on_mount(self) -> None:
        self._render_detail()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.has_class("pin-button"):
            self.post_message(self.UnpinRequested(self))
            event.stop()

    def on_key(self, event) -> None:
        if event.key in ("u", "delete"):
            self.post_message(self.UnpinRequested(self))
            event.stop()
        elif event.key == "enter":
            self.post_message(self.ActionRequested(self))
            event.stop()


def _truncate(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"
