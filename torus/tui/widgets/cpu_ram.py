"""CPU & RAM sparkline widget (spec §3.4).

Self-refreshing bar chart using Textual Sparkline.
Polls psutil; throttled by the app's set_interval.
"""

from __future__ import annotations

from collections import deque
from typing import Optional

from textual.app import ComposeResult
from textual.widgets import Static
from textual.widgets import Sparkline

from ...core.sysinfo import cpu_percent, ram_info

_MAX_HISTORY = 20
_POLL_INTERVAL = 1.0


class CpuRamWidget(Static):
    """CPU bar + RAM bar with sparkline history."""

    DEFAULT_CSS = ""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._cpu_history: deque[float] = deque([0.0] * _MAX_HISTORY, maxlen=_MAX_HISTORY)
        self._ram_history: deque[float] = deque([0.0] * _MAX_HISTORY, maxlen=_MAX_HISTORY)
        self._poll_interval = _POLL_INTERVAL

    def compose(self) -> ComposeResult:
        yield Static("", id="cpu-label")
        yield Sparkline(id="cpu-sparkline")
        yield Static("", id="ram-label")
        yield Sparkline(id="ram-sparkline")

    def on_mount(self) -> None:
        self._poll()
        self.set_interval(self._poll_interval, self._poll)

    def _poll(self) -> None:
        cpu = cpu_percent()
        ram_pct, ram_used, ram_total = ram_info()

        self._cpu_history.append(cpu)
        self._ram_history.append(ram_pct)

        cpu_hist = list(self._cpu_history)
        ram_hist = list(self._ram_history)

        cpu_label = self.query_one("#cpu-label", Static)
        cpu_label.update(f"CPU {cpu:5.1f}%")

        cpu_spark = self.query_one("#cpu-sparkline", Sparkline)
        cpu_spark.data = cpu_hist

        ram_label = self.query_one("#ram-label", Static)
        ram_label.update(f"RAM {ram_pct:5.1f}%  {ram_used:.1f}/{ram_total:.1f}GB")

        ram_spark = self.query_one("#ram-sparkline", Sparkline)
        ram_spark.data = ram_hist

    def _get_poll_interval(self) -> float:
        return self._poll_interval
