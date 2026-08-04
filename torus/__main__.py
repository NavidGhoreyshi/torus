"""Entry point: `torus` command."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys

from .core import config as config_core
from .tui.app import main as run_app


def _run_in_tmux() -> None:
    """Attach to the configured hub, creating its window/session if needed."""
    config_core.ensure_files()
    config = config_core.load_config()
    session = config.tmux_session
    hub = config.tmux_hub_window
    env = os.environ.copy()
    env["TORUS_IN_TMUX"] = "1"

    has_session = subprocess.run(
        ["tmux", "has-session", "-t", session],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).returncode == 0

    if has_session:
        windows = subprocess.run(
            ["tmux", "list-windows", "-t", session, "-F", "#{window_name}"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.splitlines()
        if hub not in windows:
            command = shlex.join([sys.executable, "-m", "torus"])
            subprocess.run(
                ["tmux", "new-window", "-d", "-t", f"{session}:", "-n", hub, command],
                check=False,
            )
        os.execvpe("tmux", ["tmux", "attach-session", "-t", session], env)

    command = shlex.join([sys.executable, "-m", "torus"])
    os.execvpe(
        "tmux",
        ["tmux", "new-session", "-s", session, "-n", hub, command],
        env,
    )


def main() -> None:
    """Run Torus inside tmux whenever tmux is available."""
    if (
        not os.environ.get("TMUX")
        and not os.environ.get("TORUS_IN_TMUX")
        and shutil.which("tmux")
    ):
        _run_in_tmux()
    run_app()


if __name__ == "__main__":
    main()
