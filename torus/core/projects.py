"""Project data: auto-detection, git info, human-friendly relative times.

Projects are directories discovered by scanning configured roots one level
deep (owner directive: new projects live in ~/, older ones in
/mnt/c/Code/Sahpam/). A `.git` dir enriches the card but is not required —
several real projects (rezervman, main-website) aren't repos yet. Pinned
entries from projects.yaml are merged on top and suppress auto-detected twins.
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
    # OS/home scaffolding, not projects:
    "Desktop", "Documents", "Downloads", "Music", "Pictures",
    "Public", "Templates", "Videos", "backups",
}


def detect_projects(
    roots: list[Path] | None = None,
    pinned: list[Project] | None = None,
) -> list[Project]:
    """Every visible directory under a root is a project (spec: projects are
    dirs; .git presence only enriches the card). Pinned entries come first."""
    roots = roots if roots is not None else DEFAULT_SCAN_ROOTS
    pinned = pinned or []
    seen = set()
    for p in pinned:
        try:
            seen.add(p.path.resolve())
        except OSError:
            pass
    found: list[Project] = []
    for root in roots:
        if not root.is_dir():
            continue
        try:
            children = sorted(root.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            continue  # e.g. /mnt/c unavailable
        for child in children:
            try:
                if not child.is_dir() or child.name.startswith("."):
                    continue
                if child.name in IGNORE_NAMES or child.is_symlink():
                    continue
                if child.resolve() in seen:
                    continue
                seen.add(child.resolve())
            except OSError:
                continue
            found.append(Project(name=child.name, path=child))
    return list(pinned) + found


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
    """Fill last_commit_msg / last_commit_time. No-op for non-git dirs."""
    if not project.path.is_dir():
        project.last_commit_msg = "(path missing)"
        return project
    msg = _git(project.path, "log", "-1", "--format=%s")
    ts = _git(project.path, "log", "-1", "--format=%ct")
    if msg is None:
        project.last_commit_msg = None  # not a git repo
    else:
        project.last_commit_msg = msg or "(no commits yet)"
    if ts and ts.isdigit():
        project.last_commit_time = float(ts)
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
