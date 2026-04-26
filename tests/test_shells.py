import warnings
import traceback
import pytest
import django.core.management.color as color
from unittest.mock import patch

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


# ---- perform_automatic_imports (lines 340-344, 351) ----

@pytest.mark.django_db
def test_perform_automatic_imports_not_quiet_prints_model_imports(settings, capsys):
    """Covers line 351: print inside `if not quiet_load` after successful model imports."""
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": False, "dont_load": []}
    import_objects(options, STYLE)
    captured = capsys.readouterr()
    assert "from" in captured.out


@pytest.mark.django_db
def test_perform_automatic_imports_import_error_not_quiet(settings, capsys):
    """Covers lines 340-344: ImportError path with quiet_load=False prints error message."""
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": False, "dont_load": [], "traceback": False}
    with patch("django_extensions.management.shells.import_string", side_effect=ImportError("test error")):
        import_objects(options, STYLE)
    captured = capsys.readouterr()
    assert "Failed to import" in captured.out


@pytest.mark.django_db
def test_perform_automatic_imports_import_error_quiet(settings):
    """Covers lines 340-341, 343: ImportError path with quiet_load=True suppresses output."""
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": True, "dont_load": [], "traceback": False}
    with patch("django_extensions.management.shells.import_string", side_effect=ImportError("test error")):
        result = import_objects(options, STYLE)
    assert isinstance(result, dict)


@pytest.mark.django_db
def test_perform_automatic_imports_import_error_with_traceback(settings):
    """Covers lines 340-342: ImportError path with traceback=True calls traceback.print_exc."""
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": True, "dont_load": [], "traceback": True}
    with patch("django_extensions.management.shells.import_string", side_effect=ImportError("test error")):
        with patch("django_extensions.management.shells.traceback.print_exc") as mock_print_exc:
            import_objects(options, STYLE)
    mock_print_exc.assert_called()


@pytest.mark.django_db
def test_import_objects_pre_imports_not_quiet_prints(settings, capsys):
    """Covers line 374: print '# Shell Plus User Pre Imports' when SHELL_PLUS_PRE_IMPORTS and not quiet_load."""
    settings.SHELL_PLUS_PRE_IMPORTS = ["import os"]
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": False, "dont_load": ["*"]}
    import_objects(options, STYLE)
    captured = capsys.readouterr()
    assert "Shell Plus User Pre Imports" in captured.out


@pytest.mark.django_db
def test_import_objects_django_imports_not_quiet_prints(settings, capsys):
    """Covers line 419: print '# Shell Plus Django Imports' when SHELL_PLUS_DJANGO_IMPORTS=True and not quiet_load."""
    settings.SHELL_PLUS_DJANGO_IMPORTS = True
    options = {"quiet_load": False, "dont_load": ["*"]}
    import_objects(options, STYLE)
    captured = capsys.readouterr()
    assert "Shell Plus Django Imports" in captured.out


@pytest.mark.django_db
def test_import_objects_user_imports_not_quiet_prints(settings, capsys):
    """Covers line 427: print '# Shell Plus User Imports' when SHELL_PLUS_IMPORTS and not quiet_load."""
    settings.SHELL_PLUS_IMPORTS = ["import os"]
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": False, "dont_load": ["*"]}
    import_objects(options, STYLE)
    captured = capsys.readouterr()
    assert "Shell Plus User Imports" in captured.out


@pytest.mark.django_db
def test_import_objects_post_imports_not_quiet_prints(settings, capsys):
    """Covers line 436: print '# Shell Plus User Post Imports' when SHELL_PLUS_POST_IMPORTS and not quiet_load."""
    settings.SHELL_PLUS_POST_IMPORTS = ["import sys"]
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": False, "dont_load": ["*"]}
    import_objects(options, STYLE)
    captured = capsys.readouterr()
    assert "Shell Plus User Post Imports" in captured.out


@pytest.mark.django_db
def test_import_objects_dont_load_specific_model(settings):
    """Covers line 400: continue when specific 'app.Model' is in dont_load."""
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": True, "dont_load": ["auth.User"]}
    result = import_objects(options, STYLE)
    assert isinstance(result, dict)
    assert "User" not in result


@pytest.mark.django_db
def test_import_objects_subclasses_import_not_quiet(settings, capsys):
    """Covers lines 305-307: SHELL_PLUS_SUBCLASSES_IMPORT with quiet_load=False prints header."""
    settings.SHELL_PLUS_SUBCLASSES_IMPORT = ["django.db.models.Model"]
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": False, "dont_load": ["*"]}
    with patch("django_extensions.management.shells.SubclassesFinder") as mock_finder:
        mock_finder.return_value.collect_subclasses.return_value = {}
        import_objects(options, STYLE)
    captured = capsys.readouterr()
    assert "Shell Plus Subclasses Imports" in captured.out


@pytest.mark.django_db
def test_import_objects_subclasses_import_quiet(settings):
    """Covers lines 304, 307: SHELL_PLUS_SUBCLASSES_IMPORT with quiet_load=True still runs import."""
    settings.SHELL_PLUS_SUBCLASSES_IMPORT = ["django.db.models.Model"]
    settings.SHELL_PLUS_DJANGO_IMPORTS = False
    options = {"quiet_load": True, "dont_load": ["*"]}
    with patch("django_extensions.management.shells.SubclassesFinder") as mock_finder:
        mock_finder.return_value.collect_subclasses.return_value = {}
        result = import_objects(options, STYLE)
    assert isinstance(result, dict)


@pytest.mark.django_db
def test_import_objects_mongoengine_mocked(settings):
    """Covers lines 367, 379-387: mongoengine path via mocking the import."""
    import sys
    fake_registry = {"myapp.MyDoc": type("MyDoc", (), {"__module__": "myapp.models"})}
    fake_mongoengine_base = type(sys)("mongoengine.base")
    fake_mongoengine_base._document_registry = fake_registry
    fake_mongoengine = type(sys)("mongoengine")
    with patch.dict(sys.modules, {"mongoengine": fake_mongoengine, "mongoengine.base": fake_mongoengine_base}):
        settings.SHELL_PLUS_DJANGO_IMPORTS = False
        options = {"quiet_load": True, "dont_load": []}
        result = import_objects(options, STYLE)
    assert isinstance(result, dict)


@pytest.mark.django_db
def test_import_objects_mongoengine_dont_load_skips(settings):
    """Covers lines 383-384: mongoengine model skipped when app_name is in dont_load."""
    import sys
    fake_registry = {"myapp.MyDoc": type("MyDoc", (), {"__module__": "myapp.models"})}
    fake_mongoengine_base = type(sys)("mongoengine.base")
    fake_mongoengine_base._document_registry = fake_registry
    fake_mongoengine = type(sys)("mongoengine")
    with patch.dict(sys.modules, {"mongoengine": fake_mongoengine, "mongoengine.base": fake_mongoengine_base}):
        settings.SHELL_PLUS_DJANGO_IMPORTS = False
        options = {"quiet_load": True, "dont_load": ["myapp"]}
        result = import_objects(options, STYLE)
    assert isinstance(result, dict)


# ---- import_items: uncovered lines 88-91, 95-96, 101, 159, 213, 223, 239 ----

def test_import_items_parse_error_not_quiet(capsys):
    """Lines 88-91: ast.parse raises Exception, quiet_load=False prints error."""
    directives = ["import @invalid"]
    result = import_items(directives, STYLE, quiet_load=False)
    assert result == {}
    captured = capsys.readouterr()
    assert "Error parsing" in captured.out


def test_import_items_non_import_statement_not_quiet(capsys):
    """Lines 95-96, 101: directive with non-import body, quiet_load=False prints error."""
    directives = ["import os\nx = 1"]
    result = import_items(directives, STYLE, quiet_load=False)
    captured = capsys.readouterr()
    assert "Only specify import statements" in captured.out


def test_import_items_non_import_statement_quiet():
    """Line 101: directive with non-import body, quiet_load=True still continues."""
    directives = ["import os\nx = 1"]
    result = import_items(directives, STYLE, quiet_load=True)
    assert result == {}


def test_import_items_old_style_string_not_quiet(capsys):
    """Line 159: old-style string directive with quiet_load=False prints import line."""
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        result = import_items(["os"], STYLE, quiet_load=False)
    import os
    assert result.get("os") is os
    captured = capsys.readouterr()
    assert "import os" in captured.out


def test_import_items_old_style_tuple_star_not_quiet(capsys):
    """Line 213: old-style tuple star import with quiet_load=False prints output."""
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        result = import_items([("django.db.models", "*")], STYLE, quiet_load=False)
    assert "Model" in result
    captured = capsys.readouterr()
    assert "import *" in captured.out


def test_import_items_old_style_tuple_classname_not_quiet(capsys):
    """Line 223: old-style tuple single name import with quiet_load=False prints output."""
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        result = import_items([("django.conf", "settings")], STYLE, quiet_load=False)
    from django.conf import settings as django_settings
    assert result.get("settings") is django_settings
    captured = capsys.readouterr()
    assert "import settings" in captured.out


def test_import_items_old_style_invalid_directive_not_quiet(capsys):
    """Line 239: old-style invalid directive with quiet_load=False prints error."""
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        result = import_items([42], STYLE, quiet_load=False)
    assert result == {}
    captured = capsys.readouterr()
    assert "Unable to import" in captured.out
