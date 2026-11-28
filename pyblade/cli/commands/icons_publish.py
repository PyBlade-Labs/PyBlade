from pathlib import Path

from pyblade import icons
from pyblade.cli import BaseCommand


class Command(BaseCommand):
    """
    Copy Lucide icons into the project, to change them.

    A copy in the project's icons folder (templates/icons unless `paths.icons`
    says otherwise) is drawn instead of the icon PyBlade ships with, wherever
    the icon is written. Each copy says where it came from and under which
    licence, which a copy has to keep.

        pyblade icons:publish house menu
    """

    name = "icons:publish"
    aliases = ["publish:icons"]

    def config(self):
        self.add_argument("names", nargs=-1)
        self.add_flag("--force", "-f", help="Replace a copy that is already in the project")

    def handle(self, **kwargs):
        names = kwargs.get("names") or ()
        force = kwargs.get("force", False)
        folder = icons.folder()

        if folder is None:
            self.error("There is no icons folder to copy into.")
            self.tip("Say where it is with `icons` under [paths] in pyblade.toml.")
            return

        folder = Path(folder)

        for name in names:
            svg = icons.lucide_svg(name)

            if svg is None:
                close = icons.suggest(name)
                self.error(f"Lucide has no icon named '{name}'.")

                if close:
                    self.tip(f"Did you mean {' or '.join(close)}?")
                continue

            target = folder / f"{name}.svg"

            if target.exists() and not force:
                self.warning(f"{target} is already there and was left alone. Use --force to replace it.")
                continue

            folder.mkdir(parents=True, exist_ok=True)
            target.write_text(svg, encoding="utf-8")
            self.success(f"{name}: copied to {target}")
