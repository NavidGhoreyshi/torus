"""Backlog panel (spec §3.3 — Slice 1: read-only rendering)."""

from __future__ import annotations

from rich.text import Text
from textual.widgets import Static

from ...core.backlog import BacklogFile
from ...core.models import TodoStatus

_MAX_SHOWN = 8


class BacklogPanel(Static):
    def render_backlog(self, bf: BacklogFile) -> None:
        pending = [i for i in bf.items if i.status is TodoStatus.PENDING]
        finished = [i for i in bf.items if i.status is not TodoStatus.PENDING]

        out = Text()
        shown = 0
        for item in pending:
            if shown >= _MAX_SHOWN:
                remaining = len(pending) - shown
                out.append(f"  … {remaining} more\n", style="dim italic")
                break
            out.append("☐ ", style="bold")
            out.append(f"{item.text}\n")
            shown += 1
        for item in finished[-3:]:  # tail of completed/cancelled, dimmed
            style = "dim strike" if item.status is TodoStatus.DONE else "dim strike italic"
            mark = "☑" if item.status is TodoStatus.DONE else "☒"
            out.append(f"{mark} {item.text}\n", style=style)
        if not bf.items:
            out.append("  (empty — backlog.md has no items)", style="dim italic")
        self.update(out)
