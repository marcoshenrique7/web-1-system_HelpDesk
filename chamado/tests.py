import inspect

from django.test import TestCase
from django.urls import resolve, reverse

from . import views


class FunctionBasedViewTests(TestCase):
    def test_routes_resolve_to_function_based_views(self):
        routes = (
            ("chamado:add", {}, "add"),
            ("chamado:detail", {"id": 1}, "detail"),
            ("chamado:update", {}, "update"),
            ("chamado:delete", {}, "delete"),
            ("chamado:visualizar", {}, "visualizar"),
        )

        for route_name, kwargs, view_name in routes:
            with self.subTest(route_name=route_name):
                match = resolve(reverse(route_name, kwargs=kwargs))
                self.assertIs(match.func, getattr(views, view_name))
                self.assertTrue(inspect.isfunction(match.func))
