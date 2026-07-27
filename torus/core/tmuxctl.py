"""Thin subprocess wrapper around tmux CLI (spec §4).

No libtmux dependency — just direct `tmux` calls. The format strings and
command grammar here are stable contracts for the Zig port.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from .models import AgentSession

_HARNESS_RE = re.compile(r"^(.+):([a-zA-Z0-9_-]+)$")


def _tmux(*args: str, timeout: int = 5) -> str | None:
    try:
        result = subprocess.run(
            ["tmux", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return result.stdout


def is_inside_tmux() -> bool:
    return "TMUX" in os.environ


def current_session_name() -> str | None:
    val = os.environ.get("TMUX")
    if not val:
        return None
    parts = val.split(",")
    return parts[1] if len(parts) >= 2 else None


def list_windows(session: str | None = None) -> list[dict[str, str]]:
    """List windows with id, name, active pane cwd, and activity timestamp."""
    args = ["list-windows", "-F",
            "#{window_id}|#{window_name}|#{pane_current_path}|#{window_activity}"]
    if session:
        args = ["-t", session] + args
    raw = _tmux(*args)
    if not raw:
        return []
    windows: list[dict[str, str]] = []
    for line in raw.strip().splitlines():
        parts = line.split("|", 3)
        if len(parts) == 4:
            windows.append({
                "id": parts[0],
                "name": parts[1],
                "path": parts[2],
                "activity": parts[3],
            })
    return windows


def new_window(
    session: str,
    name: str,
    cwd: str | Path,
    command: str = "",
) -> bool:
    """Create a new tmux window in the given session."""
    args = ["new-window", "-d", "-n", name, "-c", str(cwd)]
    if command:
        args.append(command)
    result = _tmux(*args)
    return result is not None


def select_window(session: str, target: str) -> bool:
    """Switch to a specific window (by id or name) in the session."""
    result = _tmux("select-window", "-t", f"{session}:{target}")
    return result is not None


def kill_window(session: str, target: str) -> bool:
    """Kill a window by id or name."""
    result = _tmux("kill-window", "-t", f"{session}:{target}")
    return result is not None


def detect_agent_sessions(
    session: str | None = None,
    harnesses: list[str] | None = None,
) -> list[AgentSession]:
    """Find tmux windows whose name matches the <project>:<harness> pattern.

    Only windows matching one of the known harness names are included.
    If session is None, uses the current tmux session.
    """
    if harnesses is None:
        harnesses = ["claude", "hermes", "opencode", "gapcode", "freebuff"]
    session = session or current_session_name()
    windows = list_windows(session)
    if not windows:
        return []

    agents: list[AgentSession] = []
    for w in windows:
        m = _HARNESS_RE.match(w["name"])
        if not m:
            continue
        project_name = m.group(1)
        harness_name = m.group(2)
        if harness_name.lower() not in harnesses:
            continue
        started_at = 0.0
        if w["activity"].isdigit():
            started_at = float(w["activity"])
        agents.append(AgentSession(
            tmux_window_id=w["id"],
            window_name=w["name"],
            project_path=w["path"],
            harness_name=harness_name,
            started_at=started_at,
        ))
    return agents
