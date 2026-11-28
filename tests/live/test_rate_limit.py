"""How often one client may call an action, or set a property, of a component.

The throttle on the endpoint counts every request alike. What a component
costs is its own business: an action that sends an email, or a property whose
every change runs a search and renders the results again. @rate_limit says how
often one client may ask for it, on the action or on the component for the
properties it names, and a client asking more often is refused with how long
to wait, the way the endpoint refuses one.
"""

import json
import unittest
from contextlib import ExitStack

from django.test import RequestFactory

from pyblade.config import config
from pyblade.live.base import LiveComponent
from pyblade.live.decorators import on, rate_limit
from pyblade.live.registry import registry
from pyblade.live.security import generate_checksum
from pyblade.live.throttle import TooManyRequests


def component(cls_decorators=(), **body):
    body.setdefault("render", lambda self: self.render_inline("<div>{{ query }}</div>", context={}))
    body.setdefault("query", "")
    body.setdefault("sent", 0)
    cls = type("Search", (LiveComponent,), body)

    for decorate in cls_decorators:
        cls = decorate(cls)

    return cls


def sender():
    """An action of its own for each test: @rate_limit marks the function it is given."""

    def send(self):
        self.sent += 1

    return send


class RateLimitTestCase(unittest.TestCase):
    def setUp(self):
        self.requests = RequestFactory()
        self._stack = ExitStack()
        self.addCleanup(self._stack.close)

    def configure(self, **options):
        self._stack.enter_context(
            config.override({f"live_components.throttle.{key}": value for key, value in options.items()})
        )

    def call(self, cls, action="send", args=None, address="10.0.0.1", updates=None):
        request = self.requests.post("/pyblade/live/", REMOTE_ADDR=address)

        return cls.update_component({"_id": "pb-test"}, action, args or [], request=request, updates=updates)


class TestTheDecorator(unittest.TestCase):
    def test_an_action_says_how_often_it_may_be_called(self):
        self.assertEqual(rate_limit("5/minute")(sender()).pb_rate_limit, "5/minute")

    def test_a_component_says_how_often_its_properties_may_be_set(self):
        cls = component(cls_decorators=[rate_limit("30/minute", "query")])

        self.assertEqual(cls._property_rate_limits(), {"query": "30/minute"})

    def test_a_rate_it_cannot_read_is_refused_at_once(self):
        with self.assertRaises(ValueError):
            rate_limit("often")

    def test_a_property_that_is_not_declared_is_refused_at_once(self):
        with self.assertRaises(AttributeError):
            rate_limit("30/minute", "qeury")(component())

    def test_a_component_must_name_the_properties_it_limits(self):
        with self.assertRaises(TypeError):
            rate_limit("30/minute")(component())

    def test_an_action_does_not_name_properties(self):
        with self.assertRaises(TypeError):
            rate_limit("30/minute", "query")(sender())

    def test_the_decorator_leaves_the_action_callable(self):
        instance = component(send=rate_limit("5/minute")(sender()))("pb-test")

        instance.send()

        self.assertEqual(instance.sent, 1)


class TestLimitingAnAction(RateLimitTestCase):
    def test_an_action_within_its_rate_runs(self):
        cls = component(send=rate_limit("2/minute")(sender()))

        self.call(cls)
        response = self.call(cls)

        self.assertEqual(response["snapshot"]["state"]["sent"], 1)

    def test_the_call_after_is_refused_with_how_long_to_wait(self):
        cls = component(send=rate_limit("1/minute")(sender()))
        self.call(cls)

        with self.assertRaises(TooManyRequests) as refused:
            self.call(cls)

        self.assertGreaterEqual(refused.exception.retry_after, 1)

    def test_each_client_is_counted_on_its_own(self):
        cls = component(send=rate_limit("1/minute")(sender()))
        self.call(cls, address="10.0.0.1")

        self.call(cls, address="10.0.0.2")

    def test_each_action_is_counted_on_its_own(self):
        cls = component(send=rate_limit("1/minute")(sender()), other=rate_limit("1/minute")(sender()))
        self.call(cls, "send")

        self.call(cls, "other")

    def test_an_action_without_a_limit_is_not_counted(self):
        cls = component(send=sender())

        for _ in range(5):
            self.call(cls)

    def test_an_action_reached_by_an_event_is_limited_too(self):
        cls = component(send=on("ping")(rate_limit("1/minute")(sender())))
        self.call(cls, "$event", ["ping", {}])

        with self.assertRaises(TooManyRequests):
            self.call(cls, "$event", ["ping", {}])

    def test_nothing_is_counted_when_the_project_switched_the_throttle_off(self):
        self.configure(enabled=False)
        cls = component(send=rate_limit("1/minute")(sender()))

        self.call(cls)
        self.call(cls)


class TestLimitingAProperty(RateLimitTestCase):
    def test_setting_it_more_often_than_its_rate_is_refused(self):
        cls = component(cls_decorators=[rate_limit("1/minute", "query")])
        self.call(cls, "$set", ["query", "a"])

        with self.assertRaises(TooManyRequests):
            self.call(cls, "$set", ["query", "ab"])

    def test_so_is_sending_it_with_an_action(self):
        cls = component(cls_decorators=[rate_limit("1/minute", "query")], send=sender())
        self.call(cls, "$set", ["query", "a"])

        with self.assertRaises(TooManyRequests):
            self.call(cls, "send", updates={"query": "ab"})

    def test_the_component_setting_it_itself_is_not_counted(self):
        cls = component(cls_decorators=[rate_limit("1/minute", "query")], send=lambda self: self.set("query", "x"))

        self.call(cls)
        self.call(cls)

    def test_other_properties_are_not_counted(self):
        cls = component(cls_decorators=[rate_limit("1/minute", "query")], page=1)
        self.call(cls, "$set", ["page", 2])

        self.call(cls, "$set", ["page", 3])


class TestSettingSeveralPropertiesAtOnce(unittest.TestCase):
    """A `$set` may carry several properties: the page sends what was typed while the last answer was on its way."""

    def test_every_property_it_carries_is_set(self):
        cls = component(page=1)

        response = cls.update_component({"_id": "pb-test"}, "$set", ["query", "abc", "page", 2])

        self.assertEqual(response["snapshot"]["state"]["query"], "abc")
        self.assertEqual(response["snapshot"]["state"]["page"], 2)

    def test_one_that_may_not_be_set_refuses_them_all(self):
        cls = component(updated_query=lambda self, value: setattr(self, "sent", 1))

        with self.assertRaises((PermissionError, AttributeError)):
            cls.update_component({"_id": "pb-test"}, "$set", ["query", "abc", "_secret", 1])


class Limited(LiveComponent):
    sent = 0

    @rate_limit("1/minute")
    def send(self):
        self.sent += 1

    def render(self):
        return self.render_inline("<div>{{ sent }}</div>", context={})


class TestTheEndpointAnswer(RateLimitTestCase):
    """A refusal reaches the page as the endpoint's own does: 429, and how long to wait."""

    def setUp(self):
        super().setUp()
        self.path = f"{__name__}.Limited"
        registry.register(self.path, Limited)
        self.addCleanup(lambda: registry._components.pop(self.path, None))

    def post(self, body):
        return self.requests.post(
            "/pyblade/live/", data=json.dumps(body), content_type="application/json", REMOTE_ADDR="10.0.0.1"
        )

    def snapshot(self):
        snapshot = Limited("pb-test").serialize()
        snapshot["class"] = self.path
        snapshot.pop("checksum")
        snapshot["checksum"] = generate_checksum(snapshot)

        return snapshot

    def test_a_limited_action_is_answered_429_with_how_long_to_wait(self):
        from pyblade.live.views import update_component

        body = {"snapshot": self.snapshot(), "action": "send", "params": []}
        self.assertEqual(update_component(self.post(body)).status_code, 200)

        response = update_component(self.post(body))

        self.assertEqual(response.status_code, 429)
        self.assertGreaterEqual(int(response["Retry-After"]), 1)


class TestTheBudgetForTyping(RateLimitTestCase):
    """Setting properties is counted on its own as well, so that typing cannot use up what the buttons need."""

    def setUp(self):
        super().setUp()
        self.path = f"{__name__}.Limited"
        registry.register(self.path, Limited)
        self.addCleanup(lambda: registry._components.pop(self.path, None))

    def post(self, action, params):
        snapshot = Limited("pb-test").serialize()
        snapshot["class"] = self.path
        snapshot.pop("checksum")
        snapshot["checksum"] = generate_checksum(snapshot)

        return self.requests.post(
            "/pyblade/live/",
            data=json.dumps({"snapshot": snapshot, "action": action, "params": params}),
            content_type="application/json",
            REMOTE_ADDR="10.0.0.1",
        )

    def test_setting_properties_more_often_than_the_project_allows_is_refused(self):
        from pyblade.live.views import update_component

        self.configure(updates="1/minute")
        update_component(self.post("$set", ["sent", 1]))

        self.assertEqual(update_component(self.post("$set", ["sent", 2])).status_code, 429)

    def test_an_action_still_has_what_is_left_for_it(self):
        from pyblade.live.views import update_component

        self.configure(updates="1/minute")
        update_component(self.post("$set", ["sent", 1]))
        update_component(self.post("$set", ["sent", 2]))

        self.assertEqual(update_component(self.post("$refresh", [])).status_code, 200)
