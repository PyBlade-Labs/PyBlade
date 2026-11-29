import difflib

from pyblade import ui
from pyblade.cli import BaseCommand
from pyblade.config import config

from ._ui import folder, theme_path


class Command(BaseCommand):
    """
    Copy PyBlade UI components into the project, with the ones they need.

    They land in components/ui and are written <pb-ui.name>. A file you have
    changed is kept, unless --overwrite; see what changed with `pyblade ui:diff`.

        pyblade ui:add button card dialog
        pyblade ui:add --all --dry-run
    """

    name = "ui:add"

    def config(self):
        self.add_argument("names", required=False, nargs=-1)
        self.add_flag("--all", "-a", help="Add every component")
        self.add_flag("--dry-run", "-n", help="Say what would be copied, and copy nothing")
        self.add_flag("--overwrite", "-o", help="Replace the files you have changed")

    def handle(self, **kwargs):
        if config.path is None:
            self.error("This is not a PyBlade project: no pyblade.toml was found here or above.")
            return

        wanted = ui.names() if kwargs.get("all") else list(kwargs.get("names") or ())
        if not wanted:
            self.error("Say which components to add, as in [blue]pyblade ui:add button card[/blue], or use --all.")
            self.tip("See them all with [blue]pyblade ui:list[/blue].")
            return

        unknown = [name for name in wanted if not ui.exists(name)]
        for name in unknown:
            close = difflib.get_close_matches(name, ui.names(), n=3, cutoff=0.6)
            self.error(f"There is no component named '{name}'.")
            if close:
                self.tip(f"Did you mean {' or '.join(close)}?")
        if unknown:
            return

        dry_run = kwargs.get("dry_run", False)
        overwrite = kwargs.get("overwrite", False)
        target = folder()
        names = ui.resolve(wanted)
        added = kept = 0

        for name in names:
            needed = "" if name in wanted else " (needed by another)"
            for relative, text in ui.files(name).items():
                path = target / relative
                if path.is_file():
                    if path.read_text(encoding="utf-8") == text:
                        self.line(f"  {name}: {relative} is up to date{needed}")
                        continue
                    if not overwrite:
                        kept += 1
                        self.warning(f"{name}: kept {relative}, which the project changed (--overwrite replaces it).")
                        continue
                    verb = "would replace" if dry_run else "replaced"
                else:
                    verb = "would add" if dry_run else "added"

                if not dry_run:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(text, encoding="utf-8")
                added += 1
                self.success(f"{name}: {verb} {relative}{needed}", bold=False)

        if dry_run:
            self.info(f"Nothing was copied: {added} file(s) would be, into {target}.")
            return

        self.success(f"{added} file(s) copied into {target}." if added else "Everything was already there.")
        if kept:
            self.tip("See how your files differ with [blue]pyblade ui:diff <name>[/blue].")
        if any(ui.registry()[name]["live"] for name in names):
            self.tip("Live components need @pbscripts in your layout, before </body>.")
        if not theme_path().is_file():
            self.tip("They are drawn with the colours of a theme: write it with [blue]pyblade ui:init[/blue].")
