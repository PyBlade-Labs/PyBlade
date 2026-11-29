"""What the `pyblade ui:*` commands share: where the project keeps the components and the theme."""

import os
from pathlib import Path

from pyblade import ui
from pyblade.cli import tailwind
from pyblade.config import config


def folder():
    """Where the project's PyBlade UI components are: components/ui unless paths.components says otherwise."""
    return Path(config.paths.components) / ui.FOLDER


def theme_path():
    return Path(config.ui.theme)


def stylesheet():
    """The project's Tailwind stylesheet, which imports the theme."""
    return Path(config.root) / tailwind.INPUT


def import_line(sheet, theme):
    """The @import that brings the theme into the stylesheet, relative to the stylesheet."""
    relative = Path(os.path.relpath(theme, sheet.parent)).as_posix()
    if not relative.startswith("."):
        relative = f"./{relative}"
    return f'@import "{relative}";'


def add_import(sheet, theme):
    """Import the theme into the stylesheet, right after Tailwind. Whether it had to be added."""
    text = sheet.read_text(encoding="utf-8")
    line = import_line(sheet, theme)
    if line in text:
        return False

    lines = text.splitlines(keepends=True)
    at = next((i + 1 for i, written in enumerate(lines) if written.strip().startswith('@import "tailwindcss"')), 0)
    lines.insert(at, line + "\n")
    sheet.write_text("".join(lines), encoding="utf-8")
    return True
