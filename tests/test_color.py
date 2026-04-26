import pytest
from unittest import mock
from django_extensions.management.color import _dummy_style_func, no_style, color_style


def test_dummy_style_func_returns_msg():
    assert _dummy_style_func("hello") == "hello"


def test_dummy_style_func_returns_empty_string():
    assert _dummy_style_func("") == ""


def test_no_style_returns_style_with_custom_roles():
    style = no_style()
    for role in ("INFO", "WARN", "BOLD", "URL", "MODULE", "MODULE_NAME", "URL_NAME"):
        assert hasattr(style, role)
        assert getattr(style, role)("test") == "test"


def test_no_style_roles_are_dummy_func():
    style = no_style()
    assert style.INFO is _dummy_style_func
    assert style.WARN is _dummy_style_func
    assert style.BOLD is _dummy_style_func
    assert style.URL is _dummy_style_func
    assert style.MODULE is _dummy_style_func
    assert style.MODULE_NAME is _dummy_style_func
    assert style.URL_NAME is _dummy_style_func


def test_color_style_when_color_supported():
    with mock.patch("django_extensions.management.color.color.supports_color", return_value=True):
        style = color_style()
        assert hasattr(style, "INFO")
        assert hasattr(style, "WARN")
        assert hasattr(style, "BOLD")
        assert hasattr(style, "URL")
        assert hasattr(style, "MODULE")
        assert hasattr(style, "MODULE_NAME")
        assert hasattr(style, "URL_NAME")


def test_color_style_when_color_not_supported():
    with mock.patch("django_extensions.management.color.color.supports_color", return_value=False):
        style = color_style()
        assert style.INFO is _dummy_style_func
        assert style.WARN is _dummy_style_func
