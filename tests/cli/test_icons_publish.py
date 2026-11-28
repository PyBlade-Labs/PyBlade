"""`pyblade icons:publish`, which copies Lucide icons into the project to change them.

An icon copied into the project's icons folder is looked at before the one
PyBlade ships with, so changing the copy changes the icon everywhere it is
written. The copy says where it came from and under which licence.
"""

import importlib
import shutil
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path

from click.testing import CliRunner

from pyblade import icons
from pyblade.config import config

icons_publish = importlib.import_module("pyblade.cli.commands.icons_publish")


class TestPublishingIcons(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp()) / "icons"
        self.addCleanup(shutil.rmtree, self.folder.parent, ignore_errors=True)

        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(config.override({"paths.icons": str(self.folder)}))

        icons.forget()
        self.addCleanup(icons.forget)

    def publish(self, *arguments):
        return CliRunner().invoke(icons_publish.Command.create_click_command(), list(arguments))

    def test_an_icon_is_copied_into_the_project(self):
        result = self.publish("house")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertTrue((self.folder / "house.svg").is_file())

    def test_several_at_once(self):
        self.publish("house", "menu")

        self.assertEqual(sorted(path.name for path in self.folder.iterdir()), ["house.svg", "menu.svg"])

    def test_the_copy_is_a_whole_svg(self):
        self.publish("house")

        svg = (self.folder / "house.svg").read_text()

        self.assertIn('<svg xmlns="http://www.w3.org/2000/svg"', svg)
        self.assertIn('viewBox="0 0 24 24"', svg)

    def test_it_says_where_it_came_from_and_under_which_licence(self):
        self.publish("house")

        svg = (self.folder / "house.svg").read_text()

        self.assertIn("Lucide", svg)
        self.assertIn("ISC License", svg)

    def test_the_copy_is_what_is_rendered_from_then_on(self):
        self.publish("house")
        copy = self.folder / "house.svg"
        copy.write_text(copy.read_text().replace("<path", '<path data-changed="yes"', 1))

        self.assertIn('data-changed="yes"', icons.render_icon("house"))

    def test_a_copy_already_there_is_left_alone(self):
        self.folder.mkdir(parents=True)
        (self.folder / "house.svg").write_text("<svg>mine</svg>")

        self.publish("house")

        self.assertEqual((self.folder / "house.svg").read_text(), "<svg>mine</svg>")

    def test_unless_it_is_asked_to_replace_it(self):
        self.folder.mkdir(parents=True)
        (self.folder / "house.svg").write_text("<svg>mine</svg>")

        self.publish("house", "--force")

        self.assertIn("Lucide", (self.folder / "house.svg").read_text())

    def test_a_name_lucide_has_no_icon_for_says_what_was_meant(self):
        result = self.publish("hous")

        self.assertIn("house", result.output)
        self.assertFalse((self.folder / "hous.svg").exists())

    def test_a_name_that_is_not_one_is_never_written(self):
        result = self.publish("../escape")

        self.assertFalse((self.folder.parent / "escape.svg").exists())
        self.assertIn("escape", result.output)

    def test_it_is_a_command_pyblade_knows(self):
        from pyblade.cli import main

        result = CliRunner().invoke(main.cli, ["icons:publish", "--help"])

        self.assertEqual(result.exit_code, 0, result.output)
