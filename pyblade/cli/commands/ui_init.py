from pyblade import ui
from pyblade.cli import BaseCommand
from pyblade.config import config

from ._ui import add_import, folder, import_line, stylesheet, theme_path


class Command(BaseCommand):
    """
    Set PyBlade UI up in the project: write its theme and import it into the stylesheet.

    The theme is the colours the components are drawn with, for a base (the
    greys) and a colour; see `pyblade ui:theme list`. Then add components with
    `pyblade ui:add`.

        pyblade ui:init --base zinc --color blue --radius 0.625rem
    """

    name = "ui:init"

    def config(self):
        self.add_option("--base", "-b", help="The greys: neutral, zinc, slate, stone or gray")
        self.add_option(
            "--color", "-c", help="The primary colour: neutral, blue, green, violet, rose, red, orange or yellow"
        )
        self.add_option("--radius", "-r", help="How round the corners are, as 0.625rem")

    def handle(self, **kwargs):
        if config.path is None:
            self.error("This is not a PyBlade project: no pyblade.toml was found here or above.")
            self.tip("Start one with [blue]pyblade init[/blue].")
            return

        base = kwargs.get("base") or config.ui.base
        color = kwargs.get("color") or config.ui.color
        radius = kwargs.get("radius") or config.ui.radius

        try:
            ui.check(base, color, radius)
        except ValueError as exc:
            self.error(str(exc))
            return

        theme = theme_path()
        existing = theme.read_text(encoding="utf-8") if theme.is_file() else ""
        theme.parent.mkdir(parents=True, exist_ok=True)
        theme.write_text(ui.rewrite_theme(existing, base, color, radius), encoding="utf-8")
        self.success(f"Wrote the theme to {theme}: base {base}, colour {color}, radius {radius}.", bold=False)

        sheet = stylesheet()
        if sheet.is_file():
            if add_import(sheet, theme):
                self.success(f"Imported it into {sheet}.", bold=False)
        else:
            self.warning(f"There is no {sheet} to import the theme into.")
            self.tip(
                f"Set Tailwind up with [blue]pyblade tailwind:config[/blue], "
                f"or add {import_line(sheet, theme)} to your stylesheet."
            )

        config.ui.base, config.ui.color, config.ui.radius = base, color, radius
        config.save()

        folder().mkdir(parents=True, exist_ok=True)
        self.success("PyBlade UI is set up.")
        self.tip(
            "Add components with [blue]pyblade ui:add button card[/blue]; list them with [blue]pyblade ui:list[/blue]."
        )
