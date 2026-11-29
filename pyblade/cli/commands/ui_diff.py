import difflib

from rich.console import Console
from rich.markup import escape

from pyblade import ui
from pyblade.cli import BaseCommand

from ._ui import folder


class Command(BaseCommand):
    """
    Show how the project's copy of a component differs from PyBlade's, before you update it.

        pyblade ui:diff button
    """

    name = "ui:diff"

    def config(self):
        self.add_argument("name")

    def handle(self, **kwargs):
        name = kwargs.get("name")
        if not ui.exists(name):
            close = difflib.get_close_matches(name or "", ui.names(), n=3, cutoff=0.6)
            self.error(f"There is no component named '{name}'.")
            if close:
                self.tip(f"Did you mean {' or '.join(close)}?")
            return

        target = folder()
        if ui.state(name, target) == "missing":
            self.warning(f"{name} is not in the project.")
            self.tip(f"Add it with [blue]pyblade ui:add {name}[/blue].")
            return

        console = Console()
        differs = False

        for relative, text in ui.files(name).items():
            path = target / relative
            yours = path.read_text(encoding="utf-8") if path.is_file() else ""
            lines = list(
                difflib.unified_diff(
                    yours.splitlines(keepends=True),
                    text.splitlines(keepends=True),
                    fromfile=f"yours/{relative}",
                    tofile=f"pyblade/{relative}",
                )
            )
            if not lines:
                continue
            differs = True
            for line in lines:
                line = escape(line.rstrip("\n"))
                if line.startswith(("+++", "---")):
                    console.print(f"[bold]{line}[/bold]")
                elif line.startswith("+"):
                    console.print(f"[green]{line}[/green]")
                elif line.startswith("-"):
                    console.print(f"[red]{line}[/red]")
                elif line.startswith("@@"):
                    console.print(f"[cyan]{line}[/cyan]")
                else:
                    console.print(line)

        if differs:
            self.tip(f"Take PyBlade's with [blue]pyblade ui:add {name} --overwrite[/blue].")
        else:
            self.success(f"{name} is the same as PyBlade's.")
