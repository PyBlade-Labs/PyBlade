"""Icons, written in a template as <pb-icon:house /> and rendered as inline SVG.

The Lucide icons ship with PyBlade, in a zip that is read one icon at a time:
an icon no template uses is never read. A project may add its own, or replace
one, by putting an SVG file in its icons folder, which is looked at first.

An icon whose name is written in the template is turned into its SVG once,
when the template is parsed. Only the attributes that may change between two
renderings -- :name, :color and :size -- are left for the rendering.
"""

import shutil
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

from pyblade import icons
from pyblade.config import config
from pyblade.engine.exceptions import DirectiveParsingError
from pyblade.engine.lexer import Lexer
from pyblade.engine.parser import Parser
from pyblade.engine.processor import TemplateProcessor


class IconTestCase(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)

        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(config.override({"paths.icons": str(self.folder)}))

        # What a project folder held in another test is no reason to answer here
        icons.forget()
        self.addCleanup(icons.forget)

        self.processor = TemplateProcessor()

    def own(self, name, svg):
        """An icon of the project's own, in its icons folder."""
        (self.folder / f"{name}.svg").write_text(svg, encoding="utf-8")

    def render(self, template, context=None):
        return self.processor.render(template, context or {})

    def parse(self, template):
        return Parser(Lexer(template).tokenize()).parse()


class TestRenderingAnIcon(IconTestCase):
    def test_a_bundled_icon_is_an_inline_svg(self):
        svg = icons.render_icon("house")

        self.assertTrue(svg.startswith("<svg "))
        self.assertIn("<path", svg)
        self.assertTrue(svg.endswith("</svg>"))

    def test_it_is_drawn_the_way_lucide_draws_it(self):
        svg = icons.render_icon("house")

        for attribute in (
            'viewBox="0 0 24 24"',
            'width="24"',
            'height="24"',
            'fill="none"',
            'stroke="currentColor"',
            'stroke-width="2"',
            'stroke-linecap="round"',
            'stroke-linejoin="round"',
        ):
            self.assertIn(attribute, svg)

    def test_it_says_which_icon_it_is(self):
        self.assertIn('class="lucide lucide-house"', icons.render_icon("house"))

    def test_it_is_hidden_from_screen_readers(self):
        self.assertIn('aria-hidden="true"', icons.render_icon("house"))

    def test_unless_it_is_given_a_label(self):
        svg = icons.render_icon("house", {"aria-label": "Home"})

        self.assertIn('aria-label="Home"', svg)
        self.assertNotIn("aria-hidden", svg)

    def test_a_size_is_its_width_and_height(self):
        svg = icons.render_icon("house", {"size": "32px"})

        self.assertIn('width="32px"', svg)
        self.assertIn('height="32px"', svg)
        self.assertNotIn("size=", svg)

    def test_a_color_is_what_currentColor_stands_for(self):
        svg = icons.render_icon("house", {"color": "#fffeee"})

        self.assertIn('color="#fffeee"', svg)
        self.assertIn('stroke="currentColor"', svg)

    def test_other_attributes_are_written_on_the_svg(self):
        self.assertIn('data-role="nav"', icons.render_icon("house", {"data-role": "nav"}))

    def test_a_class_is_added_to_its_own(self):
        self.assertIn('class="lucide lucide-house h-4 w-4"', icons.render_icon("house", {"class": "h-4 w-4"}))

    def test_what_an_attribute_holds_is_escaped(self):
        svg = icons.render_icon("house", {"color": '"><script>alert(1)</script>'})

        self.assertNotIn("<script>", svg)
        self.assertIn("&quot;&gt;&lt;script&gt;", svg)

    def test_an_attribute_whose_name_is_not_one_is_left_out(self):
        svg = icons.render_icon("house", {'onload="alert(1)" x': "1"})

        self.assertNotIn("onload", svg)

    def test_an_icon_there_is_none_of_is_nothing(self):
        self.assertIsNone(icons.render_icon("no-such-icon"))

    def test_a_name_that_is_not_one_is_never_looked_for(self):
        for name in ("../secret", "House", "house.svg", "<script>", "", None, 42):
            self.assertIsNone(icons.render_icon(name), name)

    def test_an_icon_lucide_knows_by_two_names_is_drawn_by_either(self):
        # Lucide keeps the names it has renamed: home is the house it was before
        body = icons.render_icon("house").split(">", 1)[1]

        self.assertEqual(icons.render_icon("home").split(">", 1)[1], body)
        self.assertIn("home", icons.names())

    def test_each_drawing_is_shipped_once(self):
        import zipfile

        with zipfile.ZipFile(icons.ARCHIVE) as archive:
            drawings = [archive.read(entry) for entry in archive.namelist() if entry.endswith(".svg")]

        self.assertEqual(len(drawings), len(set(drawings)))

    def test_the_closest_names_are_suggested(self):
        self.assertIn("house", icons.suggest("hous"))


class TestTheProjectsOwnIcons(IconTestCase):
    def test_an_icon_of_its_own_is_used(self):
        self.own("logo", '<svg viewBox="0 0 10 10"><circle r="4" /></svg>')

        self.assertIn('<circle r="4" />', icons.render_icon("logo"))

    def test_it_keeps_what_its_svg_says_of_itself(self):
        self.own("logo", '<svg viewBox="0 0 10 10" fill="red"><circle r="4" /></svg>')

        svg = icons.render_icon("logo")

        self.assertIn('viewBox="0 0 10 10"', svg)
        self.assertIn('fill="red"', svg)
        self.assertNotIn("stroke=", svg)

    def test_it_takes_a_size_and_a_color_like_any_other(self):
        self.own("logo", '<svg viewBox="0 0 10 10" width="10" height="10"><circle r="4" /></svg>')

        svg = icons.render_icon("logo", {"size": "48", "color": "blue"})

        self.assertIn('width="48"', svg)
        self.assertIn('height="48"', svg)
        self.assertNotIn('width="10"', svg)
        self.assertIn('color="blue"', svg)

    def test_it_takes_the_place_of_a_bundled_one_of_the_same_name(self):
        self.own("house", '<svg viewBox="0 0 24 24"><rect width="4" /></svg>')

        self.assertIn('<rect width="4" />', icons.render_icon("house"))

    def test_what_is_not_an_svg_in_the_folder_is_not_read(self):
        (self.folder / "house.png").write_bytes(b"\x89PNG")

        self.assertIn("<path", icons.render_icon("house"))

    def test_a_file_that_holds_no_svg_is_no_icon(self):
        self.own("broken", "not an svg at all")

        self.assertIsNone(icons.render_icon("broken"))

    def test_a_project_without_the_folder_has_the_bundled_icons(self):
        shutil.rmtree(self.folder)

        self.assertIsNotNone(icons.render_icon("house"))


class TestWritingAnIconInATemplate(IconTestCase):
    def test_its_name_after_a_colon(self):
        self.assertEqual(self.render("<pb-icon:house />"), icons.render_icon("house"))

    def test_the_short_tag(self):
        self.assertEqual(self.render("<pb-i:house />"), icons.render_icon("house"))

    def test_its_name_as_an_attribute(self):
        self.assertEqual(self.render('<pb-icon name="house" />'), icons.render_icon("house"))

    def test_its_name_read_from_the_context(self):
        rendered = self.render('<pb-icon :name="item.icon" />', {"item": {"icon": "house"}})

        self.assertEqual(rendered, icons.render_icon("house"))

    def test_with_a_size_and_a_color(self):
        rendered = self.render('<pb-icon:house color="#fffeee" size="24px" />')

        self.assertEqual(rendered, icons.render_icon("house", {"color": "#fffeee", "size": "24px"}))

    def test_with_a_size_and_a_color_read_from_the_context(self):
        rendered = self.render('<pb-i:house :color="tint" :size="big" />', {"tint": "red", "big": 48})

        self.assertEqual(rendered, icons.render_icon("house", {"color": "red", "size": "48"}))

    def test_with_attributes_of_its_own(self):
        rendered = self.render('<pb-icon:house class="h-4 w-4" aria-label="Home" />')

        self.assertEqual(rendered, icons.render_icon("house", {"class": "h-4 w-4", "aria-label": "Home"}))

    def test_an_attribute_written_without_a_value(self):
        self.assertIn(" focusable", self.render("<pb-icon:house focusable />"))

    def test_among_other_markup(self):
        rendered = self.render("<a href='/'><pb-i:house /> Home</a>")

        self.assertEqual(rendered, f"<a href='/'>{icons.render_icon('house')} Home</a>")

    def test_a_name_from_the_context_is_escaped_when_there_is_no_such_icon(self):
        rendered = self.render('<pb-icon :name="name" />', {"name": "--><script>"})

        self.assertNotIn("<script>", rendered)
        self.assertTrue(rendered.startswith("<!--"))

    def test_a_name_from_the_context_there_is_no_icon_for_leaves_a_comment(self):
        rendered = self.render('<pb-icon :name="name" />', {"name": "no-such-icon"})

        self.assertEqual(rendered, "<!-- pb-icon: no icon is named 'no-such-icon' -->")

    def test_a_color_from_the_context_is_escaped(self):
        rendered = self.render('<pb-icon:house :color="tint" />', {"tint": '"><script>'})

        self.assertNotIn("<script>", rendered)


class TestAnIconWrittenWrong(IconTestCase):
    def test_a_name_there_is_no_icon_for_says_what_was_meant(self):
        with self.assertRaises(DirectiveParsingError) as raised:
            self.parse("<pb-icon:hous />")

        self.assertIn("hous", str(raised.exception))
        self.assertIn("house", raised.exception.help)

    def test_an_icon_without_a_name(self):
        with self.assertRaises(DirectiveParsingError):
            self.parse('<pb-icon color="red" />')

    def test_another_attribute_cannot_be_read_from_the_context(self):
        with self.assertRaises(DirectiveParsingError) as raised:
            self.parse('<pb-icon:house :class="classes" />')

        self.assertIn(":class", str(raised.exception))

    def test_an_icon_holds_nothing(self):
        with self.assertRaises(DirectiveParsingError):
            self.parse("<pb-icon:house>Home</pb-icon:house>")


class TestWhenAnIconIsRead(IconTestCase):
    def test_a_name_written_in_the_template_is_read_once_when_it_is_parsed(self):
        nodes = self.parse('<pb-icon:house size="16" />')

        # Nothing is read from the zip when the template is rendered
        with mock.patch.object(icons, "_bundled", side_effect=AssertionError("read at render time")):
            rendered = "".join(node.render({}) for node in nodes)

        self.assertEqual(rendered, icons.render_icon("house", {"size": "16"}))

    def test_a_name_from_the_context_is_read_when_it_is_rendered(self):
        nodes = self.parse('<pb-icon :name="name" />')

        self.assertIn("<path", "".join(node.render({"name": "house"}) for node in nodes))
