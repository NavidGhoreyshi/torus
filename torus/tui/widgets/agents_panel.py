"""Agents panel (spec §3.2) — live list of running harness sessions.

Premium command-center style: harness-type coloring, recency
indicators, activity pulse markers, and semantic state colors.
"""

from __future__ import annotations

import time

from rich.text import Text
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

from ...core.models import AgentSession
from ...core.tmuxctl import kill_window, resolve_session, select_window
from ..theme import icon, panel_heading


# ── harness → color map ───────────────────────
_HARNESS_COLORS = {
    "claude": "#fbbf24",   # amber/gold
    "hermes": "#a78bfa",   # violet
    "opencode": "#60c8ff", # cyan
    "gapcode": "#34d399",  # green
    "freebuff": "#f87171", # rose/red
}
_HARNESS_FALLBACK = "#6b7280"


def _harness_color(name: str | None) -> str:
    """Rich color name for a harness type."""
    if not name:
        return "dim"
    return _HARNESS_COLORS.get(name.lower(), _HARNESS_FALLBACK)


def _format_age(epoch: float) -> str:
    if epoch <= 0:
        return ""
    delta = max(0, int(time.time() - epoch))
    if delta < 60:
        return f"{delta}s"
    if delta < 3600:
        return f"{delta // 60}m"
    if delta < 86400:
        h = delta // 3600
        m = delta % 3600 // 60
        return f"{h}h {m:02d}m"
    d = delta // 86400
    h = delta % 86400 // 3600
    if h:
        return f"{d}d {h}h"
    return f"{d}d"


def _recency_style(epoch: float) -> str:
    """Return a Rich style string based on how recently the agent started."""
    if epoch <= 0:
        return "dim"
    delta = max(0, int(time.time() - epoch))
    if delta < 300:       # < 5 min → green (just started)
        return "bold green"
    if delta < 3600:      # < 1 hr → cyan (recent)
        return "cyan"
    if delta < 14400:     # < 4 hr → default (active)
        return ""
    return "dim"          # older → subdued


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
            title_w.update(panel_heading("AGENTS", "agent", "quiet"))
            list_w.update("  [dim]○ no active sessions[/]")
            return

        # ── title: AGENTS  total_time ──────────
        total_age = sum(
            max(0, time.time() - s.started_at) for s in self.sessions
            if s.started_at > 0
        )
        detail = "live"
        if total_age > 0:
            h, r = divmod(int(total_age), 3600)
            m = r // 60
            detail = f"{h}h {m:02d}m total"
        title_w.update(panel_heading("AGENTS", "agent", detail))

        # ── session list ────────────────────────
        out = Text()
        for i, s in enumerate(self.sessions):
            is_sel = i == self._selected_index
            harness_color = _harness_color(s.harness_name)
            recency = _recency_style(s.started_at)
            age = _format_age(s.started_at)

            # Selection marker
            prefix = f"{icon('selected')} " if is_sel else "  "
            # One compact activity marker keeps the list alive without blinking.
            if s.started_at > 0 and (time.time() - s.started_at) < 3600:
                out.append(prefix + icon("active") + " ", style=f"bold {harness_color}")
            else:
                out.append(prefix + icon("idle") + " ", style="dim")

            # Build line with semantic coloring
            out.append(f"{s.window_name}", style=f"{harness_color}" if not is_sel else f"bold {harness_color}")
            if age:
                out.append(f"  {age}", style=recency)
            out.append("\n")

        list_w.update(out)

    def on_key(self, event) -> None:
        if not self.sessions:
            return
        if event.key in ("down", "j"):
            self._selected_index = min(self._selected_index + 1, len(self.sessions) - 1)
            self._update_content()
        elif event.key in ("up", "k"):
            self._selected_index = max(self._selected_index - 1, 0)
            self._update_content()
        elif event.key == "enter":
            s = self.sessions[self._selected_index]
            select_window(resolve_session(self.tmux_session), s.tmux_window_id)
        elif event.key == "x":
            s = self.sessions[self._selected_index]
            kill_window(resolve_session(self.tmux_session), s.tmux_window_id)
        else:
            return
        event.stop()
