"""Resolve writable and data paths relative to the application directory."""

from __future__ import annotations

import sys
from pathlib import Path


def application_directory() -> Path:
    """Return the directory containing the executable or the source project."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent

    entrypoint = Path(sys.argv[0] or sys.executable).expanduser().resolve()
    if entrypoint.name == "__main__.py":
        return entrypoint.parent.parent

    for directory in (entrypoint.parent, *entrypoint.parents):
        if (directory / "pyproject.toml").is_file() or (directory / "config.yaml").is_file():
            return directory

    return entrypoint.parent


def resolve_application_path(path: Path | str) -> Path:
    """Resolve relative paths beside the application executable."""
    candidate = Path(path).expanduser()
    if candidate.is_absolute():
        return candidate.resolve()
    return (application_directory() / candidate).resolve()
