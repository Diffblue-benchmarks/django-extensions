import os
import re
import functools
import pytest
from collections import defaultdict
from io import StringIO
from unittest.mock import MagicMock, patch, mock_open

from django.core.management.base import CommandError

from django_extensions.management.commands.verify_named_urls import Command


@pytest.fixture
def command():
    cmd = Command()
    cmd.stdout = StringIO()
    cmd.stderr = StringIO()
    return cmd


# --- add_arguments ---

def test_add_arguments_ignore_app_option():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--ignore-app" in c for c in calls)


def test_add_arguments_urlconf_option():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--urlconf" in c for c in calls)


# --- ignore_filename ---

def test_ignore_filename_swp(command):
    assert command.ignore_filename("/some/path/file.swp") is True


def test_ignore_filename_tilde(command):
    assert command.ignore_filename("/some/path/file~") is True


def test_ignore_filename_normal(command):
    assert command.ignore_filename("/some/path/template.html") is False


def test_ignore_filename_py(command):
    assert command.ignore_filename("views.py") is False


# --- process_template ---

def test_process_template_valid_no_url_tags(command):
    command.template_parse_errors = 0
    command.names = defaultdict(list)
    command.names_re = re.compile(r"\{%\s*url\s*['\"]([\w\-]+)['\"]")
    file_content = "<html><body>Hello</body></html>\n"
    with patch("django_extensions.management.commands.verify_named_urls.get_template"), \
         patch("builtins.open", mock_open(read_data=file_content)):
        command.process_template("/fake/template.html")
    assert command.template_parse_errors == 0
    assert len(command.names) == 0


def test_process_template_with_url_tags(command):
    command.template_parse_errors = 0
    command.names = defaultdict(list)
    command.names_re = re.compile(r"\{%\s*url\s*['\"]([\w\-]+)['\"]")
    file_content = "{% url 'my-view' %}\n{% url \"another-view\" %}\n"
    with patch("django_extensions.management.commands.verify_named_urls.get_template"), \
         patch("builtins.open", mock_open(read_data=file_content)):
        command.process_template("/fake/template.html")
    assert "my-view" in command.names
    assert "another-view" in command.names
    assert command.names["my-view"] == [("/fake/template.html", 1)]
    assert command.names["another-view"] == [("/fake/template.html", 2)]


def test_process_template_parse_error(command):
    command.template_parse_errors = 0
    command.names = defaultdict(list)
    command.names_re = re.compile(r"\{%\s*url\s*['\"]([\w\-]+)['\"]")
    file_content = "line1\n"
    with patch(
        "django_extensions.management.commands.verify_named_urls.get_template",
        side_effect=Exception("parse error"),
    ), patch("builtins.open", mock_open(read_data=file_content)):
        command.process_template("/fake/bad_template.html")
    assert command.template_parse_errors == 1
    assert "Error parsing template" in command.stdout.getvalue()


# --- collect_views ---

def test_collect_views_missing_urlconf_raises(command):
    options = {"urlconf": "NONEXISTENT_URLCONF"}
    with pytest.raises(CommandError, match="does not have the attribute"):
        command.collect_views(options)


def test_collect_views_import_error_raises(command):
    options = {"urlconf": "ROOT_URLCONF"}
    with patch(
        "django_extensions.management.commands.verify_named_urls.settings"
    ) as mock_settings:
        mock_settings.ROOT_URLCONF = "nonexistent.module.urlconf"
        with pytest.raises(CommandError, match="Error occurred"):
            command.collect_views(options)


def test_collect_views_populates_views(command):
    command.views = {}
    mock_func = MagicMock()
    mock_func.__name__ = "my_view"
    del mock_func.view_class

    mock_urlconf = MagicMock()
    mock_urlconf.urlpatterns = []

    view_functions = [(mock_func, "^home/$", "home")]

    options = {"urlconf": "ROOT_URLCONF"}

    with patch(
        "django_extensions.management.commands.verify_named_urls.settings"
    ) as mock_settings, \
         patch(
             "django_extensions.management.commands.verify_named_urls.extract_views_from_urlpatterns",
             return_value=view_functions,
         ), \
         patch("builtins.__import__", return_value=mock_urlconf):
        mock_settings.ROOT_URLCONF = "myapp.urls"
        command.collect_views(options)

    assert "home" in command.views
    assert command.views["home"] == ("my_view", "^home/$")


def test_collect_views_view_class(command):
    command.views = {}
    mock_view_class = MagicMock()
    mock_view_class.__name__ = "MyView"
    mock_func = MagicMock()
    mock_func.view_class = mock_view_class

    view_functions = [(mock_func, "^detail/$", "detail")]

    options = {"urlconf": "ROOT_URLCONF"}

    mock_urlconf = MagicMock()
    mock_urlconf.urlpatterns = []

    with patch(
        "django_extensions.management.commands.verify_named_urls.settings"
    ) as mock_settings, \
         patch(
             "django_extensions.management.commands.verify_named_urls.extract_views_from_urlpatterns",
             return_value=view_functions,
         ), \
         patch("builtins.__import__", return_value=mock_urlconf):
        mock_settings.ROOT_URLCONF = "myapp.urls"
        command.collect_views(options)

    assert "detail" in command.views
    assert command.views["detail"][0] == "MyView"


def test_collect_views_none_view_name_skipped(command):
    command.views = {}
    mock_func = MagicMock()
    mock_func.__name__ = "some_view"

    view_functions = [(mock_func, "^path/$", None)]

    options = {"urlconf": "ROOT_URLCONF"}

    mock_urlconf = MagicMock()
    mock_urlconf.urlpatterns = []

    with patch(
        "django_extensions.management.commands.verify_named_urls.settings"
    ) as mock_settings, \
         patch(
             "django_extensions.management.commands.verify_named_urls.extract_views_from_urlpatterns",
             return_value=view_functions,
         ), \
         patch("builtins.__import__", return_value=mock_urlconf):
        mock_settings.ROOT_URLCONF = "myapp.urls"
        command.collect_views(options)

    assert len(command.views) == 0


# --- collect_templates ---

def test_collect_templates_no_dirs_no_apps(command):
    command.names = defaultdict(list)
    options = {"ignore_apps": ["admin"]}

    mock_app = MagicMock()
    mock_app.name = "admin"

    with patch(
        "django_extensions.management.commands.verify_named_urls.get_template_setting",
        return_value=[],
    ), \
         patch(
             "django_extensions.management.commands.verify_named_urls.apps.get_app_configs",
             return_value=[mock_app],
         ), \
         patch(
             "django_extensions.management.commands.verify_named_urls.settings"
         ) as mock_settings:
        mock_settings.TEMPLATES = [{"DIRS": []}]
        command.collect_templates(options)

    assert command.template_parse_errors == 0


def test_collect_templates_processes_files(command):
    command.names = defaultdict(list)
    options = {"ignore_apps": ["admin"]}

    fake_dir = "/fake/templates"
    file_content = "{% url 'home' %}\n"

    with patch(
        "django_extensions.management.commands.verify_named_urls.get_template_setting",
        return_value=[fake_dir],
    ), \
         patch(
             "django_extensions.management.commands.verify_named_urls.apps.get_app_configs",
             return_value=[],
         ), \
         patch(
             "django_extensions.management.commands.verify_named_urls.os.walk",
             return_value=[(fake_dir, [], ["index.html"])],
         ), \
         patch(
             "django_extensions.management.commands.verify_named_urls.settings"
         ) as mock_settings, \
         patch(
             "django_extensions.management.commands.verify_named_urls.get_template",
         ), \
         patch("builtins.open", mock_open(read_data=file_content)):
        mock_settings.TEMPLATES = [{"DIRS": []}]
        command.collect_templates(options)

    assert "home" in command.names


def test_collect_templates_skips_ignored_files(command):
    command.names = defaultdict(list)
    options = {"ignore_apps": ["admin"]}

    fake_dir = "/fake/templates"

    with patch(
        "django_extensions.management.commands.verify_named_urls.get_template_setting",
        return_value=[fake_dir],
    ), \
         patch(
             "django_extensions.management.commands.verify_named_urls.apps.get_app_configs",
             return_value=[],
         ), \
         patch(
             "django_extensions.management.commands.verify_named_urls.os.walk",
             return_value=[(fake_dir, [], ["file.swp"])],
         ), \
         patch(
             "django_extensions.management.commands.verify_named_urls.settings"
         ) as mock_settings:
        mock_settings.TEMPLATES = [{"DIRS": []}]
        command.collect_templates(options)

    assert len(command.names) == 0


def test_collect_templates_parse_errors_reported(command):
    command.names = defaultdict(list)
    options = {"ignore_apps": ["admin"]}

    fake_dir = "/fake/templates"
    file_content = "bad template\n"

    with patch(
        "django_extensions.management.commands.verify_named_urls.get_template_setting",
        return_value=[fake_dir],
    ), \
         patch(
             "django_extensions.management.commands.verify_named_urls.apps.get_app_configs",
             return_value=[],
         ), \
         patch(
             "django_extensions.management.commands.verify_named_urls.os.walk",
             return_value=[(fake_dir, [], ["index.html"])],
         ), \
         patch(
             "django_extensions.management.commands.verify_named_urls.settings"
         ) as mock_settings, \
         patch(
             "django_extensions.management.commands.verify_named_urls.get_template",
             side_effect=Exception("parse fail"),
         ), \
         patch("builtins.open", mock_open(read_data=file_content)):
        mock_settings.TEMPLATES = [{"DIRS": []}]
        command.collect_templates(options)

    assert "template parse errors" in command.stdout.getvalue()


# --- handle ---

def test_handle_calls_collect_methods(command):
    with patch.object(command, "collect_templates") as mock_ct, \
         patch.object(command, "collect_views") as mock_cv:
        command.names = defaultdict(list)
        command.views = {}
        command.handle(no_color=True, urlconf="ROOT_URLCONF", ignore_apps=["admin"])

    mock_ct.assert_called_once()
    mock_cv.assert_called_once()


def test_handle_prints_known_view(command, capsys):
    def fake_collect_templates(options):
        command.names["home"].append(("/tpl/index.html", 1))

    def fake_collect_views(options):
        command.views["home"] = ("HomeView", "^home/$")

    with patch.object(command, "collect_templates", side_effect=fake_collect_templates), \
         patch.object(command, "collect_views", side_effect=fake_collect_views):
        command.handle(no_color=True, urlconf="ROOT_URLCONF", ignore_apps=["admin"])

    captured = capsys.readouterr()
    assert "home" in captured.out


def test_handle_prints_unknown_view(command, capsys):
    def fake_collect_templates(options):
        command.names["missing-view"].append(("/tpl/index.html", 2))

    with patch.object(command, "collect_templates", side_effect=fake_collect_templates), \
         patch.object(command, "collect_views"):
        command.handle(no_color=True, urlconf="ROOT_URLCONF", ignore_apps=["admin"])

    captured = capsys.readouterr()
    assert "missing-view" in captured.out or "UNKNOWN" in captured.out


def test_collect_views_partial_func(command):
    command.views = {}

    def base_view(request):
        pass

    partial_func = functools.partial(base_view, extra="value")

    view_functions = [(partial_func, "^home/$", "home")]
    options = {"urlconf": "ROOT_URLCONF"}
    mock_urlconf = MagicMock()

    with patch(
        "django_extensions.management.commands.verify_named_urls.settings"
    ) as mock_settings, \
         patch(
             "django_extensions.management.commands.verify_named_urls.extract_views_from_urlpatterns",
             return_value=view_functions,
         ), \
         patch("builtins.__import__", return_value=mock_urlconf):
        mock_settings.ROOT_URLCONF = "myapp.urls"
        command.collect_views(options)

    assert "home" in command.views
    assert command.views["home"][0] == "base_view"


class _CallableInstance:
    def __call__(self, request):
        pass


def test_collect_views_callable_instance_without_name(command):
    command.views = {}

    callable_instance = _CallableInstance()

    view_functions = [(callable_instance, "^path/$", "view_name")]
    options = {"urlconf": "ROOT_URLCONF"}
    mock_urlconf = MagicMock()

    with patch(
        "django_extensions.management.commands.verify_named_urls.settings"
    ) as mock_settings, \
         patch(
             "django_extensions.management.commands.verify_named_urls.extract_views_from_urlpatterns",
             return_value=view_functions,
         ), \
         patch("builtins.__import__", return_value=mock_urlconf):
        mock_settings.ROOT_URLCONF = "myapp.urls"
        command.collect_views(options)

    assert "view_name" in command.views
    assert command.views["view_name"][0] == "_CallableInstance()"


def test_collect_views_func_without_name_or_class(command):
    command.views = {}

    mock_func = MagicMock(spec=["__call__"])

    view_functions = [(mock_func, "^other/$", "other_view")]
    options = {"urlconf": "ROOT_URLCONF"}
    mock_urlconf = MagicMock()

    with patch(
        "django_extensions.management.commands.verify_named_urls.settings"
    ) as mock_settings, \
         patch(
             "django_extensions.management.commands.verify_named_urls.extract_views_from_urlpatterns",
             return_value=view_functions,
         ), \
         patch("builtins.__import__", return_value=mock_urlconf):
        mock_settings.ROOT_URLCONF = "myapp.urls"
        command.collect_views(options)

    assert "other_view" in command.views
