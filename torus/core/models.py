"""Internal data structs — language-neutral contracts (spec §6.5)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class TodoStatus(Enum):
    PENDING = "pending"
    DONE = "done"
    CANCELLED = "cancelled"


@dataclass
class TodoItem:
    text: str
    status: TodoStatus
    created: str  # YYYY-MM-DD
    completed: str | None = None
    cancelled: str | None = None


@dataclass
class Project:
    name: str
    path: Path
    last_commit_msg: str | None = None
    last_commit_time: float | None = None  # epoch


@dataclass
class AgentSession:
    tmux_window_id: str
    window_name: str
    project_path: str | None = None
    harness_name: str | None = None
    started_at: float = 0.0  # epoch


@dataclass
class AppConfig:
    theme_name: str = "grayscale-neon"
    accent: str = "#8ab4f8"
    animation: int = 2  # 0=off 1=minimal 2=standard 3=full
    poll_focused_ms: int = 1000
    poll_unfocused_ms: int = 10000
    tmux_session: str = "main"
    tmux_hub_window: str = "hub"
    harnesses: list[str] = field(
        default_factory=lambda: ["claude", "hermes", "opencode", "gapcode", "freebuff"]
    )
    editor: str = "code"
    keybindings: dict[str, str] = field(default_factory=dict)
    scan_roots: list[str] = field(
        default_factory=lambda: ["~", "/mnt/c/Code/Sahpam"]
    )


@dataclass
class AppState:
    """Ephemeral UI state persisted to state.json."""

    focused_panel: str = "projects"
    selected_project: str | None = None
    scroll_offsets: dict[str, int] = field(default_factory=dict)
    saved_at: float = field(default_factory=time.time)
