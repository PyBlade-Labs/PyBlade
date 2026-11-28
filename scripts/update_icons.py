"""Bring the Lucide icons PyBlade ships with up to date.

    uv run python scripts/update_icons.py           # the latest release
    uv run python scripts/update_icons.py 0.460.0   # a given one

Reads the npm package lucide-static, which holds one SVG file per icon, and
writes what PyBlade reads at render time:

    pyblade/icons/lucide.zip      one entry per icon, holding what is inside its <svg>
    pyblade/icons/LICENSE-LUCIDE  the licence the icons are distributed under

Only what is inside each <svg> is kept: every Lucide icon has the same root
element, which PyBlade writes itself with the size and color asked for. The
version is kept in the zip as VERSION, for `pyblade icons:publish` to say which
release an icon was copied from.

Lucide keeps the names it has renamed an icon from, as copies of it: home is
house. Each drawing is kept once, and ALIASES maps every other name it goes by
to the one it is kept under. An entry costs about as much as what it holds, so
this is a good part of what the zip weighs.
"""

import io
import json
import re
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

REGISTRY = "https://registry.npmjs.org/lucide-static/{version}"
ICONS = Path(__file__).resolve().parent.parent / "pyblade" / "icons"

_INNER = re.compile(r"<svg\b[^>]*>(.*)</svg>", re.S)
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_NAME = re.compile(r"^[a-z0-9-]+$")


def _get(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def inner(svg):
    """What is inside the root <svg> of an icon, with comments and the space between tags dropped."""
    match = _INNER.search(_COMMENT.sub("", svg))
    if match is None:
        return None

    return re.sub(r">\s+<", "><", match.group(1).strip())


def update(version="latest"):
    meta = json.loads(_get(REGISTRY.format(version=version)))
    archive = _get(meta["dist"]["tarball"])

    written = 0
    licence = None

    # Each drawing, and the name it was first kept under
    kept = {}
    aliases = {}

    with (
        tarfile.open(fileobj=io.BytesIO(archive)) as tar,
        zipfile.ZipFile(ICONS / "lucide.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as icons,
    ):
        for member in tar.getmembers():
            if not member.isfile():
                continue

            if member.name == "package/LICENSE":
                licence = tar.extractfile(member).read().decode()
                continue

            if not (member.name.startswith("package/icons/") and member.name.endswith(".svg")):
                continue

            name = member.name.rsplit("/", 1)[1][: -len(".svg")]

            # A name is what a template writes it as, and what a file is read by
            if not _NAME.match(name):
                continue

            body = inner(tar.extractfile(member).read().decode())
            if body is None:
                continue

            written += 1

            if body in kept:
                aliases[name] = kept[body]
                continue

            kept[body] = name
            icons.writestr(f"{name}.svg", body)

        icons.writestr("ALIASES", json.dumps(aliases, sort_keys=True, separators=(",", ":")))
        icons.writestr("VERSION", meta["version"])

    if licence is None:
        raise SystemExit("lucide-static came without a LICENSE: the icons cannot be shipped without one.")

    (ICONS / "LICENSE-LUCIDE").write_text(licence)

    return meta["version"], written


if __name__ == "__main__":
    version, written = update(sys.argv[1] if len(sys.argv) > 1 else "latest")
    print(f"Lucide {version}: {written} icons")
