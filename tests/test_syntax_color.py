import os
import tempfile

import pytest

import django_extensions.templatetags.syntax_color as syntax_color_module
from django_extensions.templatetags.syntax_color import (
    colorize,
    colorize_noclasses,
    colorize_table,
    generate_pygments_css,
    get_lexer,
    pygments_css,
    pygments_required,
)


def test_pygments_required_wrapper_calls_function():
    called_with = []

    def dummy(*args, **kwargs):
        called_with.append((args, kwargs))
        return "result"

    wrapped = pygments_required(dummy)
    result = wrapped("a", key="val")

    assert result == "result"
    assert called_with == [(("a",), {"key": "val"})]


def test_pygments_css_returns_string():
    result = pygments_css()
    assert isinstance(result, str)
    assert ".highlight" in result


def test_generate_pygments_css_creates_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        generate_pygments_css(path=tmpdir)
        css_path = os.path.join(tmpdir, "pygments.css")
        assert os.path.exists(css_path)
        with open(css_path) as f:
            content = f.read()
        assert ".highlight" in content


def test_generate_pygments_css_default_path():
    original_cwd = os.getcwd()
    with tempfile.TemporaryDirectory() as tmpdir:
        os.chdir(tmpdir)
        try:
            generate_pygments_css()
            css_path = os.path.join(tmpdir, "pygments.css")
            assert os.path.exists(css_path)
        finally:
            os.chdir(original_cwd)


def test_get_lexer_with_arg():
    lexer = get_lexer("print('hello')", "python")
    assert lexer is not None
    assert "python" in lexer.name.lower()


def test_get_lexer_without_arg_guesses():
    lexer = get_lexer("print('hello')", None)
    assert lexer is not None


def test_colorize_with_python_lexer():
    code = "x = 1"
    result = colorize(code, "python")
    assert "<span" in result
    assert "highlight" in result


def test_colorize_without_arg():
    code = "x = 1"
    result = colorize(code)
    assert result is not None


def test_colorize_class_not_found_returns_value():
    code = "some code"
    result = colorize(code, "nonexistent_lexer_xyz_abc_12345")
    assert result == code


def test_colorize_table_with_python_lexer():
    code = "x = 1"
    result = colorize_table(code, "python")
    assert "<table" in result
    assert "highlight" in result


def test_colorize_table_without_arg():
    code = "x = 1"
    result = colorize_table(code)
    assert result is not None


def test_colorize_table_class_not_found_returns_value():
    code = "some code"
    result = colorize_table(code, "nonexistent_lexer_xyz_abc_12345")
    assert result == code


def test_colorize_noclasses_with_python_lexer():
    code = "x = 1"
    result = colorize_noclasses(code, "python")
    assert "style=" in result


def test_colorize_noclasses_without_arg():
    code = "x = 1"
    result = colorize_noclasses(code)
    assert result is not None


def test_colorize_noclasses_class_not_found_returns_value():
    code = "some code"
    result = colorize_noclasses(code, "nonexistent_lexer_xyz_abc_12345")
    assert result == code
