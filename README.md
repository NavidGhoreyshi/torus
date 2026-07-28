# torus

Personal mission-control TUI dashboard — projects, agent harnesses, backlog, ops state. Runs all day in a tmux window.

## Install

**Dev / personal:**

```bash
pip install -e .
torus
```

Or use `pipx` for isolated global installs:

```bash
pipx install -e .       # editable, from local repo
pipx install torus-hub  # once published to PyPI
```

**From GitHub:**

```bash
pipx install git+https://github.com/NavidGhoreyshi/torus.git
```

**Requirements:** Python ≥3.12, `textual`, `psutil`, `pyyaml`. Nerd Fonts recommended for glyphs.

## Usage

```bash
torus
```

### Keybindings

| Key | Action |
|-----|--------|
| `Tab` / `Shift+Tab` | Cycle panels |
| `j` / `k` or `↑` / `↓` | Navigate within panel |
| `Enter` | Action menu (project cards) / attach agent |
| `Space` | Toggle todo done/pending |
| `a` | Add todo |
| `c` | Cancel todo |
| `e` | Open backlog in `$EDITOR` |
| `n` | Add scratch note |
| `x` | Kill agent session |
| `Ctrl+P` | Command palette |
| `?` | Help overlay |
| `q` | Quit |

## Slices

| # | Slice | Status |
|---|-------|--------|
| 1 | Static dashboard (layout, project cards, backlog read-only, header/status bars) | Done |
| 2 | tmux & agents (agents panel, attach/kill, polling) | Done |
| 3 | Interactivity (action menus, backlog CRUD, notes, command palette, mouse) | Done |
| 4 | Ops widgets (CPU/RAM sparklines, port map, Docker, custom shell widgets, pollers) | Done |

## Architecture

```
torus/
├── core/          # Pure Python, no Textual — stable contracts for future Zig port
│   ├── config.py
│   ├── backlog.py
│   ├── projects.py
│   ├── sysinfo.py
│   ├── tmuxctl.py
│   └── models.py
├── tui/           # Textual-specific — the only layer a Zig port rewrites
│   ├── app.py
│   ├── theme.py
│   ├── palette.py
│   ├── widgets/
│   └── anim.py
└── __main__.py
```

## Config

Lives in `~/.config/torus/`:

- `config.yaml` — theme, animation, poll intervals, harnesses, editor
- `projects.yaml` — pinned projects + auto-detected repos
- `backlog.md` — todo list (hub-read and hub-written)
- `notes.md` — scratch notes

See `DESIGN.md` for the full specification.