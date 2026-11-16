"""The filters a template can apply to a value, written as {{ value.filter(args) }}.

They follow the ones Django ships, minus those that are plain Python string
methods already, and those that only make sense inside Django itself.
"""

import unittest
from datetime import date, datetime, timedelta

from pyblade.engine.contexts import SafeString
from pyblade.engine.filters import filters
from pyblade.engine.processor import TemplateProcessor


def apply(name, value, *args, **kwargs):
    return filters.get(name)(value, *args, **kwargs)


def render(template, **context):
    return TemplateProcessor().render(template, context)


class TestEveryFilterIsThere(unittest.TestCase):
    def test_the_ones_django_has_are_registered(self):
        wanted = """
            capfirst cut slice wordcount wordwrap linebreaks linebreaksbr striptags escape force_escape
            escapeseq safe safeseq urlencode urlize urlizetrunc addslashes truncatechars truncatewords
            stringformat make_list random floatformat filesizeformat pluralize divisibleby default
            default_if_none yesno dictsort dictsortreversed date time timesince timeuntil
        """.split()

        self.assertEqual([name for name in wanted if not filters.has(name)], [])


class TestEscaping(unittest.TestCase):
    def test_safe_displays_markup_as_it_is_in_double_braces(self):
        self.assertEqual(render("{{ html.safe }}", html="<b>x</b>"), "<b>x</b>")

    def test_without_it_markup_is_escaped(self):
        self.assertEqual(render("{{ html }}", html="<b>x</b>"), "&lt;b&gt;x&lt;/b&gt;")

    def test_escape_displays_escaped_in_unescaped_braces(self):
        self.assertEqual(render("{!! html.escape !!}", html="<b>x</b>"), "&lt;b&gt;x&lt;/b&gt;")

    def test_escape_is_not_escaped_a_second_time(self):
        self.assertEqual(render("{{ html.escape }}", html="<b>"), "&lt;b&gt;")

    def test_escaping_what_is_escaped_already_changes_nothing(self):
        self.assertEqual(str(apply("escape", apply("escape", "<"))), "&lt;")

    def test_safe_is_a_marker_not_a_conversion(self):
        # What was written as &lt; stays that, instead of becoming <
        self.assertEqual(str(apply("safe", "&lt;")), "&lt;")

    def test_a_filter_that_returns_plain_text_makes_it_data_again(self):
        self.assertEqual(render("{{ html.safe.capfirst }}", html="<b>x</b>"), "&lt;b&gt;x&lt;/b&gt;")

    def test_force_escape_escapes(self):
        self.assertEqual(str(apply("force_escape", "<&>")), "&lt;&amp;&gt;")

    def test_escapeseq_escapes_each_item(self):
        self.assertEqual([str(item) for item in apply("escapeseq", ["<", "&"])], ["&lt;", "&amp;"])

    def test_safeseq_marks_each_item(self):
        self.assertTrue(all(isinstance(item, SafeString) for item in apply("safeseq", ["<", "&"])))

    def test_none_is_nothing(self):
        self.assertEqual(str(apply("escape", None)), "")


class TestText(unittest.TestCase):
    def test_capfirst(self):
        self.assertEqual(apply("capfirst", "hello world"), "Hello world")
        self.assertEqual(apply("capfirst", ""), "")

    def test_cut(self):
        self.assertEqual(apply("cut", "a b c", " "), "abc")

    def test_slice(self):
        self.assertEqual(apply("slice", "abcdef", ":2"), "ab")
        self.assertEqual(apply("slice", [1, 2, 3, 4], "1:3"), [2, 3])
        self.assertEqual(apply("slice", [1, 2, 3, 4], "::2"), [1, 3])

    def test_slice_with_a_bad_argument_gives_the_value_back(self):
        self.assertEqual(apply("slice", "abc", "x"), "abc")

    def test_wordcount(self):
        self.assertEqual(apply("wordcount", "one two  three"), 3)

    def test_wordwrap(self):
        self.assertEqual(apply("wordwrap", "one two three four", 9), "one two\nthree\nfour")

    def test_wordwrap_does_not_cut_a_long_word(self):
        self.assertEqual(apply("wordwrap", "extraordinary", 5), "extraordinary")

    def test_addslashes(self):
        self.assertEqual(apply("addslashes", 'I\'m "here" \\'), 'I\\\'m \\"here\\" \\\\')

    def test_urlencode(self):
        self.assertEqual(apply("urlencode", "a b&c/d"), "a%20b%26c/d")
        self.assertEqual(apply("urlencode", "a/b", ""), "a%2Fb")

    def test_striptags(self):
        self.assertEqual(apply("striptags", "<p>Hello <b>world</b></p>"), "Hello world")

    def test_striptags_leaves_nothing_of_a_tag_hidden_in_another(self):
        self.assertNotIn("<", apply("striptags", "<scr<b>ipt>x"))

    def test_make_list(self):
        self.assertEqual(apply("make_list", "abc"), ["a", "b", "c"])
        self.assertEqual(apply("make_list", 123), ["1", "2", "3"])

    def test_stringformat(self):
        self.assertEqual(apply("stringformat", 5, "03d"), "005")
        self.assertEqual(apply("stringformat", 3.14159, ".2f"), "3.14")

    def test_stringformat_with_a_bad_format_is_empty(self):
        self.assertEqual(apply("stringformat", "x", "d"), "")


class TestTruncating(unittest.TestCase):
    def test_truncatechars_counts_the_ellipsis(self):
        self.assertEqual(apply("truncatechars", "Hello world", 8), "Hello w…")

    def test_truncatechars_leaves_a_short_value(self):
        self.assertEqual(apply("truncatechars", "Hello", 8), "Hello")

    def test_truncatewords(self):
        self.assertEqual(apply("truncatewords", "one two three four", 2), "one two …")

    def test_truncatewords_leaves_a_short_value(self):
        self.assertEqual(apply("truncatewords", "one two", 2), "one two")


class TestHtmlOutput(unittest.TestCase):
    def test_linebreaksbr(self):
        self.assertEqual(str(apply("linebreaksbr", "a\nb")), "a<br>b")

    def test_linebreaks_makes_paragraphs(self):
        self.assertEqual(str(apply("linebreaks", "a\nb\n\nc")), "<p>a<br>b</p>\n\n<p>c</p>")

    def test_the_text_is_escaped_first(self):
        self.assertEqual(str(apply("linebreaksbr", "<i>\nx")), "&lt;i&gt;<br>x")
        self.assertEqual(str(apply("linebreaks", "<i>")), "<p>&lt;i&gt;</p>")

    def test_it_is_displayed_as_markup(self):
        self.assertEqual(render("{{ text.linebreaksbr }}", text="a\nb"), "a<br>b")

    def test_urlize_a_url(self):
        self.assertEqual(
            str(apply("urlize", "see https://example.com/a?b=1&c=2.")),
            'see <a href="https://example.com/a?b=1&amp;c=2" rel="nofollow">https://example.com/a?b=1&amp;c=2</a>.',
        )

    def test_urlize_www_and_email(self):
        result = str(apply("urlize", "www.example.com or me@example.com"))

        self.assertIn('<a href="http://www.example.com" rel="nofollow">www.example.com</a>', result)
        self.assertIn('<a href="mailto:me@example.com">me@example.com</a>', result)

    def test_urlize_escapes_what_is_not_a_link(self):
        self.assertEqual(str(apply("urlize", "<script>")), "&lt;script&gt;")

    def test_urlizetrunc(self):
        result = str(apply("urlizetrunc", "https://example.com/a/long/path", 15))

        self.assertIn(">https://exampl…</a>", result)
        self.assertIn('href="https://example.com/a/long/path"', result)


class TestNumbers(unittest.TestCase):
    def test_floatformat_without_argument(self):
        self.assertEqual(apply("floatformat", 34.23234), "34.2")
        self.assertEqual(apply("floatformat", 34.0), "34")
        self.assertEqual(apply("floatformat", 34.26), "34.3")

    def test_floatformat_with_places(self):
        self.assertEqual(apply("floatformat", 34.23234, 3), "34.232")
        self.assertEqual(apply("floatformat", 34.0, 3), "34.000")
        self.assertEqual(apply("floatformat", 34, 0), "34")

    def test_floatformat_with_negative_places_drops_a_whole_number_only(self):
        self.assertEqual(apply("floatformat", 34.0, -3), "34")
        self.assertEqual(apply("floatformat", 34.26, -3), "34.260")

    def test_floatformat_rounds_half_up(self):
        self.assertEqual(apply("floatformat", 0.5, 0), "1")
        self.assertEqual(apply("floatformat", 2.675, 2), "2.68")

    def test_floatformat_never_gives_negative_zero(self):
        self.assertEqual(apply("floatformat", -0.04, 1), "0.0")

    def test_floatformat_of_something_that_is_not_a_number_is_empty(self):
        self.assertEqual(apply("floatformat", "abc"), "")
        self.assertEqual(apply("floatformat", None), "")

    def test_floatformat_accepts_a_number_in_a_string(self):
        self.assertEqual(apply("floatformat", "3.14159", 2), "3.14")

    def test_filesizeformat(self):
        self.assertEqual(apply("filesizeformat", 0), "0 bytes")
        self.assertEqual(apply("filesizeformat", 1), "1 byte")
        self.assertEqual(apply("filesizeformat", 1023), "1023 bytes")
        self.assertEqual(apply("filesizeformat", 1024), "1.0 KB")
        self.assertEqual(apply("filesizeformat", 1572864), "1.5 MB")
        self.assertEqual(apply("filesizeformat", 3 * 1024**3), "3.0 GB")

    def test_filesizeformat_of_a_negative_size(self):
        self.assertEqual(apply("filesizeformat", -2048), "-2.0 KB")

    def test_filesizeformat_of_something_else_is_zero(self):
        self.assertEqual(apply("filesizeformat", "abc"), "0 bytes")

    def test_pluralize(self):
        self.assertEqual(apply("pluralize", 1), "")
        self.assertEqual(apply("pluralize", 2), "s")
        self.assertEqual(apply("pluralize", 0), "s")

    def test_pluralize_with_a_suffix(self):
        self.assertEqual(apply("pluralize", 2, "es"), "es")
        self.assertEqual(apply("pluralize", 1, "y,ies"), "y")
        self.assertEqual(apply("pluralize", 2, "y,ies"), "ies")

    def test_pluralize_counts_a_list(self):
        self.assertEqual(apply("pluralize", ["a"]), "")
        self.assertEqual(apply("pluralize", ["a", "b"]), "s")

    def test_pluralize_of_something_else_is_empty(self):
        self.assertEqual(apply("pluralize", object()), "")

    def test_divisibleby(self):
        self.assertTrue(apply("divisibleby", 21, 3))
        self.assertFalse(apply("divisibleby", 22, 3))

    def test_divisibleby_by_zero_is_false(self):
        self.assertFalse(apply("divisibleby", 5, 0))


class TestDefaults(unittest.TestCase):
    def test_default_replaces_anything_false(self):
        for empty in ("", None, 0, [], False):
            self.assertEqual(apply("default", empty, "nothing"), "nothing")

    def test_default_keeps_a_value(self):
        self.assertEqual(apply("default", "x", "nothing"), "x")

    def test_default_if_none_replaces_none_only(self):
        self.assertEqual(apply("default_if_none", None, "nothing"), "nothing")
        self.assertEqual(apply("default_if_none", "", "nothing"), "")
        self.assertEqual(apply("default_if_none", 0, "nothing"), 0)

    def test_yesno(self):
        self.assertEqual(apply("yesno", True), "yes")
        self.assertEqual(apply("yesno", False), "no")
        self.assertEqual(apply("yesno", None), "maybe")

    def test_yesno_with_words(self):
        self.assertEqual(apply("yesno", True, "yeah,nope,dunno"), "yeah")
        self.assertEqual(apply("yesno", False, "yeah,nope,dunno"), "nope")
        self.assertEqual(apply("yesno", None, "yeah,nope,dunno"), "dunno")

    def test_yesno_without_a_third_word_says_the_second_for_none(self):
        self.assertEqual(apply("yesno", None, "yeah,nope"), "nope")


class TestSorting(unittest.TestCase):
    people = [{"name": "Bo", "age": 30}, {"name": "Al", "age": 40}, {"name": "Cy", "age": 20}]

    def test_dictsort(self):
        self.assertEqual([p["name"] for p in apply("dictsort", self.people, "name")], ["Al", "Bo", "Cy"])

    def test_dictsortreversed(self):
        self.assertEqual([p["age"] for p in apply("dictsortreversed", self.people, "age")], [40, 30, 20])

    def test_dictsort_on_objects_and_dotted_keys(self):
        class Person:
            def __init__(self, name):
                self.profile = {"name": name}

        people = [Person("b"), Person("a")]

        self.assertEqual([p.profile["name"] for p in apply("dictsort", people, "profile.name")], ["a", "b"])

    def test_dictsort_leaves_the_original_alone(self):
        before = list(self.people)

        apply("dictsort", self.people, "name")

        self.assertEqual(self.people, before)

    def test_dictsort_of_a_missing_key_gives_nothing(self):
        self.assertEqual(apply("dictsort", self.people, "nope"), "")

    def test_random_picks_an_item(self):
        self.assertIn(apply("random", [1, 2, 3]), [1, 2, 3])

    def test_random_of_nothing_is_empty(self):
        self.assertEqual(apply("random", []), "")


class TestDates(unittest.TestCase):
    moment = datetime(2024, 3, 5, 14, 7, 9)

    def test_default_format(self):
        self.assertEqual(apply("date", self.moment), "March 5, 2024")

    def test_letters(self):
        cases = {
            "d": "05",
            "j": "5",
            "D": "Tue",
            "l": "Tuesday",
            "m": "03",
            "n": "3",
            "M": "Mar",
            "F": "March",
            "y": "24",
            "Y": "2024",
            "H": "14",
            "G": "14",
            "h": "02",
            "g": "2",
            "i": "07",
            "s": "09",
            "A": "PM",
            "a": "p.m.",
            "w": "2",
            "z": "65",
            "t": "31",
            "L": "True",
            "S": "th",
            "W": "10",
            "N": "March",
            "o": "2024",
            "U": str(int(self.moment.timestamp())),
        }

        for letter, expected in cases.items():
            with self.subTest(letter=letter):
                self.assertEqual(apply("date", self.moment, letter), expected)

    def test_a_format_made_of_several_letters(self):
        self.assertEqual(apply("date", self.moment, "Y-m-d H:i"), "2024-03-05 14:07")

    def test_a_backslash_writes_the_next_letter_as_it_is(self):
        self.assertEqual(apply("date", self.moment, r"\Y: Y"), "Y: 2024")

    def test_characters_that_are_not_letters_are_kept(self):
        self.assertEqual(apply("date", self.moment, "d/m/Y, [H]"), "05/03/2024, [14]")

    def test_ordinal_suffixes(self):
        suffixes = {1: "st", 2: "nd", 3: "rd", 4: "th", 11: "th", 12: "th", 13: "th", 21: "st", 22: "nd"}

        for day, suffix in suffixes.items():
            with self.subTest(day=day):
                self.assertEqual(apply("date", date(2024, 3, day), "S"), suffix)

    def test_ap_style_months(self):
        self.assertEqual(apply("date", date(2024, 1, 1), "N"), "Jan.")
        self.assertEqual(apply("date", date(2024, 9, 1), "N"), "Sept.")
        self.assertEqual(apply("date", date(2024, 5, 1), "N"), "May")

    def test_a_date_has_no_time(self):
        self.assertEqual(apply("date", date(2024, 3, 5), "Y-m-d"), "2024-03-05")
        self.assertEqual(apply("date", date(2024, 3, 5), "H:i"), "00:00")

    def test_something_that_is_not_a_date_is_empty(self):
        self.assertEqual(apply("date", "x"), "")
        self.assertEqual(apply("date", None), "")

    def test_time_default_format(self):
        self.assertEqual(apply("time", self.moment), "2:07 p.m.")
        self.assertEqual(apply("time", datetime(2024, 1, 1, 14, 0)), "2 p.m.")
        self.assertEqual(apply("time", datetime(2024, 1, 1, 0, 0)), "midnight")
        self.assertEqual(apply("time", datetime(2024, 1, 1, 12, 0)), "noon")

    def test_time_with_a_format(self):
        self.assertEqual(apply("time", self.moment, "H:i:s"), "14:07:09")

    def test_microseconds(self):
        self.assertEqual(apply("date", datetime(2024, 1, 1, 0, 0, 0, 5), "u"), "000005")


class TestTimeSince(unittest.TestCase):
    now = datetime(2024, 3, 5, 12, 0, 0)

    def since(self, **delta):
        return apply("timesince", self.now - timedelta(**delta), self.now)

    def test_minutes(self):
        self.assertEqual(self.since(minutes=5), "5 minutes")
        self.assertEqual(self.since(minutes=1), "1 minute")

    def test_two_units_at_most(self):
        self.assertEqual(self.since(days=2, hours=3, minutes=10), "2 days, 3 hours")

    def test_a_unit_that_is_zero_is_not_said(self):
        self.assertEqual(self.since(days=2, minutes=10), "2 days")

    def test_weeks_months_years(self):
        self.assertEqual(self.since(days=14), "2 weeks")
        self.assertEqual(self.since(days=60), "2 months")
        self.assertEqual(self.since(days=400), "1 year, 1 month")

    def test_less_than_a_minute(self):
        self.assertEqual(self.since(seconds=20), "0 minutes")

    def test_a_date_in_the_future_is_nothing_since(self):
        self.assertEqual(apply("timesince", self.now + timedelta(days=1), self.now), "0 minutes")

    def test_it_takes_a_date_alone(self):
        self.assertEqual(apply("timesince", date(2024, 3, 3), datetime(2024, 3, 5)), "2 days")

    def test_it_defaults_to_now(self):
        self.assertEqual(apply("timesince", datetime.now() - timedelta(hours=2, seconds=30)), "2 hours")

    def test_timeuntil(self):
        self.assertEqual(apply("timeuntil", self.now + timedelta(days=2, hours=3), self.now), "2 days, 3 hours")

    def test_timeuntil_of_the_past_is_nothing(self):
        self.assertEqual(apply("timeuntil", self.now - timedelta(days=1), self.now), "0 minutes")

    def test_something_that_is_not_a_date_is_empty(self):
        self.assertEqual(apply("timesince", "x"), "")


class TestInATemplate(unittest.TestCase):
    def test_a_filter_is_called_on_a_value(self):
        self.assertEqual(render("{{ n.floatformat(2) }}", n=3.14159), "3.14")

    def test_filters_chain(self):
        self.assertEqual(render("{{ name.default('anon').capfirst }}", name=""), "Anon")

    def test_pluralize_in_a_sentence(self):
        self.assertEqual(render("{{ n }} item{{ n.pluralize }}", n=3), "3 items")

    def test_date_on_a_datetime(self):
        # datetime has a method of its own named date(); the filter is the one meant
        self.assertEqual(render("{{ at.date('Y-m-d') }}", at=datetime(2024, 3, 5)), "2024-03-05")

    def test_time_on_a_datetime(self):
        self.assertEqual(render("{{ at.time('H:i') }}", at=datetime(2024, 3, 5, 9, 30)), "09:30")

    def test_a_method_that_is_not_allowed_and_has_no_filter_is_still_refused(self):
        with self.assertRaises(Exception):
            render("{{ at.timestamp() }}", at=datetime(2024, 3, 5))

    def test_a_filter_does_not_open_a_method_of_something_else(self):
        class Thing:
            def delete(self):
                raise AssertionError("called")

        with self.assertRaises(Exception):
            render("{{ thing.delete() }}", thing=Thing())


if __name__ == "__main__":
    unittest.main()
