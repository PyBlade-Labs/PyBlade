"""`pyblade ui:*`: PyBlade UI's components, copied into a project, and its theme.

ui:init writes the theme and imports it into the stylesheet; ui:add copies
components with the ones they need, keeping a file the project changed;
ui:list and ui:diff say what the project has; ui:theme lists, shows and
changes the theme, keeping what the project wrote under its marker.
"""

import importlib
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from click.testing import CliRunner

from pyblade import ui
from pyblade.config import config


def _command(module):
    return importlib.import_module(f"pyblade.cli.commands.{module}").Command.create_click_command()


class InAProject(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        (self.root / "pyblade.toml").write_text('[project]\nname = "demo"\n')
        (self.root / "static/css").mkdir(parents=True)
        (self.root / "static/css/tailwind.css").write_text('@import "tailwindcss";\n\n@source "../../templates";\n')

        # Cleanups run last first: back to where we were, then read the config there
        self.addCleanup(config.reload)
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(self.root)
        config.reload()

    def run_command(self, module, *arguments):
        result = CliRunner().invoke(_command(module), list(arguments))
        self.assertEqual(result.exit_code, 0, result.output)
        return result.output

    @property
    def components(self):
        return self.root / "components" / "ui"


class TestRegistry(unittest.TestCase):
    def test_every_component_has_its_files(self):
        for name in ui.names():
            with self.subTest(name=name):
                self.assertTrue(ui.files(name))

    def test_what_a_component_requires_comes_with_it(self):
        self.assertEqual(
            ui.resolve(["dropdown-menu"]), ["dropdown-menu", "dropdown-item", "dropdown-label", "separator"]
        )

    def test_a_component_required_twice_comes_once(self):
        self.assertEqual(ui.resolve(["separator", "dropdown-menu"]).count("separator"), 1)

    def test_a_theme_for_every_base_and_colour(self):
        for base in ui.BASES:
            for color in ui.COLORS:
                css = ui.theme_css(base, color)
                for token in ui.TOKENS:
                    self.assertIn(f"--color-{token}: var(--ui-{token});", css)

    def test_a_theme_says_what_it_was_written_with(self):
        self.assertEqual(ui.read_theme(ui.theme_css("stone", "violet", "1rem")), ("stone", "violet", "1rem"))

    def test_an_unknown_base_colour_or_radius_is_refused(self):
        for arguments in (("pink", "blue", "1rem"), ("zinc", "teal", "1rem"), ("zinc", "blue", "big")):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                ui.theme_css(*arguments)


class TestInit(InAProject):
    def test_it_writes_the_theme_and_imports_it_after_tailwind(self):
        self.run_command("ui_init", "--base", "slate", "--color", "rose")

        theme = (self.root / "static/css/theme.css").read_text()
        self.assertEqual(ui.read_theme(theme), ("slate", "rose", "0.625rem"))
        lines = (self.root / "static/css/tailwind.css").read_text().splitlines()
        self.assertEqual(lines[:2], ['@import "tailwindcss";', '@import "./theme.css";'])

    def test_it_remembers_the_theme_in_pyblade_toml(self):
        self.run_command("ui_init", "--base", "slate", "--color", "rose")

        written = (self.root / "pyblade.toml").read_text()
        self.assertIn('base = "slate"', written)
        self.assertIn('color = "rose"', written)

    def test_running_it_again_imports_the_theme_once(self):
        self.run_command("ui_init")
        self.run_command("ui_init")

        self.assertEqual((self.root / "static/css/tailwind.css").read_text().count("theme.css"), 1)

    def test_an_unknown_colour_writes_nothing(self):
        output = self.run_command("ui_init", "--color", "teal")

        self.assertIn("no colour named 'teal'", output)
        self.assertFalse((self.root / "static/css/theme.css").exists())


class TestAdd(InAProject):
    def test_a_component_is_copied_with_what_it_requires(self):
        self.run_command("ui_add", "dropdown-menu")

        self.assertEqual(
            sorted(path.name for path in self.components.iterdir()),
            ["dropdown_item.html", "dropdown_label.html", "dropdown_menu.html", "separator.html"],
        )

    def test_a_live_component_is_copied_with_its_class(self):
        self.run_command("ui_add", "combobox")

        self.assertTrue((self.components / "combobox/combobox.py").is_file())
        self.assertTrue((self.components / "combobox/combobox.html").is_file())

    def test_a_file_the_project_changed_is_kept(self):
        self.run_command("ui_add", "badge")
        (self.components / "badge.html").write_text("mine")

        output = self.run_command("ui_add", "badge")

        self.assertIn("which the project changed", output)
        self.assertEqual((self.components / "badge.html").read_text(), "mine")

    def test_overwrite_replaces_it(self):
        self.run_command("ui_add", "badge")
        (self.components / "badge.html").write_text("mine")

        self.run_command("ui_add", "badge", "--overwrite")

        self.assertEqual(ui.state("badge", self.components), "added")

    def test_a_dry_run_copies_nothing(self):
        output = self.run_command("ui_add", "--all", "--dry-run")

        self.assertIn("would add", output)
        self.assertFalse(self.components.exists())

    def test_all_copies_every_component(self):
        self.run_command("ui_add", "--all")

        for name in ui.names():
            self.assertEqual(ui.state(name, self.components), "added", name)

    def test_an_unknown_name_is_refused_with_a_suggestion(self):
        output = self.run_command("ui_add", "buton")

        self.assertIn("no component named 'buton'", output)
        self.assertIn("button", output)
        self.assertFalse(self.components.exists())


class TestListAndDiff(InAProject):
    def test_list_says_which_are_in_the_project(self):
        self.run_command("ui_add", "badge")

        output = self.run_command("ui_list")

        self.assertIn("1 of", output)

    def test_diff_shows_what_the_project_changed(self):
        self.run_command("ui_add", "kbd")
        path = self.components / "kbd.html"
        path.write_text(path.read_text().replace("rounded-md", "rounded-full"))

        output = self.run_command("ui_diff", "kbd")

        self.assertIn("rounded-full", output)
        self.assertIn("rounded-md", output)

    def test_diff_of_an_untouched_component(self):
        self.run_command("ui_add", "kbd")

        self.assertIn("same as PyBlade's", self.run_command("ui_diff", "kbd"))

    def test_diff_of_a_component_not_added(self):
        self.assertIn("not in the project", self.run_command("ui_diff", "kbd"))


class TestTheme(InAProject):
    def test_list_names_the_bases_and_colours(self):
        output = self.run_command("ui_theme", "list")

        for name in [*ui.BASES, *ui.COLORS]:
            self.assertIn(name, output)

    def test_set_writes_the_theme_again_and_keeps_what_the_project_added(self):
        self.run_command("ui_init")
        theme = self.root / "static/css/theme.css"
        theme.write_text(theme.read_text() + ".brand { color: red; }\n")

        self.run_command("ui_theme", "set", "--color", "green", "--radius", "1rem")

        written = theme.read_text()
        self.assertEqual(ui.read_theme(written), ("zinc", "green", "1rem"))
        self.assertTrue(written.endswith(".brand { color: red; }\n"))

    def test_show_says_what_the_theme_is(self):
        self.run_command("ui_init", "--color", "violet")

        self.assertIn("violet", self.run_command("ui_theme", "show"))
