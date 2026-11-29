"""@url: the address of a named route, as Django's reverse() gives it.

The first argument is the name of the route; what follows are its arguments.
The name is a string, or an expression whose value is one, and once evaluated
it is the name: a variable that happens to be called like a route has nothing
to do with it.
"""

import unittest

from django.http import HttpResponse
from django.test import override_settings
from django.urls import path

from pyblade.engine.processor import TemplateProcessor


def _view(request, **kwargs):
    return HttpResponse()


urlpatterns = [
    path("icons/", _view, name="icons"),
    path("components/<slug:slug>/", _view, name="component"),
]


class UrlTestCase(unittest.TestCase):
    def setUp(self):
        settings = override_settings(ROOT_URLCONF=__name__)
        settings.enable()
        self.addCleanup(settings.disable)

    def render(self, template, **context):
        return TemplateProcessor().render(template, context)

    def test_a_route_by_its_name(self):
        self.assertEqual(self.render("@url('icons')"), "/icons/")

    def test_a_route_with_its_arguments(self):
        self.assertEqual(self.render("@url('component', 'button')"), "/components/button/")

    def test_a_variable_named_like_the_route_is_not_the_route(self):
        self.assertEqual(self.render("@url('icons')", icons=["house", "menu"]), "/icons/")

    def test_a_loop_variable_named_like_the_route_is_not_the_route(self):
        result = self.render(
            "@for(component in components)@url('component', component.slug) @endfor",
            components=[{"slug": "button"}, {"slug": "card"}],
        )

        self.assertEqual(result, "/components/button/ /components/card/ ")

    def test_the_name_may_be_read_from_the_context(self):
        self.assertEqual(self.render("@url(route)", route="icons"), "/icons/")

    def test_a_bare_word_that_is_no_variable_is_the_name(self):
        self.assertEqual(self.render("@url(icons)"), "/icons/")
