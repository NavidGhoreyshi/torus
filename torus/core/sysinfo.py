"""System info: CPU, RAM, listening ports, Docker (spec §3.4).

All functions are pure core — no Textual imports.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import psutil


@dataclass
class PortEntry:
    port: int
    process_name: str
    project_path: str | None = None


@dataclass
class DockerContainer:
    name: str
    image: str
    status: str
    ports: str


def cpu_percent() -> float:
    return psutil.cpu_percent(interval=0)


def ram_info() -> tuple[float, float, float]:
    """(percent_used, used_gb, total_gb)"""
    mem = psutil.virtual_memory()
    return mem.percent, mem.used / 1e9, mem.total / 1e9


def listening_ports() -> list[PortEntry]:
    """Localhost LISTEN ports with owning process info."""
    entries: list[PortEntry] = []
    seen: set[int] = set()
    try:
        conns = psutil.net_connections(kind="inet")
    except (psutil.AccessDenied, PermissionError):
        return entries
    for conn in conns:
        if conn.status != "LISTEN":
            continue
        port = conn.laddr.port
        if port in seen:
            continue
        seen.add(port)
        pname = ""
        p_path: str | None = None
        if conn.pid:
            try:
                proc = psutil.Process(conn.pid)
                pname = proc.name() or ""
                try:
                    p_path = proc.cwd()
                except (psutil.AccessDenied, PermissionError):
                    pass
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        entries.append(PortEntry(port=port, process_name=pname, project_path=p_path))
    entries.sort(key=lambda e: e.port)
    return entries


def resolve_project_name(port_entry: PortEntry, project_paths: set[Path]) -> str | None:
    """If the port's cwd matches a known project, return the project dir name."""
    if not port_entry.project_path:
        return None
    resolved = Path(port_entry.project_path).resolve()
    for pp in project_paths:
        try:
            if resolved == pp.resolve() or resolved == pp:
                return pp.name
        except OSError:
            pass
    return None


def docker_ps() -> list[DockerContainer] | None:
    """Return running containers, or None if Docker is unavailable."""
    try:
        result = subprocess.run(
            ["docker", "ps", "--format",
             "{{.Names}}|{{.Image}}|{{.Status}}|{{.Ports}}"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    containers: list[DockerContainer] = []
    for line in result.stdout.strip().splitlines():
        parts = line.split("|", 3)
        if len(parts) == 4:
            containers.append(DockerContainer(
                name=parts[0],
                image=parts[1],
                status=parts[2],
                ports=parts[3],
            ))
    return containers
