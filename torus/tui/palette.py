"""Command palette providers (spec §3.7).

Provides discoverable commands for: all projects × all actions,
todo add, notes add, config reload, quit.
"""

from __future__ import annotations

from textual.command import Hit, Hits, Provider

from ..core import config as config_core


class TorusCommands(Provider):
    """Command palette entries for the torus dashboard."""

    async def discover(self) -> Hits:
        app = self.app
        for project in getattr(app, "projects", []):
            name = project.name
            # Jump to session
            yield Hit(
                5.0,
                f"Jump to session — {name}",
                lambda p=project: app.jump_to_session(p),
                text=f"Jump to session ({name})",
                help="Switch tmux window to this project's session",
            )
            # Open in VS Code
            yield Hit(
                6.0,
                f"Open in VS Code — {name}",
                lambda p=project: app.code_open(p),
                text=f"Open in VS Code ({name})",
                help="Open project in VS Code",
            )
            # New shell window
            yield Hit(
                7.0,
                f"New shell window — {name}",
                lambda p=project: app.new_shell(p),
                text=f"New shell window ({name})",
                help="Open a new tmux window with a shell in the project dir",
            )
            # Launch harness for each harness
            for harness in getattr(app, "cfg", config_core.load_config()).harnesses:
                yield Hit(
                    8.0,
                    f"Launch {harness} — {name}",
                    lambda p=project, h=harness: app.launch_harness(p, h),
                    text=f"Launch {harness} ({name})",
                    help=f"Launch {harness} harness for {name}",
                )
        # Global actions
        yield Hit(
            1.0,
            "Add todo",
            lambda: app.add_todo(),
            text="Add todo",
            help="Add a new todo item to the backlog",
        )
        yield Hit(
            2.0,
            "Add note",
            lambda: app.add_note(),
            text="Add note",
            help="Add a scratch note",
        )
        yield Hit(
            3.0,
            "Reload config",
            lambda: app.action_reload_config(),
            text="Reload config",
            help="Reload configuration from disk",
        )
        yield Hit(
            100.0,
            "Quit",
            app.exit,
            text="Quit",
            help="Exit torus",
        )

    async def search(self, query: str) -> Hits:
        app = self.app
        q = query.lower()
        for project in getattr(app, "projects", []):
            name = project.name.lower()
            if q in name or q in query:
                # Jump
                if "jump" in q or "session" in q or name in q:
                    yield Hit(
                        0.5,
                        f"Jump to session — {project.name}",
                        lambda p=project: app.jump_to_session(p),
                        text=f"Jump to session ({project.name})",
                    )
                if "code" in q or "vscode" in q or "vs" in q or name in q:
                    yield Hit(
                        0.6,
                        f"Open in VS Code — {project.name}",
                        lambda p=project: app.code_open(p),
                        text=f"Open in VS Code ({project.name})",
                    )
                if "shell" in q or "window" in q or name in q:
                    yield Hit(
                        0.7,
                        f"New shell window — {project.name}",
                        lambda p=project: app.new_shell(p),
                        text=f"New shell window ({project.name})",
                    )
                for harness in getattr(app, "cfg", config_core.load_config()).harnesses:
                    if harness in q or "launch" in q or name in q:
                        yield Hit(
                            0.8,
                            f"Launch {harness} — {project.name}",
                            lambda p=project, h=harness: app.launch_harness(p, h),
                            text=f"Launch {harness} ({project.name})",
                        )
        # Global
        if "todo" in q or "add" in q:
            yield Hit(0.1, "Add todo", lambda: app.add_todo(), text="Add todo")
        if "note" in q or "scratch" in q:
            yield Hit(0.2, "Add note", lambda: app.add_note(), text="Add note")
        if "config" in q or "reload" in q:
            yield Hit(0.3, "Reload config", lambda: app.action_reload_config(), text="Reload config")
        if "quit" in q or "exit" in q:
            yield Hit(0.9, "Quit", app.exit, text="Quit")
