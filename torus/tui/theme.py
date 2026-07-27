"""Grayscale-neon design tokens (spec §7).

Backgrounds step dark → medium gray by panel depth; base text is white;
a single configurable accent marks focus and running state.
"""

def theme_css(accent: str = "#8ab4f8") -> str:
    return f"""
$bg0: #141517;
$bg1: #1c1e21;
$bg2: #26282c;
$bg3: #32353a;
$fg:  #e8e9eb;
$dim: #8b8f96;
$accent: {accent};

Screen {{
    background: $bg0;
    color: $fg;
}}

/* ---- header / status bars ---- */

#header, #statusbar {{
    height: 1;
    background: $bg3;
    color: $fg;
    padding: 0 1;
}}
#header .dim, #statusbar .dim {{
    color: $dim;
}}

/* ---- main split ---- */

#main {{
    layout: horizontal;
}}
#projects-area {{
    width: 3fr;
    padding: 1 2;
}}
#sidebar {{
    width: 2fr;
    min-width: 34;
    border-left: solid $bg3;
    padding: 1 2;
}}

.panel-title {{
    color: $dim;
    text-style: bold;
    margin-bottom: 1;
}}

/* ---- project cards ---- */

#projects-grid {{
    layout: grid;
    grid-size: 2;
    grid-gutter: 1 2;
}}

ProjectCard {{
    height: 6;
    background: $bg1;
    border: round $bg3;
    padding: 0 1;
}}
ProjectCard .name {{
    text-style: bold;
}}
ProjectCard .commit {{
    color: $dim;
}}
ProjectCard .time {{
    color: $dim;
    text-style: italic;
}}
ProjectCard:focus, ProjectCard.selected {{
    border: round $accent;
}}

/* ---- agents panel ---- */

#agents {{
    height: auto;
    max-height: 12;
    margin-bottom: 1;
}}
#agents-title {{
    color: $dim;
    text-style: bold;
    margin-bottom: 1;
}}
#agents-list {{
    color: $fg;
}}
#agents:focus #agents-list {{
    color: $accent;
}}

/* ---- running indicator on cards ---- */

ProjectCard .running {{
    color: $accent;
    text-style: bold;
}}

/* ---- backlog ---- */

BacklogPanel Static {{
    color: $fg;
}}
.backlog-done {{
    color: $dim;
    text-style: strike;
}}
.backlog-cancelled {{
    color: $dim;
    text-style: strike italic;
}}
"""
