import warnings
import pytest
import django.core.management.color as color

from django_extensions.management.shells import (
    get_app_name,
    import_items,
    import_objects,
)
from django_extensions.utils.deprecation import RemovedInNextVersionWarning


# Use a style object that captures output simply
class MockStyle:
    def SQL_COLTYPE(self, s):
        return s

    def SQL_TABLE(self, s):
        return s

    def ERROR(self, s):
        return s


STYLE = MockStyle()


# ---- get_app_name ----

def test_get_app_name_simple():
    assert get_app_name("testapp.models.foo") == "testapp"


def test_get_app_name_nested():
    assert get_app_name("some.testapp.models.foo") == "testapp"


def test_get_app_name_double_models():
    assert get_app_name("some.models.testapp.models.foo") == "testapp"


def test_get_app_name_no_models():
    assert get_app_name("testapp.foo") == "testapp"


def test_get_app_name_nested_no_models():
    assert get_app_name("some.testapp.foo") == "testapp"


def test_get_app_name_single_part():
    # IndexError path: single element -> returns mod_name itself
    assert get_app_name("testapp") == "testapp"


# ---- import_items ----

def test_import_items_new_style_from_import():
    directives = ["from django.conf import settings"]
    result = import_items(directives, STYLE, quiet_load=True)
    from django.conf import settings as django_settings
    assert result.get("settings") is django_settings


def test_import_items_new_style_import():
    directives = ["import os"]
    result = import_items(directives, STYLE, quiet_load=True)
    import os
    assert result.get("os") is os


def test_import_items_new_style_import_as():
    directives = ["import os as operating_system"]
    result = import_items(directives, STYLE, quiet_load=True)
    import os
    assert result.get("operating_system") is os


def test_import_items_new_style_import_star():
    directives = ["from django.db.models import *"]
    result = import_items(directives, STYLE, quiet_load=True)
    assert "Model" in result


def test_import_items_invalid_statement_not_quiet(capsys):
    directives = ["x = 1 + 2"]
    result = import_items(directives, STYLE, quiet_load=False)
    assert result == {}


def test_import_items_attribute_error_caught_as_import_error(capsys):
    # AttributeError is raised as ImportError internally, then caught by outer handler
    directives = ["from django.conf import nonexistent_attr_xyz"]
    result = import_items(directives, STYLE, quiet_load=True)
    assert result == {}


def test_import_items_import_error_quiet():
    directives = ["from nonexistent_pkg_xyz import something"]
    result = import_items(directives, STYLE, quiet_load=True)
    assert result == {}


def test_import_items_import_error_not_quiet(capsys):
    directives = ["from nonexistent_pkg_xyz import something"]
    result = import_items(directives, STYLE, quiet_load=False)
    assert result == {}


def test_import_items_old_style_string_warns():
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        result = import_items(["os"], STYLE, quiet_load=True)
        assert any(issubclass(warning.category, RemovedInNextVersionWarning) for warning in w)
    import os
    assert result.get("os") is os


def test_import_items_old_style_tuple_list():
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        result = import_items([("django.conf", ["settings"])], STYLE, quiet_load=True)
    from django.conf import settings as django_settings
    assert result.get("settings") is django_settings


def test_import_items_old_style_tuple_classname():
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        result = import_items([("django.conf", "settings")], STYLE, quiet_load=True)
    from django.conf import settings as django_settings
    assert result.get("settings") is django_settings


def test_import_items_old_style_tuple_star():
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        result = import_items([("django.db.models", "*")], STYLE, quiet_load=True)
    assert "Model" in result


def test_import_items_old_style_non_string_module(capsys):
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        result = import_items([(123, "something")], STYLE, quiet_load=False)
    assert result == {}


def test_import_items_old_style_invalid_names(capsys):
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        result = import_items([("django.conf", 42)], STYLE, quiet_load=False)
    assert result == {}


def test_import_items_old_style_invalid_directive(capsys):
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        result = import_items([("a", "b", "c")], STYLE, quiet_load=True)
    assert result == {}


def test_import_items_prints_output_not_quiet(capsys):
    directives = ["from django.conf import settings"]
    import_items(directives, STYLE, quiet_load=False)
    captured = capsys.readouterr()
    assert "settings" in captured.out


def test_import_items_empty():
    result = import_items([], STYLE, quiet_load=True)
    assert result == {}


def test_import_items_old_style_attribute_error_not_quiet(capsys):
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        result = import_items([("django.conf", ["nonexistent_xyz"])], STYLE, quiet_load=False)
    assert result == {}


# ---- import_objects ----

@pytest.mark.django_db
def test_import_objects_basic(settings):
    settings.SHELL_PLUS_DJANGO_IMPORTS = True
    options = {"quiet_load": True, "dont_load": []}
    result = import_objects(options, STYLE)
    assert isinstance(result, dict)
    # Should have imported django standard objects like settings
    assert "settings" in result


@pytest.mark.django_db
def test_import_objects_dont_load_all(settings):
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": True, "dont_load": ["*"]}
    result = import_objects(options, STYLE)
    assert isinstance(result, dict)


@pytest.mark.django_db
def test_import_objects_with_dont_load(settings):
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": True, "dont_load": ["auth"]}
    result = import_objects(options, STYLE)
    assert isinstance(result, dict)


@pytest.mark.django_db
def test_import_objects_pre_imports(settings):
    settings.SHELL_PLUS_PRE_IMPORTS = ["import os"]
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": True, "dont_load": []}
    result = import_objects(options, STYLE)
    assert "os" in result


@pytest.mark.django_db
def test_import_objects_post_imports(settings):
    settings.SHELL_PLUS_POST_IMPORTS = ["import sys"]
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": True, "dont_load": []}
    result = import_objects(options, STYLE)
    assert "sys" in result


@pytest.mark.django_db
def test_import_objects_extra_imports(settings):
    settings.SHELL_PLUS_IMPORTS = ["import os"]
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": True, "dont_load": []}
    result = import_objects(options, STYLE)
    assert "os" in result


@pytest.mark.django_db
def test_import_objects_not_quiet_prints(settings, capsys):
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": False, "dont_load": ["*"]}
    import_objects(options, STYLE)
    captured = capsys.readouterr()
    assert "Shell Plus" in captured.out


@pytest.mark.django_db
def test_import_objects_model_aliases(settings):
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    settings.SHELL_PLUS_MODEL_ALIASES = {"auth": {"User": "AuthUser"}}
    options = {"quiet_load": True, "dont_load": []}
    result = import_objects(options, STYLE)
    assert isinstance(result, dict)


@pytest.mark.django_db
def test_import_objects_app_prefixes(settings):
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    settings.SHELL_PLUS_APP_PREFIXES = {"auth": "auth"}
    options = {"quiet_load": True, "dont_load": []}
    result = import_objects(options, STYLE)
    assert isinstance(result, dict)
