"""
Tests for django_extensions.templatetags.indent_text module.
Covers IndentByNode and indentby template tag.
"""
import pytest
from django import template
from django.template import Context
from django.template.engine import Engine

from django_extensions.templatetags.indent_text import IndentByNode


@pytest.fixture
def engine():
    """Return a Django template Engine with indent_text loaded."""
    return Engine(
        libraries={
            "indent_text": "django_extensions.templatetags.indent_text",
        }
    )


@pytest.fixture
def render_template(engine):
    """Helper to render a template string with a given context dict."""
    def _render(template_string, context_dict=None):
        t = engine.from_string("{% load indent_text %}" + template_string)
        ctx = Context(context_dict or {})
        return t.render(ctx)
    return _render


class TestIndentByNodeInit:
    """Tests for IndentByNode.__init__."""

    def test_init_without_if_statement(self):
        nodelist = template.NodeList()
        node = IndentByNode(nodelist, "4", None)
        assert node.nodelist is nodelist
        assert node.if_statement is None

    def test_init_with_if_statement(self):
        nodelist = template.NodeList()
        node = IndentByNode(nodelist, "indent", "flag")
        assert node.nodelist is nodelist
        assert node.if_statement is not None

    def test_init_stores_indent_level_as_variable(self):
        nodelist = template.NodeList()
        node = IndentByNode(nodelist, "indent_var", None)
        assert isinstance(node.indent_level, template.Variable)

    def test_init_stores_if_statement_as_variable_when_provided(self):
        nodelist = template.NodeList()
        node = IndentByNode(nodelist, "4", "my_flag")
        assert isinstance(node.if_statement, template.Variable)


class TestIndentByNodeRender:
    """Tests for IndentByNode.render."""

    def test_render_basic_indentation(self, render_template):
        result = render_template(
            "{% indentby indent_level %}hello\nworld\n{% endindentby %}",
            {"indent_level": 4},
        )
        assert result == "    hello\n    world\n"

    def test_render_no_if_statement_always_indents(self, render_template):
        result = render_template(
            "{% indentby indent_level %}line1\nline2\n{% endindentby %}",
            {"indent_level": 2},
        )
        assert result.startswith("  line1")

    def test_render_if_statement_true_applies_indent(self, render_template):
        result = render_template(
            "{% indentby indent_level if apply %}text\n{% endindentby %}",
            {"indent_level": 3, "apply": True},
        )
        assert result == "   text\n"

    def test_render_if_statement_false_no_indent(self, render_template):
        result = render_template(
            "{% indentby indent_level if apply %}text\n{% endindentby %}",
            {"indent_level": 3, "apply": False},
        )
        assert result == "text\n"

    def test_render_if_statement_variable_does_not_exist(self, render_template):
        # Variable not in context => VariableDoesNotExist => if_statement=False
        result = render_template(
            "{% indentby indent_level if missing_var %}text\n{% endindentby %}",
            {"indent_level": 4},
        )
        assert result == "text\n"

    def test_render_zero_indent(self, render_template):
        result = render_template(
            "{% indentby indent_level %}hello\n{% endindentby %}",
            {"indent_level": 0},
        )
        assert result == "hello\n"


class TestIndentbyTag:
    """Tests for the indentby template tag parser."""

    def test_tag_raises_on_wrong_arg_count(self, engine):
        with pytest.raises(template.TemplateSyntaxError):
            engine.from_string("{% load indent_text %}{% indentby %}{% endindentby %}")

    def test_tag_raises_on_three_args(self, engine):
        with pytest.raises(template.TemplateSyntaxError):
            engine.from_string(
                "{% load indent_text %}{% indentby 4 if %}{% endindentby %}"
            )

    def test_tag_raises_on_five_args(self, engine):
        with pytest.raises(template.TemplateSyntaxError):
            engine.from_string(
                "{% load indent_text %}{% indentby 4 if flag extra %}{% endindentby %}"
            )

    def test_tag_with_one_arg(self, render_template):
        result = render_template(
            "{% indentby 4 %}text\n{% endindentby %}", {}
        )
        assert result == "    text\n"

    def test_tag_with_if_clause(self, render_template):
        result = render_template(
            "{% indentby 2 if flag %}hello\n{% endindentby %}",
            {"flag": True},
        )
        assert result == "  hello\n"
