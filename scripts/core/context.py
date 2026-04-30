from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class Context:
    now: datetime
    cwd: Path
    project_path: Optional[str]
    project_name: str
    git_branch: Optional[str]
    weather_summary: Optional[str] = None
    location_city: Optional[str] = None
    session_hours: float = 0.0

    @property
    def hour(self) -> int:
        return self.now.hour


def _run_git(cwd: Path, *args: str) -> Optional[str]:
    try:
        out = subprocess.check_output(
            ["git", *args],
            cwd=cwd,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        ).strip()
        return out or None
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        return None


def _detect_project(cwd: Path) -> tuple[Optional[str], str]:
    """Return (project_path, project_name).

    Priority per spec §5.4: git repo top-level (or remote-derived name) > cwd basename.
    """
    toplevel = _run_git(cwd, "rev-parse", "--show-toplevel")
    if toplevel:
        remote = _run_git(cwd, "remote", "get-url", "origin")
        if remote:
            # Strip .git suffix and pull the trailing path component.
            m = re.search(r"[:/]([^:/]+?)(?:\.git)?/?$", remote)
            if m:
                return toplevel, m.group(1)
        return toplevel, Path(toplevel).name
    return None, cwd.name


def gather(cwd: Optional[Path] = None, now: Optional[datetime] = None) -> Context:
    cwd = (cwd or Path.cwd()).resolve()
    now = now or datetime.now()
    project_path, project_name = _detect_project(cwd)
    git_branch = _run_git(cwd, "rev-parse", "--abbrev-ref", "HEAD") if project_path else None
    return Context(
        now=now,
        cwd=cwd,
        project_path=project_path,
        project_name=project_name,
        git_branch=git_branch,
    )
