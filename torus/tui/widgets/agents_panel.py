"""Agents panel (spec §3.2) — live list of running harness sessions.

Polled from tmux. Enter attaches, `x` kills with confirm.
"""

from __future__ import annotations

import os
import time

from rich.text import Text
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

from ...core.models import AgentSession
from ...core.tmuxctl import kill_window, select_window


def _format_age(epoch: float) -> str:
    if epoch <= 0:
        return ""
    delta = max(0, int(time.time() - epoch))
    if delta < 60:
        return f"{delta}s"
    if delta < 3600:
        return f"{delta // 60}m"
    if delta < 86400:
        return f"{delta // 3600}h {delta % 3600 // 60}m"
    return f"{delta // 86400}d"


class AgentsPanel(Widget, can_focus=True):
    """Shows running harness agent sessions detected via tmux."""

    def __init__(self, tmux_session: str = "main", **kwargs) -> None:
        super().__init__(**kwargs)
        self.sessions: list[AgentSession] = []
        self._selected_index: int = 0
        self.tmux_session = tmux_session

    def compose(self) -> ComposeResult:
        yield Static(id="agents-title", classes="panel-title")
        yield Static(id="agents-list")

    def render_agents(self, sessions: list[AgentSession]) -> None:
        self.sessions = sessions
        if self._selected_index >= len(sessions):
            self._selected_index = max(0, len(sessions) - 1)
        self._update_content()

    def _update_content(self) -> None:
        title_w = self.query_one("#agents-title", Static)
        list_w = self.query_one("#agents-list", Static)

        if not self.sessions:
            title_w.update("AGENTS")
            list_w.update("")
            return

        total_age = sum(
            max(0, time.time() - s.started_at)
            for s in self.sessions if s.started_at > 0
        )

        title = "AGENTS"
        if total_age > 0:
            h, r = divmod(int(total_age), 3600)
            m = r // 60
            title += f"  {h}h {m:02d}m"

        title_w.update(title)

        out = Text()
        for i, s in enumerate(self.sessions):
            prefix = "▸ " if i == self._selected_index else "  "
            style = "bold" if i == self._selected_index else ""
            age = _format_age(s.started_at)
            line = f"{prefix}{s.window_name}"
            if age:
                line += f"  {age}"
            out.append(line + "\n", style=style)

        list_w.update(out)

    def on_key(self, event) -> None:
        if not self.sessions:
            return
        if event.key == "down" or event.key == "j":
            self._selected_index = min(self._selected_index + 1, len(self.sessions) - 1)
            self._update_content()
        elif event.key == "up" or event.key == "k":
            self._selected_index = max(self._selected_index - 1, 0)
            self._update_content()
        elif event.key == "enter":
            s = self.sessions[self._selected_index]
            select_window(self.tmux_session, s.tmux_window_id)
        elif event.key == "x":
            s = self.sessions[self._selected_index]
            kill_window(self.tmux_session, s.tmux_window_id)
        else:
            return
        event.stop()
