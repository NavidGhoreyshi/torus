"""Interactive tmux window switcher for the Torus command deck."""

from __future__ import annotations

from pathlib import Path

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import OptionList, Static
from textual.widgets.option_list import Option

from ...core.tmuxctl import resolve_session, select_window
from ..theme import icon, panel_heading


class TmuxWindowsPanel(Widget, can_focus=True):
    """Show every window in the active tmux session and switch on selection."""

    def __init__(self, tmux_session: str = "main", **kwargs) -> None:
        super().__init__(**kwargs)
        self.tmux_session = tmux_session
        self.windows: list[dict[str, str]] = []

    def compose(self) -> ComposeResult:
        yield Static(id="tmux-windows-title", classes="panel-title")
        yield OptionList(id="tmux-windows-list")

    def on_mount(self) -> None:
        self.query_one("#tmux-windows-list", OptionList).focus()

    def render_windows(
        self,
        windows: list[dict[str, str]],
        tmux_session: str,
    ) -> None:
        """Replace the list while preserving the current selection where possible."""
        self.windows = windows
        self.tmux_session = tmux_session
        title = panel_heading("WINDOWS", "system", f"{len(windows)} tabs")
        self.query_one("#tmux-windows-title", Static).update(title)

        options = self.query_one("#tmux-windows-list", OptionList)
        selected = options.highlighted_option
        selected_id = selected.id if selected else None
        options.clear_options()
        if not windows:
            options.add_option(Option(f"  {icon('inactive')} no tmux windows", disabled=True))
            return

        restored_index = 0
        for index, window in enumerate(windows):
            window_id = window["id"]
            if window_id == selected_id:
                restored_index = index
            marker = icon("selected") if window.get("active") == "1" else " "
            name = window.get("name", "window")
            path = _short_path(window.get("path", ""))
            label = f"{marker} {window.get('index', '?')}  {name}"
            if path:
                label += f"  [dim]{path}[/dim]"
            options.add_option(Option(label, id=window_id))
        options.highlighted = restored_index

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        """Switch the attached tmux client to the selected window."""
        target = event.option.id
        if target:
            select_window(resolve_session(self.tmux_session), target)


def _short_path(raw_path: str) -> str:
    path = str(Path(raw_path))
    return path if len(path) <= 28 else f"…{path[-27:]}"
