"""Scratch notes panel (spec §3.5).

Displays tail of notes.md; n opens inline input to append
"- [HH:MM] text" to the file.
"""

from __future__ import annotations

from datetime import datetime

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Input, Static
from rich.markup import escape

from ...core import config as config_core
from ..theme import icon, panel_heading

_MAX_LINES = 6


class NotesPanel(Widget, can_focus=True):
    """Notes scratchpad backed by notes.md."""

    def compose(self) -> ComposeResult:
        yield Static(id="notes-title", classes="panel-title")
        yield Static(id="notes-content")
        self._input = Input(id="notes-input", placeholder="Add note…")
        yield self._input

    def on_mount(self) -> None:
        self._input.display = False
        self._refresh()

    def _refresh(self) -> None:
        path = config_core.NOTES_FILE
        lines = path.read_text().splitlines() if path.exists() else []
        tail = lines[-_MAX_LINES:] if len(lines) > _MAX_LINES else lines
        content = (
            "\n".join(escape(line) for line in tail)
            if tail
            else f"  [dim]{icon('inactive')} no notes yet — press N to add[/]"
        )
        title_w = self.query_one("#notes-title", Static)
        title_w.update(panel_heading("NOTES", "inactive", f"{len(lines)} lines"))
        self.query_one("#notes-content", Static).update(content)

    def on_key(self, event) -> None:
        if event.key == "n":
            self._input.display = True
            self._input.focus()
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
            now = datetime.now().strftime("%H:%M")
            line = f"- [{now}] {text}\n"
            path = config_core.NOTES_FILE
            with path.open("a") as f:
                f.write(line)
            self._refresh()
        self._input.value = ""
        self._input.display = False
        self.focus()
