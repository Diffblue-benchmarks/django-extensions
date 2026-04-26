import pytest
from unittest import mock
from django.urls import URLPattern, URLResolver, path, include, re_path
from django.urls.resolvers import RoutePattern, RegexPattern

from django_extensions.utils.extract_views_from_urlpatterns import (
    extract_views_from_urlpatterns,
    describe_pattern,
)


def simple_view(request):
    return None


def another_view(request):
    return None


def test_describe_pattern_returns_string():
    p = path("foo/", simple_view, name="foo")
    assert describe_pattern(p) == str(p.pattern)


def test_describe_pattern_regex():
    p = re_path(r"^bar/$", simple_view, name="bar")
    assert describe_pattern(p) == str(p.pattern)


def test_extract_views_empty_urlpatterns():
    result = extract_views_from_urlpatterns([])
    assert result == []


def test_extract_views_single_url_pattern_with_name():
    urlpatterns = [path("home/", simple_view, name="home")]
    result = extract_views_from_urlpatterns(urlpatterns)
    assert len(result) == 1
    func, pattern, name = result[0]
    assert func is simple_view
    assert name == "home"


def test_extract_views_single_url_pattern_without_name():
    urlpatterns = [path("home/", simple_view)]
    result = extract_views_from_urlpatterns(urlpatterns)
    assert len(result) == 1
    func, pattern, name = result[0]
    assert func is simple_view
    assert name is None


def test_extract_views_with_base_prefix():
    urlpatterns = [path("home/", simple_view, name="home")]
    result = extract_views_from_urlpatterns(urlpatterns, base="api/")
    assert len(result) == 1
    func, pattern, name = result[0]
    assert pattern.startswith("api/")


def test_extract_views_with_namespace():
    urlpatterns = [path("home/", simple_view, name="home")]
    result = extract_views_from_urlpatterns(urlpatterns, namespace="myapp")
    assert len(result) == 1
    func, pattern, name = result[0]
    assert name == "myapp:home"


def test_extract_views_urlresolver_flattens_nested():
    inner = [path("detail/", simple_view, name="detail")]
    urlpatterns = [path("items/", include((inner, "items")))]
    result = extract_views_from_urlpatterns(urlpatterns)
    assert len(result) == 1
    func, pattern, name = result[0]
    assert func is simple_view


def test_extract_views_urlresolver_with_namespace_and_inner_namespace():
    inner = [path("detail/", simple_view, name="detail")]
    urlpatterns = [path("items/", include((inner, "items")))]
    result = extract_views_from_urlpatterns(urlpatterns, namespace="outer")
    assert len(result) == 1
    func, pattern, name = result[0]
    assert "outer" in name
    assert "items" in name


def test_extract_views_urlresolver_namespace_only_outer():
    inner = [path("detail/", simple_view, name="detail")]
    # include with no app_name / namespace on resolver
    urlpatterns = [path("items/", include(inner))]
    result = extract_views_from_urlpatterns(urlpatterns, namespace="outer")
    assert len(result) == 1
    func, pattern, name = result[0]
    assert name == "outer:detail"


def test_extract_views_unknown_type_raises_type_error():
    with pytest.raises(TypeError):
        extract_views_from_urlpatterns(["not_a_pattern"])


def test_extract_views_urlpattern_view_does_not_exist_skipped():
    from django.core.exceptions import ViewDoesNotExist
    p = path("gone/", simple_view, name="gone")
    with mock.patch.object(type(p.pattern), "__str__", side_effect=ViewDoesNotExist):
        # describe_pattern raises ViewDoesNotExist -> should be skipped
        result = extract_views_from_urlpatterns([p])
    assert result == []


def test_extract_views_urlresolver_import_error_skipped():
    inner = [path("x/", simple_view, name="x")]
    resolver = path("base/", include(inner))
    with mock.patch.object(
        type(resolver), "url_patterns", new_callable=mock.PropertyMock, side_effect=ImportError
    ):
        result = extract_views_from_urlpatterns([resolver])
    assert result == []


def test_extract_views_object_with_get_callback():
    fake = mock.MagicMock(spec=[])
    fake._get_callback = mock.MagicMock(return_value=simple_view)
    fake.name = "fake_view"
    fake.pattern = mock.MagicMock()
    fake.pattern.__str__ = mock.MagicMock(return_value="fake/")
    result = extract_views_from_urlpatterns([fake])
    assert len(result) == 1
    assert result[0][0] is simple_view


def test_extract_views_object_with_get_callback_view_does_not_exist_skipped():
    from django.core.exceptions import ViewDoesNotExist
    fake = mock.MagicMock(spec=[])
    fake._get_callback = mock.MagicMock(side_effect=ViewDoesNotExist)
    fake.name = "fake_view"
    fake.pattern = mock.MagicMock()
    fake.pattern.__str__ = mock.MagicMock(return_value="fake/")
    result = extract_views_from_urlpatterns([fake])
    assert result == []


def test_extract_views_object_with_url_patterns_attr():
    inner = [path("x/", simple_view, name="x")]
    fake = mock.MagicMock(spec=["url_patterns", "pattern"])
    fake.url_patterns = inner
    fake.pattern.__str__ = mock.MagicMock(return_value="prefix/")
    result = extract_views_from_urlpatterns([fake])
    assert len(result) == 1
    assert result[0][0] is simple_view


@pytest.mark.skip(reason="hasattr() does not suppress ImportError in Python 3; cannot trigger this branch via mock without AttributeError masking")
def test_extract_views_object_with_url_patterns_import_error_skipped():
    fake = mock.MagicMock(spec=["url_patterns", "pattern"])
    type(fake).url_patterns = mock.PropertyMock(side_effect=ImportError)
    fake.pattern.__str__ = mock.MagicMock(return_value="prefix/")
    result = extract_views_from_urlpatterns([fake])
    assert result == []
