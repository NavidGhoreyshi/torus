# torus

Personal mission-control TUI dashboard — projects, agent harnesses, backlog, ops state. Runs all day in a tmux window.

## Install

```bash
pipx install -e .
```

Or in dev mode:

```bash
pip install -e .
torus
```

## Usage

```bash
torus
```

Keybindings: `Tab`/`Shift+Tab` cycle panels, `j`/`k` navigate, `Enter` attach to agent, `x` kill agent window, `q` quit.

## Architecture

```
torus/
├── core/          # Pure Python, no Textual — stable contracts for future Zig port
│   ├── config.py
│   ├── backlog.py
│   ├── projects.py
│   ├── tmuxctl.py
│   └── models.py
├── tui/           # Textual-specific — the only layer a Zig port rewrites
│   ├── app.py
│   ├── theme.py
│   └── widgets/
└── __main__.py
```

## Status

| Slice | Description | Status |
|-------|-------------|--------|
| 1 | Static dashboard (layout, project cards, backlog read-only) | Done |
| 2 | tmux & agents (agents panel, attach/kill, polling) | Done |
| 3 | Interactivity (action menus, backlog toggle, notes, command palette) | — |
| 4 | Ops widgets (CPU/RAM, ports, Docker, animation levels) | — |

Config lives in `~/.config/torus/`. See `DESIGN.md` for full spec.
