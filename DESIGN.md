# HUB — Design Specification

**Version:** 1.0 (draft)
**Date:** 2026-07-27
**Status:** Ready for implementation
**Target platform:** WSL2 Ubuntu, terminal-only (no GUI), Nerd Fonts available, true color assumed

---

## 1. Executive Summary

**hub** is a personal, persistent, full-screen TUI dashboard — the owner's "mission control" tab that runs all day inside a dedicated tmux session. It consolidates three daily realities into one screen:

1. **Active projects** (~5 concurrent: rezervman, sahpam main website, english test module, scraper scripts, PRDs) — visible at a glance with live status.
2. **Agent harnesses** — five interactive full-TUI CLIs (`claude` [alias for claudish], `hermes`, `opencode`, `gapcode`, `freebuff`) that the hub can launch into tmux windows, monitor, and jump into.
3. **A global backlog** — a markdown todo file the hub renders and edits inline.

Plus ambient operational state: running Docker containers, listening localhost ports, CPU/RAM, and a scratch notes panel.

The design principle: **glanceable ambient state, one dashboard screen, zero decoration that isn't information.** The hub is opened once in the morning (auto-started on first terminal launch of the day) and lives as a tmux window all day. It is not a launcher you dip into — it's a place you live.

**Implementation plan:** Build in **Python + Textual** first to get the tool into daily use quickly. The architecture strictly separates the data/service layer from the TUI so that a later **hand port to Zig (libvaxis)** — an explicit goal of the owner, as a learning vehicle — requires rewriting only the presentation layer.

---

## 2. Core Feature List

### MVP (v1)
| # | Feature | Notes |
|---|---------|-------|
| 1 | Single-screen dashboard layout | Header strip + projects grid + right widget column |
| 2 | Project cards: name, path, last commit msg/time, "running" indicator | Running = tmux window in that dir and/or listening dev port |
| 3 | Project action menu | Jump to session, launch harness (×5), `code .`, new plain shell window |
| 4 | Agents panel: live list of running harness sessions | Via `tmux list-windows`; select + Enter = attach/switch |
| 5 | Backlog panel: read/toggle/add todos from `backlog.md` | Lifecycle-dated items; direct markdown rewrite |
| 6 | Widgets: CPU/RAM chart, Docker containers, port map | Self-throttling pollers |
| 7 | Scratch notes panel | Appends to `notes.md` |
| 8 | Command palette (Ctrl+P) | Fuzzy search across all actions |
| 9 | Mouse support | Click cards, scroll panes |
| 10 | tmux integration layer | Launch windows, list sessions, select-window; auto-start on first terminal of the day |
| 11 | Grayscale-neon theme (Textual CSS) + animation level setting (0–3) | See §7 |
| 12 | Config-driven shell-command widgets | `{title, command, refresh}` → render stdout |
| 13 | YAML config + state persistence | `~/.config/hub/` |

### v2
- Per-project declared commands (dev server start/stop from the hub; card shows declared port)
- GitHub PR/notification widget (via `gh` CLI auth)
- Session runtime/age display per agent window
- Project card accent colors / icons (per-project config)
- Tabbed detail views (git log drill-in per project)

### Nice-to-have (someday)
- Frecency-based project ordering
- Weather widget (explicitly deprioritized — decoration)
- Multi-machine sync
- Zig port (explicit roadmap item — see §9)

### Explicitly out of scope (v1)
- Agent output peeking/tailing inside the hub
- Agent session history/logs
- Plugin marketplace, notifications daemon
- Secrets management
- Clock widget (rejected by owner)
- Tabbed multiple screens (single dashboard is the point)

---

## 3. Detailed Feature Descriptions

### 3.1 Projects Grid (≈40% of screen, left ~60% of main area)

**Data per card:**
- Project name (from `projects.yaml`)
- Path
- Last commit: one-line message + relative time (`git -C <path> log -1 --format=%s|%cr`)
- Running indicator: `● N sessions · :PORT live`
  - Sessions: tmux windows whose pane working directory matches the project path
  - Ports: any localhost listener whose owning process cwd matches the project path

**Card states:** normal / focused (highlight border + glow at animation ≥2) / has-running-sessions (accent left-border glyph).

**Actions (Enter on focused card → action menu):**
1. **Jump to session** — if tmux window(s) exist for this project, `tmux select-window` (sub-menu if >1)
2. **Launch harness →** sub-menu: `claude` / `hermes` / `opencode` / `gapcode` / `freebuff` → `tmux new-window -n "<project>:<harness>" -c <path> <harness>`
3. **Open in VS Code** — `code <path>` (detached)
4. **New shell window** — `tmux new-window -n <project> -c <path>`

**Ordering:** as listed in `projects.yaml` (manual order; frecency is v2).

### 3.2 Agents Panel (≈20%, top of right column)

Live list (poll `tmux list-windows -F` every 2s, throttled to 5s when hub unfocused):

```
▸ rezervman:opencode      2h 14m
▸ scraper:gapcode            43m
▸ sahpam:claude               7m
```

- Entry = tmux window matching known harness process names.
- **Enter** → `tmux select-window -t <window>` (jump into the harness TUI).
- **x** on entry → kill window (with confirm).
- Shows window age via tmux `window_activity` / creation time.

### 3.3 Backlog Panel (≈10%)

- Renders `## Backlog` section of `backlog.md` (see §6.3 for format).
- Keybindings: `space` toggle done, `a` add (inline input), `c` cancel item, `e` open file in `$EDITOR`.
- Toggle rewrites the file directly, stamping `completed:` / `cancelled:` dates. Completed/cancelled items remain in file, rendered dimmed/strikethrough.
- Panel shows top N pending items; full list scrollable.

### 3.4 System & Ops Widgets (right column, below agents)

- **CPU/RAM** (≈5%): braille/block sparkline + current %, grayscale gradient. Poll 1s focused / 10s unfocused. Source: `psutil`.
- **Port map:** localhost listeners (LISTEN state) → `3000  rezervman (node)` style. Resolution of owning process via `psutil.net_connections` + process cwd → project name if matched.
- **Docker:** `docker ps` table — name, image, status, ports. Hidden gracefully if docker socket unavailable.

### 3.5 Scratch Notes Panel

- Displays tail of `notes.md`; `n` opens inline single-line input → appends `- [HH:MM] text` to the file. That's it. No editing UI.

### 3.6 Custom Shell Widgets (MVP)

Config-defined widgets rendered in the right column or a "custom" overflow view:

```yaml
custom_widgets:
  - title: "Deploys"
    command: "./scripts/deploys.sh"
    refresh: 60s
    height: 5
```

Stdout rendered verbatim (Rich markup allowed); non-zero exit shows error state in widget header. Timeout: 10s hard kill.

### 3.7 Command Palette (Ctrl+P)

Fuzzy search over: all projects × all actions, all agents (attach), todo add, notes add, theme/animation settings, config reload, quit. Implementation: Textual's command palette provider API.

---

## 4. tmux Model & Startup Behavior

- The hub runs **inside** tmux session `main`, as window `hub` (index 0).
- **Auto-start on first terminal of the day:** `.bashrc` snippet:
  ```bash
  if [[ -z "$TMUX" && -z "$HUB_NO_AUTOSTART" ]]; then
    if ! tmux has-session -t main 2>/dev/null; then
      tmux new-session -d -s main -n hub 'hub'
      tmux attach -t main
    fi
    # if session exists: do nothing → plain shell (later terminals stay plain)
  fi
  ```
  Semantics: **only the first terminal** (the one that creates the session) attaches to the hub. All later terminals open plain shells; user attaches manually with `tmux a` if desired. Escape hatch: `HUB_NO_AUTOSTART=1` env var.
- All harness launches are `tmux new-window` in session `main`; hub→agent jump is `tmux select-window`. Since hub and agents share the session, this is instant and idiomatic.
- If the hub is somehow run *outside* tmux: agents panel shows a warning banner ("not inside tmux — agent features degraded") and launch actions offer to `tmux new-session -d` instead.

---

## 5. Technology Recommendation

**Python 3.12+ / Textual / pipx install from owner's repo.**

| Requirement | How it's met |
|---|---|
| Rich widgets, fast iteration | Textual reactive widgets, built-in DataTable/sparkline patterns |
| Theme = "grayscale, go crazy" | Textual CSS — design tokens in one stylesheet |
| Command palette | Textual `command_palette` providers |
| Mouse | First-class in Textual |
| Animation slider | Central `AnimationLevel` setting gating transitions/glows; render loop control |
| tmux integration | `subprocess` wrappers around `tmux` CLI (no libtmux dependency needed; thin own wrapper) |
| CPU/RAM, ports, processes | `psutil` |
| Config | `pyyaml`; markdown todos via small hand-rolled parser (format is fixed & simple) |

**Dependencies:** `textual`, `psutil`, `pyyaml`. Nothing else. No network calls in MVP → fully offline-capable.

**Why not Zig now:** libvaxis is viable but everything (palette, widgets, layout, animations) is hand-built → 3–4× build time before first usable screen. Python first = tool in daily use within days; Zig port later as a deliberate learning project (see §9).

**Install:** `pipx install git+file://...` (or `pipx install -e .` during dev). Single command `hub` on PATH.

---

## 6. Data Model & Persistence

### 6.1 Directory layout

```
~/.config/hub/
├── config.yaml        # theme, animation, keybindings, layout, custom widgets
├── projects.yaml      # pinned projects
├── backlog.md         # global todo list (hub-read AND hub-written)
├── notes.md           # scratch panel backing file
~/.local/share/hub/
└── state.json         # ephemeral UI state: last focused card, scroll positions
```

### 6.2 `config.yaml`

```yaml
theme:
  name: grayscale-neon        # built-in theme id
  accent: "#8ab4f8"           # single accent against the grays
animation: 2                  # 0=off 1=minimal 2=standard 3=full
poll:
  focused_ms: 1000
  unfocused_ms: 10000
tmux:
  session: main
  hub_window: hub
harnesses: [claude, hermes, opencode, gapcode, freebuff]
editor: code
keybindings:
  palette: ctrl+p
  add_todo: a
  add_note: n
custom_widgets:
  - title: "Deploys"
    command: "./scripts/deploys.sh"
    refresh: 60s
    height: 5
```

### 6.3 `backlog.md` format (parsed & rewritten by hub)

```markdown
## Backlog
- [ ] Write PRD for inventory module (created: 2026-07-27)
- [x] Fix rezervman auth bug (created: 2026-07-20, completed: 2026-07-26)
- [-] Migrate scraper to Playwright (created: 2026-07-18, cancelled: 2026-07-25)
```

Grammar: `- [<space|x|->] <text> (created: YYYY-MM-DD[, completed: YYYY-MM-DD][, cancelled: YYYY-MM-DD])`. Hand edits remain valid; unknown lines are preserved verbatim on rewrite (parser keeps a lossless AST: preamble lines, item lines, trailing lines).

### 6.4 `projects.yaml`

```yaml
projects:
  - name: rezervman
    path: ~/projects/rezervman
  - name: sahpam
    path: ~/projects/sahpam-site
  - name: english-test
    path: ~/projects/english-test-module
  - name: scrapers
    path: ~/projects/scraper-scripts
  - name: prds
    path: ~/documents/prds
```

### 6.5 Internal core structs (language-neutral; the Zig port reuses these shapes)

```
Project      { name, path, last_commit_msg, last_commit_time, sessions[], ports[] }
AgentSession { tmux_window_id, project_path, harness_name, started_at }
TodoItem     { text, status: pending|done|cancelled, created, completed?, cancelled? }
PortEntry    { port, process_name, project_path? }
WidgetSpec   { title, command, refresh_interval, height }
AppState     { focused_panel, selected_project, scroll_offsets }
```

---

## 7. Look & Feel

**Style:** "cockpit" density (bpytop/k9s energy) executed in a **strict grayscale system** — backgrounds in 3–4 steps of dark→medium gray, base text white, ONE configurable accent color for focus/running-state, Nerd Font glyphs for icons (harness glyphs, docker whale 󰡨, port ⟷, git ). Braille/sparkline charts for CPU/RAM. No clock. No weather.

**Animation slider (config `animation: 0–3`):**
- `0` — nothing moves except live data
- `1` — spinner glyphs, focus highlight fades
- `2` — + panel transitions, focus glow pulse on running cards (default)
- `3` — + animated chart easing, border shimmer on active agent rows

All animation routed through one `AnimationController`; pollers self-throttle when hub's tmux window is inactive.

---

## 8. Layout & Navigation

### 8.1 ASCII wireframe

```
┌──────────────────────────────────────────────────────────────────────────┐
│  HUB ▪ session:main ▪ 3 agents ▪ 2 ports ▪ anim:2              [Ctrl+P] │
├───────────────────────────────────────────────────┬──────────────────────┤
│ PROJECTS                                          │ AGENTS          2h14m│
│ ┌─────────────────────┐ ┌─────────────────────┐   │ ▸ rezervman:opencode │
│ │ ● rezervman         │ │   sahpam            │   │ ▸ scraper:gapcode 43m│
│ │ 2 sessions · :3000  │ │ fix hero copy       │   ├──────────────────────┤
│ │ "fix auth refresh"  │ │ 3h ago              │   │ CPU ▂▄▅▃ 31% RAM 62% │
│ │ 12m ago             │ └─────────────────────┘   ├──────────────────────┤
│ └─────────────────────┘ ┌─────────────────────┐   │ PORTS                │
│ ┌─────────────────────┐ │ ● scrapers          │   │ :3000 rezervman(node)│
│ │   english-test      │ │ 1 session           │   │ :8000 scrapers(uv)   │
│ │ "add timer module"  │ │ "retry logic" 1d ago│   ├──────────────────────┤
│ │ 1d ago              │ └─────────────────────┘   │ DOCKER               │
│ └─────────────────────┘ ┌─────────────────────┐   │ pg  postgres:16  Up  │
│ ┌─────────────────────┐ │   prds              │   ├──────────────────────┤
│ │                     │ │ docs dir            │   │ BACKLOG           a+ │
│ │                     │ │ "q3 roadmap" 2d ago │   │ ☐ Write inventory PRD│
│ │                     │ │                     │   │ ☐ Renew domain       │
│ │                     │ │                     │   ├──────────────────────┤
│ │                     │ │                     │   │ NOTES             n+ │
│ │                     │ │                     │   │ [09:12] ask arash re:│
│ └─────────────────────┘ └─────────────────────┘   │        deploy window │
├───────────────────────────────────────────────────┴──────────────────────┤
│ enter:actions  tab:next panel  space:toggle todo  q:detach  ?:keys       │
└──────────────────────────────────────────────────────────────────────────┘
```

### 8.2 Navigation & interaction

- **Keyboard-first, vim-flavored:** `hjkl`/arrows move focus between cards & panels, `Tab`/`Shift-Tab` cycles panels, `Enter` opens action menu, `Esc` closes/cancels.
- **Command palette `Ctrl+P`** — every action reachable by fuzzy text.
- **Mouse:** click card = focus, double-click = action menu, scroll wheels panes, click agent row = attach.
- **Status bar** shows context keys; `?` opens full keybinding sheet.
- Detaching from tmux (`prefix d` or `q` in hub) leaves everything running — hub is just another window.

---

## 9. Architecture (port-ready)

```
hub/
├── core/               # PURE PYTHON, NO TEXTUAL IMPORTS — the Zig port reimplements
│   ├── config.py       #   YAML load/validate → dataclasses
│   ├── backlog.py      #   lossless markdown todo parser/rewriter
│   ├── projects.py     #   git info, project state aggregation
│   ├── tmuxctl.py      #   subprocess wrapper: list_windows, new_window, select_window
│   ├── sysinfo.py      #   psutil: cpu/ram/ports/docker
│   └── models.py       #   structs from §6.5
├── tui/                # TEXTUAL-SPECIFIC — the only layer a Zig port rewrites
│   ├── app.py          #   Textual App, screen, layout
│   ├── widgets/        #   ProjectCard, AgentsPanel, BacklogPanel, charts...
│   ├── palette.py      #   command palette providers
│   ├── theme.tcss      #   grayscale design tokens
│   └── anim.py         #   AnimationController (levels 0–3)
└── __main__.py         #   entry: `hub`
```

**Hard rule:** `core/` must never import `textual`. All TUI code talks to `core` through plain dataclasses and functions. This keeps the eventual Zig port a presentation-layer rewrite: config schema, `backlog.md` format, tmux command grammar, and widget semantics all carry over unchanged.

**Zig port path (future, owner-driven):** libvaxis front-end, reimplement `core/` in Zig against the same file formats → swap binary. Formats are stable contracts; config/backlog/projects files never change between implementations.

---

## 10. Implementation Roadmap (thin slices)

1. **Slice 1 — Static dashboard:** layout, theme.tcss, project cards (git data), backlog read-only, header/status bars. *Usable as a read-only morning dashboard.*
2. **Slice 2 — tmux & agents:** tmuxctl, agents panel, launch/attach actions, `.bashrc` autostart snippet. *The hub becomes the daily driver.*
3. **Slice 3 — Interactivity:** action menus, backlog add/toggle with file rewrite, notes append, command palette, mouse.
4. **Slice 4 — Ops widgets & polish:** CPU/RAM charts, ports, docker, custom shell widgets, animation levels 1–3, self-throttling pollers.

Each slice ends in a `pipx install -e`-able, genuinely usable state.

**First open questions for the builder (non-blocking, sensible defaults exist):**
- Exact pinned versions: `textual` latest stable, Python 3.12.
- Default accent color: start with a cool steel blue `#8ab4f8`; owner will tune in `config.yaml`.

---

*End of specification. Hand to any developer or agent; implementation should require no further product clarification.*
