"""Project data: auto-detection, git info, human-friendly relative times.

Projects are directories discovered by scanning configured roots one level
deep. Pinned entries from projects.yaml are merged on top and suppress
auto-detected twins; ignored paths are excluded from both sources.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

from .models import Project

DEFAULT_SCAN_ROOTS = [Path.home(), Path("/mnt/c/Code/Sahpam")]

# Directories under ~ that are never projects.
IGNORE_NAMES = {
    "snap", ".ssh", ".gnupg", ".config", ".local", ".cache",
    ".vscode", ".npm", ".cargo", ".rustup", ".dotnet",
    "Desktop", "Documents", "Downloads", "Music", "Pictures",
    "Public", "Templates", "Videos", "backups",
}


def _resolved_path(path: Path) -> Path:
    try:
        return path.expanduser().resolve()
    except OSError:
        return path.expanduser().absolute()


def detect_projects(
    roots: list[Path] | None = None,
    pinned: list[Project] | None = None,
    ignored: set[Path] | None = None,
) -> list[Project]:
    """Return pinned projects followed by detected directories.

    ``ignored`` contains resolved paths that should stay off the dashboard.
    """
    roots = roots if roots is not None else DEFAULT_SCAN_ROOTS
    pinned = pinned or []
    ignored = {
        _resolved_path(Path(path))
        for path in (ignored or set())
    }
    seen = set(ignored)
    visible_pinned: list[Project] = []

    for project in pinned:
        resolved = _resolved_path(project.path)
        if resolved in ignored:
            continue
        seen.add(resolved)
        visible_pinned.append(project)

    found: list[Project] = []
    for root in roots:
        if not root.is_dir():
            continue
        try:
            children = sorted(root.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            continue
        for child in children:
            try:
                if not child.is_dir() or child.name.startswith("."):
                    continue
                if child.name in IGNORE_NAMES or child.is_symlink():
                    continue
                resolved = child.resolve()
                if resolved in seen:
                    continue
                seen.add(resolved)
            except OSError:
                continue
            found.append(Project(name=child.name, path=child))
    return visible_pinned + found


def _git(path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(path), *args],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def enrich(project: Project) -> Project:
    """Fill last_commit_msg / last_commit_time / git_branch."""
    if not project.path.is_dir():
        project.last_commit_msg = "(path missing)"
        return project
    msg = _git(project.path, "log", "-1", "--format=%s")
    ts = _git(project.path, "log", "-1", "--format=%ct")
    branch = _git(project.path, "branch", "--show-current")
    if msg is None:
        project.last_commit_msg = None
    else:
        project.last_commit_msg = msg or "(no commits yet)"
    if ts and ts.isdigit():
        project.last_commit_time = float(ts)
    if branch:
        project.git_branch = branch
    return project


def enrich_all(projects: list[Project]) -> list[Project]:
    return [enrich(p) for p in projects]


def relative_time(epoch: float | None, now: float | None = None) -> str:
    if epoch is None:
        return ""
    now = now if now is not None else time.time()
    delta = max(0, int(now - epoch))
    if delta < 60:
        return "just now"
    if delta < 3600:
        return f"{delta // 60}m ago"
    if delta < 86400:
        return f"{delta // 3600}h ago"
    if delta < 7 * 86400:
        return f"{delta // 86400}d ago"
    if delta < 30 * 86400:
        return f"{delta // (7 * 86400)}w ago"
    return f"{delta // (30 * 86400)}mo ago"
