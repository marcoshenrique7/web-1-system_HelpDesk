import inspect

from django.test import TestCase
from django.urls import resolve, reverse

from . import views


class FunctionBasedViewTests(TestCase):
    def test_application_views_are_functions(self):
        view_names = ("index", "add", "update", "delete", "visualizar", "detail")

        self.assertTrue(all(inspect.isfunction(getattr(views, name)) for name in view_names))

    def test_crud_routes_resolve_to_function_based_views(self):
        routes = (
            ("usuario:visualizar", {}, "visualizar"),
            ("usuario:add", {}, "add"),
            ("usuario:detail", {"id": 1}, "detail"),
            ("usuario:update", {"id": 1}, "update"),
            ("usuario:delete", {"id": 1}, "delete"),
        )

        for route_name, kwargs, view_name in routes:
            with self.subTest(route_name=route_name):
                match = resolve(reverse(route_name, kwargs=kwargs))
                self.assertIs(match.func, getattr(views, view_name))
