from pyblade import ui
from pyblade.cli import BaseCommand
from pyblade.config import config

from ._ui import theme_path


class Command(BaseCommand):
    """
    List the themes of PyBlade UI, show the project's, or change it.

    What you wrote under the pyblade ui:custom line of theme.css is kept when
    the theme is written again.

        pyblade ui:theme list
        pyblade ui:theme show
        pyblade ui:theme set --base slate --color rose --radius 0.75rem
    """

    name = "ui:theme"

    def config(self):
        self.add_argument("action", required=False, default="show")
        self.add_option("--base", "-b", help="The greys: neutral, zinc, slate, stone or gray")
        self.add_option("--color", "-c", help="The primary colour")
        self.add_option("--radius", "-r", help="How round the corners are, as 0.625rem")

    def handle(self, **kwargs):
        action = kwargs.get("action") or "show"

        if action == "list":
            self.line(f"Bases:   {', '.join(ui.BASES)}")
            self.line(f"Colours: {', '.join(ui.COLORS)}")
            self.tip("Change the theme with [blue]pyblade ui:theme set --base slate --color rose[/blue].")
            return

        if config.path is None:
            self.error("This is not a PyBlade project: no pyblade.toml was found here or above.")
            return

        theme = theme_path()

        if action == "show":
            self.line(f"Base:   {config.ui.base}")
            self.line(f"Colour: {config.ui.color}")
            self.line(f"Radius: {config.ui.radius}")
            if theme.is_file():
                written = ui.read_theme(theme.read_text(encoding="utf-8"))
                self.line(f"Theme:  {theme}")
                if written and list(written) != [config.ui.base, config.ui.color, config.ui.radius]:
                    self.warning("theme.css was written for another theme. Write it again with `pyblade ui:theme set`.")
            else:
                self.warning(f"There is no {theme} yet.")
                self.tip("Write it with [blue]pyblade ui:init[/blue].")
            return

        if action != "set":
            self.error(f"'{action}' is not something ui:theme does: use list, show or set.")
            return

        base = kwargs.get("base") or config.ui.base
        color = kwargs.get("color") or config.ui.color
        radius = kwargs.get("radius") or config.ui.radius

        try:
            ui.check(base, color, radius)
        except ValueError as exc:
            self.error(str(exc))
            return

        existing = theme.read_text(encoding="utf-8") if theme.is_file() else ""
        theme.parent.mkdir(parents=True, exist_ok=True)
        theme.write_text(ui.rewrite_theme(existing, base, color, radius), encoding="utf-8")

        config.ui.base, config.ui.color, config.ui.radius = base, color, radius
        config.save()

        self.success(f"The theme is now base {base}, colour {color}, radius {radius}.")
        if not existing:
            self.tip("Import theme.css into your stylesheet, which [blue]pyblade ui:init[/blue] does for you.")
