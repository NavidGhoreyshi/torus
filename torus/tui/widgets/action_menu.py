"""Generic modal action menu and per-project action menu (spec §3.1).

When a project card is focused and Enter pressed, an action menu appears
with: Jump to session, Launch harness (sub-menu), Open in VS Code,
New shell window.
"""

from __future__ import annotations

from typing import Callable

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import ListItem, ListView, Static


class ActionMenu(ModalScreen[None]):
    """Generic modal menu. Pushes itself; caller pops when done."""

    def __init__(
        self,
        title: str,
        items: list[tuple[str, Callable[[], None]]],
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.menu_title = title
        self.items = items

    def compose(self) -> ComposeResult:
        with Vertical(id="menu-container"):
            yield Static(self.menu_title, id="menu-title")
            list_items = [ListItem(Static(label)) for label, _ in self.items]
            yield ListView(*list_items, id="menu-list")

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        idx = self.query_one("#menu-list", ListView).index
        if idx is not None and 0 <= idx < len(self.items):
            _label, cb = self.items[idx]
            self.dismiss()
            cb()

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.dismiss()
            event.stop()

    def on_mount(self) -> None:
        self.query_one("#menu-list", ListView).focus()
