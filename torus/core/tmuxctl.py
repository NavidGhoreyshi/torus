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
_LAST_TMUX_ERROR = ""


def _tmux(*args: str, timeout: int = 5) -> str | None:
    global _LAST_TMUX_ERROR
    try:
        result = subprocess.run(
            ["tmux", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except OSError as exc:
        _LAST_TMUX_ERROR = str(exc)
        return None
    except subprocess.TimeoutExpired:
        _LAST_TMUX_ERROR = "tmux command timed out"
        return None
    if result.returncode != 0:
        _LAST_TMUX_ERROR = (result.stderr or "tmux command failed").strip()
        return None
    _LAST_TMUX_ERROR = ""
    return result.stdout


def last_tmux_error() -> str:
    """Return the stderr from the most recent failed tmux command."""
    return _LAST_TMUX_ERROR


def is_inside_tmux() -> bool:
    return bool(os.environ.get("TMUX"))


def current_session_name() -> str | None:
    val = os.environ.get("TMUX")
    if not val:
        return None
    parts = val.split(",")
    return parts[1] if len(parts) >= 2 else None


def attached_session_name() -> str | None:
    """Return the session visible to the current tmux client, if any."""
    result = _tmux("display-message", "-p", "#{session_name}")
    if result and result.strip():
        return result.strip()
    clients = _tmux("list-clients", "-F", "#{session_name}")
    if clients:
        return clients.splitlines()[0].strip() or None
    return None


def resolve_session(configured: str) -> str:
    """Use the session Torus is attached to, falling back to configuration."""
    # Inside tmux, the current client is the user's visible workspace. Prefer
    # it even when an unrelated session named ``main`` also exists.
    attached = attached_session_name()
    if attached:
        return attached
    if _tmux("has-session", "-t", configured) is not None:
        return configured
    return configured


def current_window_name() -> str | None:
    """Return the name of the currently active tmux window (focused)."""
    result = _tmux("display-message", "-p", "#{window_name}")
    return result.strip() if result else None


def is_hub_focused(session: str, hub_window: str) -> bool:
    """Return True if the hub window has tmux focus right now."""
    current = current_window_name()
    return current == hub_window if current else False


def list_windows(session: str | None = None) -> list[dict[str, str]]:
    """List windows with identity, index, name, cwd, activity, and active state."""
    args = [
        "list-windows",
        "-F",
        "#{window_id}|#{window_index}|#{window_name}|#{pane_current_path}|#{window_activity}|#{window_active}",
    ]
    if session:
        args[1:1] = ["-t", session]
    raw = _tmux(*args)
    if not raw:
        return []
    windows: list[dict[str, str]] = []
    for line in raw.strip().splitlines():
        parts = line.split("|", 5)
        if len(parts) == 6:
            windows.append({
                "id": parts[0],
                "index": parts[1],
                "name": parts[2],
                "path": parts[3],
                "activity": parts[4],
                "active": parts[5],
            })
    return windows


def new_window(
    session: str,
    name: str,
    cwd: str | Path,
    command: str = "",
) -> bool:
    """Create and focus a new tmux window in the given session.

    Prefer the configured session, but fall back to the session attached to
    the current client when the default (usually ``main``) does not exist.
    This is important for development/test tmux sessions and for users who
    started Torus manually instead of through the documented autostart setup.
    """
    target = resolve_session(session)

    def run(target_session: str) -> bool:
        args = [
            "new-window", "-d", "-t", f"{target_session}:",
            "-n", name, "-c", str(cwd),
        ]
        if command:
            args.append(command)
        return _tmux(*args) is not None

    if run(target):
        return True

    attached_session = attached_session_name()
    if attached_session and attached_session != target:
        return run(attached_session)
    return False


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
    if session is None:
        session = resolve_session("main")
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
