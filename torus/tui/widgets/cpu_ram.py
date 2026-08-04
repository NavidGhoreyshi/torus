"""CPU & RAM sparkline widget (spec §3.4).

Premium command-center style: sparkline history with
semantically colored labels and richer data presentation.
"""

from __future__ import annotations

from collections import deque

from rich.text import Text
from textual.app import ComposeResult
from textual.widgets import Static, Sparkline

from ...core.sysinfo import cpu_percent, ram_info
from ..theme import panel_heading

_MAX_HISTORY = 20


class CpuRamWidget(Static):
    """CPU bar + RAM bar with sparkline history."""

    DEFAULT_CSS = ""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._cpu_history: deque[float] = deque(
            [0.0] * _MAX_HISTORY, maxlen=_MAX_HISTORY
        )
        self._ram_history: deque[float] = deque(
            [0.0] * _MAX_HISTORY, maxlen=_MAX_HISTORY
        )

    def compose(self) -> ComposeResult:
        yield Static(panel_heading("SYSTEM", "system", "live"), classes="widget-title")
        yield Static("", id="cpu-label")
        yield Sparkline(id="cpu-sparkline")
        yield Static("", id="ram-label")
        yield Sparkline(id="ram-sparkline")

    def on_mount(self) -> None:
        self._poll()

    def _poll(self) -> None:
        cpu = cpu_percent()
        ram_pct, ram_used, ram_total = ram_info()

        self._cpu_history.append(cpu)
        self._ram_history.append(ram_pct)

        # CPU label — color by load
        cpu_style = "green" if cpu < 50 else ("yellow" if cpu < 80 else "red")
        cpu_out = Text()
        cpu_out.append("  CPU ", style="dim")
        cpu_out.append(f"{cpu:5.1f}%", style=f"bold {cpu_style}")
        self.query_one("#cpu-label", Static).update(cpu_out)

        cpu_spark = self.query_one("#cpu-sparkline", Sparkline)
        cpu_spark.data = list(self._cpu_history)

        # RAM label
        ram_style = "green" if ram_pct < 60 else ("yellow" if ram_pct < 85 else "red")
        ram_out = Text()
        ram_out.append("  RAM ", style="dim")
        ram_out.append(f"{ram_pct:5.1f}%", style=f"bold {ram_style}")
        ram_out.append(
            f"  {ram_used:.1f}/{ram_total:.1f}GB", style="dim"
        )
        self.query_one("#ram-label", Static).update(ram_out)

        ram_spark = self.query_one("#ram-sparkline", Sparkline)
        ram_spark.data = list(self._ram_history)
