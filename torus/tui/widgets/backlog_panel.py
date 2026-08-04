"""Backlog panel (spec §3.3) — read/toggle/add/cancel/edit todos.

Premium command-center style: semantic coloring for task states —
pending items get stronger contrast, completed are subdued green,
cancelled are dimmed red, and the selected item is highlighted.
"""

from __future__ import annotations

import os
import subprocess

from rich.text import Text
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Input, Static

from ...core import backlog as backlog_core
from ...core import config as config_core
from ...core.models import TodoStatus
from ..theme import icon, panel_heading

_MAX_SHOWN = 8


class BacklogPanel(Widget, can_focus=True):
    """Backlog todo list with inline editing."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._selected_index: int = 0
        self._bf: backlog_core.BacklogFile | None = None

    def compose(self) -> ComposeResult:
        yield Static(id="backlog-title", classes="panel-title")
        yield Static(id="backlog-content")
        self._input = Input(id="backlog-input", placeholder="Add todo…")
        yield self._input

    def on_mount(self) -> None:
        self._input.display = False

    def render_backlog(self, bf: backlog_core.BacklogFile) -> None:
        self._bf = bf
        if self._selected_index >= len(self._pending_items()):
            self._selected_index = max(0, len(self._pending_items()) - 1)
        self._update_content()

    def _pending_items(self):
        return [
            i for i in (self._bf.items if self._bf else [])
            if i.status is TodoStatus.PENDING
        ]

    def _update_content(self) -> None:
        if not self._bf:
            return
        bf = self._bf
        title_w = self.query_one("#backlog-title", Static)
        cnt = len(self._pending_items())
        title_w.update(
            panel_heading("BACKLOG", "project", f"{cnt} open" if cnt else "clear")
        )
        out = Text()
        pending = self._pending_items()
        finished = [i for i in bf.items if i.status is not TodoStatus.PENDING]
        shown = 0
        for idx, item in enumerate(pending):
            if shown >= _MAX_SHOWN:
                remaining = len(pending) - shown
                out.append(
                    f"  … {remaining} more\n",
                    style="dim italic",
                )
                break
            is_sel = idx == self._selected_index
            prefix = f"{icon('selected')} " if is_sel else "  "
            style = "bold" if is_sel else ""

            out.append(prefix, style=style)
            out.append("[ ] ", style="bold yellow")
            out.append(f"{item.text}\n")
            shown += 1

        # Completed / cancelled at the bottom
        for item in finished[-3:]:
            if item.status is TodoStatus.DONE:
                out.append(f"  {icon('success')} {item.text}\n", style="dim green")
            else:
                out.append(f"  {icon('error')} {item.text}\n", style="dim red italic")

        if not bf.items:
            out.append(f"  {icon('inactive')} empty — press A to add", style="dim")
        self.query_one("#backlog-content", Static).update(out)

    def _save_and_refresh(self) -> None:
        backlog_core.save(config_core.BACKLOG_FILE, self._bf)
        self._update_content()

    def on_key(self, event) -> None:
        if not self._bf:
            return
        if event.key in ("down", "j"):
            pending = self._pending_items()
            if pending:
                self._selected_index = min(
                    self._selected_index + 1, len(pending) - 1
                )
                self._update_content()
            event.stop()
        elif event.key in ("up", "k"):
            if self._selected_index > 0:
                self._selected_index -= 1
                self._update_content()
            event.stop()
        elif event.key == "space":
            pending = self._pending_items()
            if pending and self._selected_index < len(pending):
                actual = _actual_index(self._bf.items, pending[self._selected_index])
                backlog_core.toggle_item(self._bf, actual)
                self._save_and_refresh()
            event.stop()
        elif event.key == "c":
            pending = self._pending_items()
            if pending and self._selected_index < len(pending):
                actual = _actual_index(self._bf.items, pending[self._selected_index])
                backlog_core.cancel_item(self._bf, actual)
                self._save_and_refresh()
            event.stop()
        elif event.key == "a":
            self._input.display = True
            self._input.focus()
            event.stop()
        elif event.key == "e":
            self._open_in_editor()
            event.stop()
        elif event.key == "escape":
            if self._input.display:
                self._input.value = ""
                self._input.display = False
                self.focus()
                event.stop()

    def on_input_submitted(self, message: Input.Submitted) -> None:
        text = message.value.strip()
        if text:
            backlog_core.add_item(self._bf, text)
            self._save_and_refresh()
        self._input.value = ""
        self._input.display = False
        self.focus()

    def _open_in_editor(self) -> None:
        editor = os.environ.get("EDITOR", "code")
        path = str(config_core.BACKLOG_FILE)
        try:
            subprocess.Popen([editor, path])
        except OSError:
            pass


def _actual_index(items: list, target) -> int:
    for i, item in enumerate(items):
        if item is target:
            return i
    return 0
