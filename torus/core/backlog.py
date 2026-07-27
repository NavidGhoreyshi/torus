"""Lossless backlog.md parser/rewriter (spec §6.3).

Grammar:
    - [<space|x|->] <text> (created: YYYY-MM-DD[, completed: YYYY-MM-DD][, cancelled: YYYY-MM-DD])

The file is parsed into preamble lines (headings, blanks, anything that is
not a todo item), item lines, and trailing lines. Rewrites preserve every
non-item line verbatim, so hand edits survive. Slice 1 is read-only; the
mutation helpers are implemented and unit-testable for Slice 3.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .models import TodoItem, TodoStatus

_ITEM_RE = re.compile(
    r"^- \[(?P<mark>[ x\-])\] (?P<text>.*?)"
    r"(?:\s*\((?P<meta>[^()]*)\))?\s*$"
)
_DATE_RE = re.compile(r"(created|completed|cancelled):\s*(\d{4}-\d{2}-\d{2})")

_MARK_TO_STATUS = {" ": TodoStatus.PENDING, "x": TodoStatus.DONE, "-": TodoStatus.CANCELLED}
_STATUS_TO_MARK = {v: k for k, v in _MARK_TO_STATUS.items()}


@dataclass
class BacklogFile:
    """Lossless AST of backlog.md."""

    lines: list[str] = field(default_factory=list)  # non-item lines, in order
    items: list[TodoItem] = field(default_factory=list)
    # item_positions[i] = index into `lines` where item i was found
    item_positions: list[int] = field(default_factory=list)


def parse(text: str) -> BacklogFile:
    bf = BacklogFile()
    for idx, line in enumerate(text.splitlines()):
        m = _ITEM_RE.match(line)
        if not m:
            bf.lines.append(line)
            continue
        meta = dict(_DATE_RE.findall(m.group("meta") or ""))
        created = meta.get("created", "")
        bf.items.append(
            TodoItem(
                text=m.group("text").strip(),
                status=_MARK_TO_STATUS[m.group("mark")],
                created=created,
                completed=meta.get("completed"),
                cancelled=meta.get("cancelled"),
            )
        )
        bf.item_positions.append(len(bf.lines))
        bf.lines.append(None)  # placeholder, replaced on render
    return bf


def render_item(item: TodoItem) -> str:
    parts = [f"created: {item.created}"]
    if item.completed:
        parts.append(f"completed: {item.completed}")
    if item.cancelled:
        parts.append(f"cancelled: {item.cancelled}")
    return f"- [{_STATUS_TO_MARK[item.status]}] {item.text} ({', '.join(parts)})"


def render(bf: BacklogFile) -> str:
    items_iter = iter(zip(bf.item_positions, bf.items))
    next_item = next(items_iter, None)
    out: list[str] = []
    for idx, line in enumerate(bf.lines):
        if next_item and idx == next_item[0]:
            out.append(render_item(next_item[1]))
            next_item = next(items_iter, None)
        elif line is not None:
            out.append(line)
    return "\n".join(out) + "\n"


def load(path: Path) -> BacklogFile:
    if not path.exists():
        return BacklogFile(lines=["## Backlog"])
    return parse(path.read_text())


def save(path: Path, bf: BacklogFile) -> None:
    path.write_text(render(bf))


# --- mutation helpers (used by Slice 3; here so they're testable now) ---

def _today() -> str:
    return date.today().isoformat()


def add_item(bf: BacklogFile, text: str) -> None:
    bf.items.append(TodoItem(text=text, status=TodoStatus.PENDING, created=_today()))
    # append after last item if any, else at end of file
    pos = bf.item_positions[-1] + 1 if bf.item_positions else len(bf.lines)
    bf.item_positions.append(pos)
    bf.lines.insert(pos, None)


def toggle_item(bf: BacklogFile, index: int) -> None:
    item = bf.items[index]
    if item.status is TodoStatus.PENDING:
        item.status = TodoStatus.DONE
        item.completed = _today()
    elif item.status is TodoStatus.DONE:
        item.status = TodoStatus.PENDING
        item.completed = None


def cancel_item(bf: BacklogFile, index: int) -> None:
    item = bf.items[index]
    item.status = TodoStatus.CANCELLED
    item.cancelled = _today()
