"""Icons, written in a template as <pb-icon:house /> and rendered as inline SVG.

The Lucide icons (https://lucide.dev) ship with PyBlade, in lucide.zip next to
this file: one entry per icon, holding what is inside its <svg>. The zip is
read one icon at a time, and an icon is kept once it has been read, so what no
template uses is never read at all. scripts/update_icons.py brings it up to
date, and LICENSE-LUCIDE is the licence the icons are distributed under.

A project may add icons of its own, or replace a Lucide one, with an SVG file
in its icons folder -- templates/icons unless `paths.icons` says otherwise --
which is looked at first:

    templates/icons/logo.svg    <pb-icon:logo />
    templates/icons/house.svg   <pb-icon:house />, in place of Lucide's

    from pyblade.icons import render_icon

    render_icon("house", {"size": "16", "color": "#fffeee", "class": "inline"})

What is rendered is markup, so nothing a template or a database hands over is
written out as it came: a name is only ever one made of lowercase letters,
digits and dashes, which is never a path anywhere else, and every attribute
value is escaped.
"""

import difflib
import json
import re
import threading
import zipfile
from functools import lru_cache
from html import escape
from pathlib import Path

from pyblade.config import config

#: Where the Lucide icons are, and the licence they come with
ARCHIVE = Path(__file__).resolve().parent / "lucide.zip"
LICENSE = Path(__file__).resolve().parent / "LICENSE-LUCIDE"

#: The root element every Lucide icon is drawn with
LUCIDE = {
    "xmlns": "http://www.w3.org/2000/svg",
    "width": "24",
    "height": "24",
    "viewBox": "0 0 24 24",
    "fill": "none",
    "stroke": "currentColor",
    "stroke-width": "2",
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
}

_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_ATTRIBUTE_NAME = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_.:-]*$")
_ROOT = re.compile(r"<svg\b([^>]*)>(.*)</svg>", re.S)
_ROOT_ATTRIBUTE = re.compile(r"""([a-zA-Z_:][a-zA-Z0-9_.:-]*)\s*=\s*(?:"([^"]*)"|'([^']*)')""")

# A zip read from several threads at once reads the same file; one at a time
_reading = threading.Lock()

# The icons of the project, by file and by when it was last changed, so that an
# icon edited while the server runs is the one rendered
_own_icons = {}


def is_name(name):
    """Whether something may be the name of an icon: lowercase letters, digits and dashes."""
    return isinstance(name, str) and _NAME.match(name) is not None


@lru_cache(maxsize=1)
def _archive():
    return zipfile.ZipFile(ARCHIVE)


@lru_cache(maxsize=1)
def _aliases():
    """The other names Lucide icons go by, each mapped to the one the icon is kept under.

    Lucide keeps the names it has renamed an icon from -- home is house -- and the
    zip keeps each drawing once.
    """
    try:
        with _reading:
            return json.loads(_archive().read("ALIASES"))
    except (KeyError, FileNotFoundError, ValueError):
        return {}


@lru_cache(maxsize=1024)
def _bundled(name):
    """What is inside the <svg> of a Lucide icon, or None if Lucide has none of that name."""
    kept_as = _aliases().get(name, name)

    try:
        with _reading:
            return _archive().read(f"{kept_as}.svg").decode("utf-8")
    except (KeyError, FileNotFoundError):
        return None


@lru_cache(maxsize=1)
def _bundled_names():
    try:
        with _reading:
            kept = {entry[: -len(".svg")] for entry in _archive().namelist() if entry.endswith(".svg")}
    except FileNotFoundError:
        return frozenset()

    return frozenset(kept | set(_aliases()))


def lucide_version():
    """The release of Lucide PyBlade ships with."""
    try:
        with _reading:
            return _archive().read("VERSION").decode("utf-8").strip()
    except (KeyError, FileNotFoundError):
        return None


def folder():
    """Where the project keeps icons of its own, which may not exist."""
    return config.paths.icons


def _own(name):
    """The SVG of an icon of the project's own, or None if it has none of that name."""
    place = folder()
    if place is None:
        return None

    path = Path(place) / f"{name}.svg"

    try:
        changed = path.stat().st_mtime_ns
    except OSError:
        return None

    key = str(path)
    cached = _own_icons.get(key)
    if cached is not None and cached[0] == changed:
        return cached[1]

    try:
        svg = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None

    _own_icons[key] = (changed, svg)

    return svg


def forget():
    """Forget the icons of the project that have been read, as a test changing them needs."""
    _own_icons.clear()


def names():
    """The names of every icon there is: Lucide's and the project's own."""
    found = set(_bundled_names())

    place = folder()
    if place is not None and Path(place).is_dir():
        found |= {path.stem for path in Path(place).glob("*.svg") if is_name(path.stem)}

    return found


def exists(name):
    """Whether there is an icon of that name."""
    return is_name(name) and (_own(name) is not None or _bundled(name) is not None)


def suggest(name, limit=3):
    """The names closest to one there is no icon for, for an error to offer."""
    if not isinstance(name, str):
        return []

    return difflib.get_close_matches(name.lower(), sorted(names()), n=limit, cutoff=0.6)


def _parts(name):
    """The attributes of the root element of an icon and what is inside it, or None."""
    own = _own(name)

    if own is not None:
        match = _ROOT.search(own)
        if match is None:
            return None

        root = {}
        for attribute, double, single in _ROOT_ATTRIBUTE.findall(match.group(1)):
            root[attribute] = double if double else single

        root.setdefault("xmlns", LUCIDE["xmlns"])

        return root, match.group(2)

    body = _bundled(name)
    if body is None:
        return None

    return {**LUCIDE, "class": f"lucide lucide-{name}"}, body


def render_icon(name, attributes=None):
    """The SVG of an icon, drawn with the attributes given, or None if there is no such icon.

    `size` is its width and height, and `color` what currentColor stands for in
    it -- what a Lucide icon draws its strokes with. A class is added to the
    one the icon has. Every other attribute is written on the <svg>, and one
    given True is written without a value. An icon is hidden from screen
    readers unless it is given a label.
    """
    if not is_name(name):
        return None

    parts = _parts(name)
    if parts is None:
        return None

    root, body = parts
    root = dict(root)
    given = dict(attributes or {})

    size = given.pop("size", None)
    if size not in (None, "", False):
        root["width"] = root["height"] = str(size)

    color = given.pop("color", None)
    if color not in (None, "", False):
        root["color"] = str(color)

    extra_class = given.pop("class", None)
    if extra_class not in (None, "", False, True):
        root["class"] = f"{root['class']} {extra_class}" if root.get("class") else str(extra_class)

    for attribute, value in given.items():
        if value is None or value is False or not isinstance(attribute, str):
            continue

        # Written on the element as it is named, so a name has to be one
        if not _ATTRIBUTE_NAME.match(attribute):
            continue

        root[attribute] = value

    # An icon says nothing a reader would miss, unless it is given words to say
    if not any(label in root for label in ("aria-label", "aria-labelledby", "aria-hidden")):
        root["aria-hidden"] = "true"

    written = "".join(
        f" {attribute}" if value is True else f' {attribute}="{escape(str(value), quote=True)}"'
        for attribute, value in root.items()
    )

    return f"<svg{written}>{body}</svg>"


def lucide_svg(name):
    """A Lucide icon as a file of its own, for a project to copy and change."""
    body = _bundled(name) if is_name(name) else None
    if body is None:
        return None

    written = "".join(f' {attribute}="{value}"' for attribute, value in LUCIDE.items())

    return (
        f"<!-- {name}, from Lucide {lucide_version() or ''} (https://lucide.dev). "
        "ISC License, Copyright (c) Lucide Icons and Contributors; "
        "some icons MIT License, Copyright (c) 2013-present Cole Bemis. -->\n"
        f'<svg{written} class="lucide lucide-{name}">{body}</svg>\n'
    )
