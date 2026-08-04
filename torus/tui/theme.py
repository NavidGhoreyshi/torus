"""Terminal-native visual system for the Torus command center."""

from __future__ import annotations

import locale
import os

from rich.markup import escape


PALETTE = {
    "bg0": "#0b0e12",
    "bg1": "#11161c",
    "bg2": "#18212a",
    "bg3": "#24313d",
    "bg4": "#304252",
    "fg": "#edf2f7",
    "dim": "#8795a3",
    "accent": "#59d8ff",
    "secondary": "#b79cff",
    "success": "#49e391",
    "warning": "#ffc857",
    "error": "#ff7373",
    "info": "#70a7ff",
}

_UNICODE_ICONS = {
    "project": "◆", "inactive": "◇", "active": "●", "idle": "○",
    "selected": "▸", "success": "✓", "error": "✗", "system": "◈",
    "agent": "⚡", "branch": "⎇", "pin": "📌", "pulse": ("○", "◌", "●", "◍"),
}
_ASCII_ICONS = {
    "project": ">", "inactive": "-", "active": "*", "idle": ".",
    "selected": ">", "success": "+", "error": "x", "system": "#",
    "agent": "!", "branch": "@", "pin": "P", "pulse": (".", "o", "O", "o"),
}


def _unicode_capable() -> bool:
    forced_ascii = os.environ.get("TORUS_ASCII", "").lower() in {"1", "true", "yes"}
    encoding = (locale.getpreferredencoding(False) or "ascii").lower()
    return not forced_ascii and encoding not in {"ascii", "us-ascii"}


_ICONS = _UNICODE_ICONS if _unicode_capable() else _ASCII_ICONS


def icon(name: str) -> str:
    value = _ICONS.get(name, "?")
    return value if isinstance(value, str) else value[0]


def pulse_icon(frame: int) -> str:
    frames = _ICONS["pulse"]
    return frames[frame % len(frames)]


def panel_heading(label: str, icon_name: str = "project", detail: str = "") -> str:
    safe_label = escape(label)
    safe_detail = escape(detail)
    suffix = f" [dim]{safe_detail}[/dim]" if detail else ""
    return f"[bold cyan]{icon(icon_name)}[/] [bold white]{safe_label}[/]{suffix}"


def theme_css(accent: str = PALETTE["accent"]) -> str:
    """Styles sized for a full-screen terminal: dense, readable, no rail scroll."""
    return f"""\
$bg0: {PALETTE['bg0']};
$bg1: {PALETTE['bg1']};
$bg2: {PALETTE['bg2']};
$bg3: {PALETTE['bg3']};
$bg4: {PALETTE['bg4']};
$fg: {PALETTE['fg']};
$dim: {PALETTE['dim']};
$accent: {accent};
$violet: {PALETTE['secondary']};
$green: {PALETTE['success']};
$amber: {PALETTE['warning']};
$red: {PALETTE['error']};
$blue: {PALETTE['info']};

Screen {{
    background: $bg0;
    color: $fg;
}}

/* Fixed chrome leaves every remaining row to the dashboard itself. */
#header {{
    height: 3;
    padding: 0 2;
    background: $bg2;
    border-bottom: heavy $accent;
}}
#statusbar {{
    height: 1;
    padding: 0 2;
    background: $bg2;
    border-top: solid $bg3;
    color: $dim;
}}
#main {{
    height: 1fr;
    layout: horizontal;
}}

/* Projects: two readable columns; six compact rows fit short terminals. */
#projects-area {{
    width: 3fr;
    height: 1fr;
    padding: 0 1;
    overflow: hidden;
}}
.panel-title {{
    height: 1;
    padding: 0 1;
    color: $dim;
    text-style: bold;
}}
#projects-grid {{
    height: 1fr;
    layout: vertical;
    overflow: hidden;
}}
.card-row {{
    width: 1fr;
    height: 3;
    margin: 0;
}}
.card-row > ProjectCard {{
    width: 1fr;
}}
ProjectCard {{
    height: 3;
    min-height: 3;
    margin: 0 1 0 0;
    padding: 0 1;
    background: $bg1;
    border: round $bg3;
    overflow: hidden;
}}
ProjectCard .card-heading {{ height: 1; }}
ProjectCard .name {{
    width: 1fr;
    color: $fg;
    text-style: bold;
}}
ProjectCard .pin-button {{
    width: 7;
    min-width: 5;
    height: 1;
    padding: 0;
    color: $dim;
    background: $bg2;
    border: none;
}}
ProjectCard .pin-button:hover, ProjectCard .pin-button:focus {{
    color: $bg0;
    background: $accent;
}}
ProjectCard .meta {{
    height: 1;
    color: $violet;
    overflow: hidden;
}}
ProjectCard .detail {{
    height: 1;
    color: $dim;
    overflow: hidden;
}}
ProjectCard:focus {{
    background: $bg2;
    border: round $accent;
}}
ProjectCard.running-card {{ border: round $green; }}
ProjectCard.running-card:focus {{ background: $bg2; border: round $green; }}

/* Sidebar is a fixed workspace, not a second scrolling document. */
#sidebar {{
    width: 2fr;
    min-width: 36;
    height: 1fr;
    padding: 0 1;
    background: $bg0;
    border-left: solid $bg3;
    overflow: hidden;
}}
#sidebar-title {{
    height: 1;
    padding: 0 1;
    color: $dim;
    text-style: bold;
}}
#sidebar-tabs {{
    width: 1fr;
    height: 2;
    padding: 0;
    background: $bg1;
}}
.sidebar-tab {{
    width: 1fr;
    min-width: 5;
    height: 2;
    padding: 0;
    color: $dim;
    background: $bg1;
    border: none;
}}
.sidebar-tab:hover, .sidebar-tab:focus {{ color: $fg; background: $bg3; }}
.sidebar-tab.active {{ color: $accent; text-style: bold; background: $bg3; }}
#sidebar-switcher {{
    height: 1fr;
    overflow: hidden;
}}
.sidebar-view {{
    height: 1fr;
    padding: 0 1;
    overflow: hidden;
}}

/* Overview is intentionally a compact stack: agents, system, ports. */
#agents {{
    height: 7;
    min-height: 7;
    margin: 0;
    padding: 0;
    border-bottom: solid $bg3;
    overflow: hidden;
}}
#agents-title, #backlog-title, #notes-title {{
    height: 1;
    padding: 0;
    color: $dim;
    text-style: bold;
}}
#agents:focus #agents-title,
#backlog:focus #backlog-title,
#notes:focus #notes-title {{ color: $accent; }}
#agents-list {{ height: 1fr; color: $fg; overflow: hidden; }}

#cpu-ram {{
    height: 5;
    min-height: 5;
    margin: 0;
    padding: 0;
    border-bottom: solid $bg3;
    overflow: hidden;
}}
.widget-title {{ height: 1; color: $dim; text-style: bold; }}
#cpu-ram Sparkline {{ height: 1; color: $accent; }}
#cpu-label, #ram-label {{ height: 1; }}
#port-map {{
    height: 1fr;
    min-height: 3;
    margin: 0;
    padding: 0;
    overflow: hidden;
}}
#port-content, #docker-content {{ color: $fg; overflow: hidden; }}

/* These views deliberately consume all available rail height. */
#sidebar-windows, #sidebar-backlog, #sidebar-notes, #sidebar-stack {{ height: 1fr; }}
#backlog, #notes {{
    height: 1fr;
    padding: 0;
    overflow: hidden;
}}
#backlog-content, #notes-content {{ height: 1fr; overflow: hidden; }}
#notes-content {{ color: $dim; }}
#backlog-input, #notes-input {{ display: none; margin-top: 1; }}
#backlog-input.-active, #notes-input.-active {{ display: block; }}
#tmux-windows-list {{
    height: 1fr;
    padding: 0;
    background: $bg1;
    color: $fg;
    border: none;
}}
#tmux-windows-list:focus {{ border: round $accent; }}
#tmux-windows-list > .option-list--option {{ padding: 0 1; }}
#tmux-windows-list > .option-list--option-highlighted {{
    background: $bg3;
    color: $accent;
    text-style: bold;
}}
#docker {{
    height: 1fr;
    margin: 0;
    padding: 0;
    overflow: hidden;
}}
.stack-hint {{ height: 1; color: $dim; }}

/* Modals remain comfortably sized, independent of the compact dashboard. */
ModalScreen {{ background: $bg0 60%; }}
#menu-container, #input-modal {{
    width: 46;
    height: auto;
    padding: 1 2;
    background: $bg2;
    border: round $accent;
    margin: 3 0 0 2;
}}
#menu-title, #input-modal-title {{ height: 1; color: $accent; text-style: bold; }}
#menu-list {{ height: auto; background: $bg1; }}
#menu-list > ListItem {{ padding: 0 1; color: $fg; background: $bg1; }}
#menu-list > ListItem:focus {{ background: $bg4; color: $accent; text-style: bold; }}
"""
