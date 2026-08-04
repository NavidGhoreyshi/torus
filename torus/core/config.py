"""Config loading: YAML → dataclasses, with sane defaults and first-run seeding.

Layout (spec §6.1):
    ~/.config/torus/
        config.yaml
        projects.yaml
        backlog.md
        notes.md
    ~/.local/share/torus/
        state.json
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict
from pathlib import Path

import yaml

from .models import AppConfig, AppState, CustomWidgetSpec, Project

CONFIG_DIR = Path(os.environ.get("TORUS_CONFIG_DIR", Path.home() / ".config" / "torus"))
DATA_DIR = Path(os.environ.get("TORUS_DATA_DIR", Path.home() / ".local" / "share" / "torus"))

CONFIG_FILE = CONFIG_DIR / "config.yaml"
PROJECTS_FILE = CONFIG_DIR / "projects.yaml"
BACKLOG_FILE = CONFIG_DIR / "backlog.md"
NOTES_FILE = CONFIG_DIR / "notes.md"
STATE_FILE = DATA_DIR / "state.json"

_DEFAULT_BACKLOG = "## Backlog\n"
_DEFAULT_NOTES = "# Notes\n"
_DEFAULT_PROJECTS = "projects: []\n"
_DEFAULT_CONFIG = """\
theme:
  name: grayscale-neon
  accent: "#8ab4f8"
animation: 2
poll:
  focused_ms: 1000
  unfocused_ms: 10000
tmux:
  session: main
  hub_window: hub
harnesses: [claude, hermes, opencode, gapcode, freebuff]
editor: code
# New projects live in ~/; older Sahpam projects on the Windows side.
scan_roots: ["~", "/mnt/c/Code/Sahpam"]
custom_widgets:
  - title: "Deploys"
    command: "./scripts/deploys.sh"
    refresh: 60s
    height: 5
"""


def ensure_files() -> None:
    """Create config/data dirs and seed missing files with minimal defaults."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for path, default in (
        (CONFIG_FILE, _DEFAULT_CONFIG),
        (BACKLOG_FILE, _DEFAULT_BACKLOG),
        (NOTES_FILE, _DEFAULT_NOTES),
        (PROJECTS_FILE, _DEFAULT_PROJECTS),
    ):
        if not path.exists():
            path.write_text(default)


def _read_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open() as f:
        return yaml.safe_load(f) or {}


def _parse_seconds(raw: str | int) -> int:
    """Parse a duration string like '60s', '1m' or an int seconds."""
    if isinstance(raw, (int, float)):
        return int(raw)
    s = str(raw).strip()
    m = re.match(r"^(\d+)\s*([sm])$", s)
    if not m:
        try:
            return int(s)
        except ValueError:
            return 60
    val = int(m.group(1))
    unit = m.group(2)
    return val * 60 if unit == "m" else val


def load_config() -> AppConfig:
    raw = _read_yaml(CONFIG_FILE)
    theme = raw.get("theme", {})
    poll = raw.get("poll", {})
    tmux = raw.get("tmux", {})
    cw_raw = raw.get("custom_widgets", [])
    custom_widgets = [
        CustomWidgetSpec(
            title=w.get("title", "Custom"),
            command=w.get("command", ""),
            refresh=_parse_seconds(w.get("refresh", 60)),
            height=int(w.get("height", 5)),
        )
        for w in cw_raw if w.get("command")
    ]
    return AppConfig(
        theme_name=theme.get("name", "grayscale-neon"),
        accent=theme.get("accent", "#8ab4f8"),
        animation=int(raw.get("animation", 2)),
        poll_focused_ms=int(poll.get("focused_ms", 1000)),
        poll_unfocused_ms=int(poll.get("unfocused_ms", 10000)),
        tmux_session=tmux.get("session", "main"),
        tmux_hub_window=tmux.get("hub_window", "hub"),
        harnesses=list(raw.get("harnesses", AppConfig().harnesses)),
        editor=raw.get("editor", "code"),
        keybindings=dict(raw.get("keybindings", {})),
        scan_roots=list(raw.get("scan_roots", AppConfig().scan_roots)),
        ignore_paths=list(raw.get("ignore_paths", [])),
        custom_widgets=custom_widgets,
    )


def load_projects(
    scan_roots: list[str] | None = None,
    ignore_paths: list[str] | None = None,
) -> list[Project]:
    """Load pinned projects and detected projects, excluding ignored paths."""
    from . import projects as projects_core  # avoid circular import

    raw = _read_yaml(PROJECTS_FILE)
    pinned = []
    for entry in raw.get("projects", []):
        name = entry.get("name")
        path = entry.get("path")
        if not name or not path:
            continue
        pinned.append(Project(name=name, path=Path(path).expanduser()))
    roots = [Path(r).expanduser() for r in scan_roots] if scan_roots else None
    ignored = {_resolved_path(Path(p)) for p in (ignore_paths or [])}
    pinned = [p for p in pinned if _resolved_path(p.path) not in ignored]
    return projects_core.detect_projects(roots=roots, pinned=pinned, ignored=ignored)


def save_config(config: AppConfig) -> None:
    """Persist user-facing settings while preserving the YAML structure."""
    raw = _read_yaml(CONFIG_FILE)
    raw["animation"] = max(0, min(3, int(config.animation)))
    raw["ignore_paths"] = list(
        dict.fromkeys(str(_resolved_path(Path(path))) for path in config.ignore_paths)
    )
    if not raw["ignore_paths"]:
        raw.pop("ignore_paths", None)
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(yaml.safe_dump(raw, sort_keys=False))


def _resolved_path(path: Path) -> Path:
    try:
        return path.expanduser().resolve()
    except OSError:
        return path.expanduser().absolute()


def load_state() -> AppState:
    if not STATE_FILE.exists():
        return AppState()
    try:
        raw = json.loads(STATE_FILE.read_text())
        return AppState(
            focused_panel=raw.get("focused_panel", "projects"),
            selected_project=raw.get("selected_project"),
            scroll_offsets=dict(raw.get("scroll_offsets", {})),
            saved_at=float(raw.get("saved_at", 0)),
        )
    except (json.JSONDecodeError, ValueError, TypeError):
        return AppState()


def save_state(state: AppState) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(asdict(state), indent=2))
