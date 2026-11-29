from rich.console import Console
from rich.table import Table

from pyblade import ui
from pyblade.cli import BaseCommand

from ._ui import folder


class Command(BaseCommand):
    """
    List the PyBlade UI components, and which ones the project has.

        pyblade ui:list
    """

    name = "ui:list"

    def handle(self, **kwargs):
        target = folder()
        table = Table(title="PyBlade UI components", title_justify="left")
        table.add_column("Component", style="bold")
        table.add_column("Group")
        table.add_column("Description")
        table.add_column("In the project")

        states = {"added": "[green]added[/green]", "changed": "[yellow]changed[/yellow]", "missing": "[dim]-[/dim]"}
        count = 0

        for name, about in ui.registry().items():
            state = ui.state(name, target)
            count += state != "missing"
            title = name + (" [cyan](live)[/cyan]" if about["live"] else "")
            table.add_row(title, about["group"], about["description"], states[state])

        Console().print(table)
        self.line(f"{count} of {len(ui.registry())} in {target}. Add one with `pyblade ui:add <name>`.")
