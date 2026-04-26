import pytest
from django.template import Context, Template, TemplateSyntaxError
from django.template.base import NodeList, TextNode


class TestParseTemplate:
    def test_parse_template_renders_static_string(self):
        from django_extensions.templatetags.highlighting import parse_template
        result = parse_template("hello world")
        assert "hello world" in result

    def test_parse_template_returns_safe_string(self):
        from django.utils.safestring import SafeData
        from django_extensions.templatetags.highlighting import parse_template
        result = parse_template("some content")
        assert isinstance(result, SafeData)

    def test_parse_template_renders_empty_string(self):
        from django_extensions.templatetags.highlighting import parse_template
        result = parse_template("")
        assert result == ""


class TestCodeNodeInit:
    def test_init_with_language_only(self):
        from django_extensions.templatetags.highlighting import CodeNode
        node = CodeNode("'python'", NodeList())
        assert node.language is not None
        assert node.name is None

    def test_init_with_language_and_name(self):
        from django_extensions.templatetags.highlighting import CodeNode
        node = CodeNode("'python'", NodeList(), "'My Code'")
        assert node.language is not None
        assert node.name is not None

    def test_init_empty_name_string(self):
        from django_extensions.templatetags.highlighting import CodeNode
        node = CodeNode("'python'", NodeList(), "")
        assert node.name is None


class TestCodeNodeRender:
    def test_render_returns_highlighted_html(self):
        from django_extensions.templatetags.highlighting import CodeNode
        nodelist = NodeList([TextNode("x = 1")])
        node = CodeNode("'python'", nodelist)
        result = node.render(Context())
        assert "<" in result
        assert "x" in result

    def test_render_with_name_includes_predesc(self):
        from django_extensions.templatetags.highlighting import CodeNode
        nodelist = NodeList([TextNode("x = 1")])
        node = CodeNode("'python'", nodelist, "'My Snippet'")
        result = node.render(Context())
        assert "predesc" in result
        assert "My Snippet" in result

    def test_render_without_name_no_predesc(self):
        from django_extensions.templatetags.highlighting import CodeNode
        nodelist = NodeList([TextNode("x = 1")])
        node = CodeNode("'python'", nodelist)
        result = node.render(Context())
        assert "predesc" not in result


class TestHighlightTag:
    def test_highlight_tag_basic(self):
        t = Template(
            "{% load highlighting %}"
            "{% highlight 'python' %}"
            "x = 1"
            "{% endhighlight %}"
        )
        result = t.render(Context())
        assert "<" in result

    def test_highlight_tag_with_name(self):
        t = Template(
            "{% load highlighting %}"
            "{% highlight 'python' 'My Snippet' %}"
            "x = 1"
            "{% endhighlight %}"
        )
        result = t.render(Context())
        assert "My Snippet" in result

    def test_highlight_tag_no_args_raises_error(self):
        with pytest.raises(TemplateSyntaxError):
            Template(
                "{% load highlighting %}"
                "{% highlight %}"
                "x = 1"
                "{% endhighlight %}"
            )
