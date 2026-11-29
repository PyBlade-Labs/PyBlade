"""PyBlade UI: components a project takes, rather than installs.

The components are templates, and the live ones a Python class beside their
template, in components/ next to this file. `pyblade ui:add` copies them into
the project's components folder, under ui/, where they are written
<pb-ui.button>; from then on they are the project's own. registry.json says
what each one is, and which others it needs to work.

They are drawn with a few colours named after daisyUI's -- base-100, base-200
and base-300 for surfaces, base-content for text, and primary, secondary,
neutral, info, success, warning and error, each with a -content colour for
what is written on it -- which `pyblade ui:init` and `pyblade ui:theme set`
write to the project's theme.css, for a base (the greys) and a colour.

    from pyblade import ui

    ui.resolve(["dropdown-menu"])   # ['dropdown-menu', 'dropdown-item', 'dropdown-label', 'separator']
    ui.theme_css("zinc", "blue")    # the text of a theme.css
"""

import json
import re
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMPONENTS = HERE / "components"
REGISTRY = HERE / "registry.json"

#: Where in the project's components folder the components are copied
FOLDER = "ui"

#: What separates the theme PyBlade writes from what the project adds below it
MARKER = "/* pyblade ui:custom -- everything below this line is kept when the theme is written again */"


@lru_cache(maxsize=1)
def registry():
    """Every component, by name: its title, group, description, whether it is live, and what it requires."""
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def names():
    """The names of the components, in the order of the registry."""
    return list(registry())


def exists(name):
    return name in registry()


def resolve(wanted):
    """The components wanted and every one they require, each once, in the order they are needed."""
    found = []

    def visit(name):
        if name in found:
            return
        found.append(name)
        for required in registry()[name].get("requires", []):
            visit(required)

    for name in wanted:
        visit(name)

    return found


def _stem(name):
    """The file name of a component: <pb-ui.button-group> is button_group.html."""
    return name.replace("-", "_")


def files(name):
    """The files of a component, as paths relative to the ui folder, mapped to their text.

    A component is a template, button.html, or, when it is live, a directory
    holding its class and its template, combobox/combobox.py and .html.
    """
    stem = _stem(name)
    single = COMPONENTS / f"{stem}.html"
    if single.is_file():
        return {Path(f"{stem}.html"): single.read_text(encoding="utf-8")}

    directory = COMPONENTS / stem
    return {
        Path(stem) / path.name: path.read_text(encoding="utf-8")
        for path in sorted(directory.iterdir())
        if path.is_file() and path.suffix in (".py", ".html")
    }


def state(name, folder):
    """Whether a component is in the project, as `added`, `changed` (by the project) or `missing`."""
    folder = Path(folder)
    found = changed = False

    for relative, text in files(name).items():
        target = folder / relative
        if target.is_file():
            found = True
            if target.read_text(encoding="utf-8") != text:
                changed = True
        elif found:
            changed = True

    if not found:
        return "missing"
    return "changed" if changed else "added"


# --------------------------------------------------------------------------
# Themes
# --------------------------------------------------------------------------

#: The greys of a theme, from Tailwind's palettes, in OKLCH: what the light and
#: the dark theme draw the page, cards, borders and text with.
BASES = {
    "neutral": {
        "50": "0.985 0 0",
        "200": "0.922 0 0",
        "800": "0.269 0 0",
        "900": "0.205 0 0",
        "950": "0.145 0 0",
    },
    "zinc": {
        "50": "0.985 0 0",
        "200": "0.92 0.004 286.32",
        "800": "0.274 0.006 286.033",
        "900": "0.21 0.006 285.885",
        "950": "0.141 0.005 285.823",
    },
    "slate": {
        "50": "0.984 0.003 247.858",
        "200": "0.929 0.013 255.508",
        "800": "0.279 0.041 260.031",
        "900": "0.208 0.042 265.755",
        "950": "0.129 0.042 264.695",
    },
    "stone": {
        "50": "0.985 0.001 106.423",
        "200": "0.923 0.003 48.717",
        "800": "0.268 0.007 34.298",
        "900": "0.216 0.006 56.043",
        "950": "0.147 0.004 49.25",
    },
    "gray": {
        "50": "0.985 0.002 247.839",
        "200": "0.928 0.006 264.531",
        "800": "0.278 0.033 256.848",
        "900": "0.21 0.034 264.665",
        "950": "0.13 0.028 261.692",
    },
}

#: The primary colour of a theme: in the light theme, in the dark one, and the
#: colour of what is written on it. None stands for the base's own text colour.
COLORS = {
    "neutral": None,
    "blue": ("0.546 0.245 262.881", "0.623 0.214 259.815", "0.985 0 0"),
    "green": ("0.627 0.194 149.214", "0.723 0.219 149.579", "0.985 0 0"),
    "violet": ("0.541 0.281 293.009", "0.606 0.25 292.717", "0.985 0 0"),
    "rose": ("0.586 0.253 17.585", "0.645 0.246 16.439", "0.985 0 0"),
    "red": ("0.577 0.245 27.325", "0.637 0.237 25.331", "0.985 0 0"),
    "orange": ("0.646 0.222 41.116", "0.705 0.213 47.604", "0.985 0 0"),
    "yellow": ("0.795 0.184 86.047", "0.852 0.199 91.936", "0.21 0.006 285.885"),
}

#: The colours that are the same whatever the base and the primary colour
STATUS = {
    "secondary": ("0.769 0.188 70.08", "0.21 0 0"),
    "info": ("0.685 0.169 237.323", "0.985 0 0"),
    "success": ("0.696 0.17 162.48", "0.21 0 0"),
    "warning": ("0.769 0.188 70.08", "0.21 0 0"),
    "error": ("0.637 0.237 25.331", "0.985 0 0"),
}

#: Every colour a component is drawn with
TOKENS = [
    "base-100",
    "base-200",
    "base-300",
    "base-content",
    "primary",
    "primary-content",
    "secondary",
    "secondary-content",
    "neutral",
    "neutral-content",
    "info",
    "info-content",
    "success",
    "success-content",
    "warning",
    "warning-content",
    "error",
    "error-content",
]

_RADIUS = re.compile(r"^(\d+(\.\d+)?(rem|px|em)|0)$")


def is_radius(value):
    return isinstance(value, str) and _RADIUS.match(value) is not None


def _colours(base, color, dark):
    grey = BASES[base]
    values = {
        "base-100": grey["950"] if dark else "1 0 0",
        "base-200": grey["900"] if dark else grey["50"],
        "base-300": grey["800"] if dark else grey["200"],
        "base-content": grey["50"] if dark else grey["950"],
        "neutral": grey["200"] if dark else grey["900"],
        "neutral-content": grey["900"] if dark else grey["50"],
    }

    primary = COLORS[color]
    if primary is None:
        values["primary"], values["primary-content"] = values["neutral"], values["neutral-content"]
    else:
        values["primary"] = primary[1] if dark else primary[0]
        values["primary-content"] = primary[2]

    for name, (value, content) in STATUS.items():
        values[name], values[f"{name}-content"] = value, content

    return values


def check(base, color, radius):
    """Say what is wrong with a theme, by raising ValueError, if anything is."""
    if base not in BASES:
        raise ValueError(f"There is no base named '{base}'. Pick one of {', '.join(BASES)}.")
    if color not in COLORS:
        raise ValueError(f"There is no colour named '{color}'. Pick one of {', '.join(COLORS)}.")
    if not is_radius(radius):
        raise ValueError(f"'{radius}' is not a radius. Write one as 0.625rem or 10px.")


def theme_css(base="zinc", color="blue", radius="0.625rem"):
    """The theme PyBlade writes: its colours in light and dark, and its radius.

    The dark theme is the one of a page whose <html> has the class dark, or
    data-theme="dark".
    """
    check(base, color, radius)
    light, dark = _colours(base, color, False), _colours(base, color, True)

    def block(values):
        return "\n".join(f"  --ui-{token}: oklch({values[token]});" for token in TOKENS)

    mapping = "\n".join(f"  --color-{token}: var(--ui-{token});" for token in TOKENS)

    return (
        f"/* PyBlade UI theme: base {base}, colour {color}, radius {radius}.\n"
        "   Written by pyblade ui:init; change it with `pyblade ui:theme set`. */\n\n"
        "@custom-variant dark (&:where(.dark, .dark *, [data-theme=dark], [data-theme=dark] *));\n\n"
        f"@theme inline {{\n{mapping}\n"
        "  --radius-md: calc(var(--ui-radius) - 2px);\n"
        "  --radius-lg: var(--ui-radius);\n"
        "  --radius-xl: calc(var(--ui-radius) + 4px);\n"
        "  --radius-2xl: calc(var(--ui-radius) + 8px);\n"
        "}\n\n"
        f":root {{\n  --ui-radius: {radius};\n{block(light)}\n}}\n\n"
        f'.dark, [data-theme="dark"] {{\n{block(dark)}\n}}\n\n'
        f"{MARKER}\n"
    )


def rewrite_theme(existing, base, color, radius):
    """A theme written again, keeping what the project wrote below the marker."""
    written = theme_css(base, color, radius)
    if existing and MARKER in existing:
        written += existing.split(MARKER, 1)[1].lstrip("\n")
    return written


def read_theme(text):
    """The base, colour and radius a theme.css says it was written with, or None."""
    match = re.search(r"PyBlade UI theme: base (\S+), colour (\S+), radius (\S+)\.", text or "")
    return match.groups() if match else None
