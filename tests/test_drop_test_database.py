import os
import warnings
from io import StringIO
from unittest.mock import MagicMock, patch, call

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DEFAULT_DB_ALIAS
from django.db.backends.base.creation import TEST_DATABASE_PREFIX

from django_extensions.utils.deprecation import RemovedInNextVersionWarning


SQLITE_ENGINE = "django.db.backends.sqlite3"
UNKNOWN_ENGINE = "unknown.engine"


def make_options(**kwargs):
    defaults = {
        "database": DEFAULT_DB_ALIAS,
        "router": DEFAULT_DB_ALIAS,
        "user": None,
        "password": None,
        "dbname": None,
        "interactive": False,
        "verbosity": 1,
    }
    defaults.update(kwargs)
    return defaults


@pytest.fixture
def sqlite_db_settings(settings):
    settings.DATABASES = {
        "default": {
            "ENGINE": SQLITE_ENGINE,
            "NAME": "test.sqlite3",
        }
    }
    return settings


@pytest.fixture
def unknown_engine_settings(settings):
    settings.DATABASES = {
        "default": {
            "ENGINE": UNKNOWN_ENGINE,
            "NAME": "testdb",
        }
    }
    return settings


class TestAddArguments:
    def test_noinput_argument_exists(self):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        parser = cmd.create_parser("manage.py", "drop_test_database")
        # --noinput should set interactive=False
        opts = parser.parse_args(["--noinput"])
        assert opts.interactive is False

    def test_user_argument(self):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        parser = cmd.create_parser("manage.py", "drop_test_database")
        opts = parser.parse_args(["-U", "myuser"])
        assert opts.user == "myuser"

    def test_password_argument(self):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        parser = cmd.create_parser("manage.py", "drop_test_database")
        opts = parser.parse_args(["-P", "secret"])
        assert opts.password == "secret"

    def test_dbname_argument(self):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        parser = cmd.create_parser("manage.py", "drop_test_database")
        opts = parser.parse_args(["-D", "mydb"])
        assert opts.dbname == "mydb"

    def test_router_argument(self):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        parser = cmd.create_parser("manage.py", "drop_test_database")
        opts = parser.parse_args(["--router", "secondary"])
        assert opts.router == "secondary"

    def test_database_argument(self):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        parser = cmd.create_parser("manage.py", "drop_test_database")
        opts = parser.parse_args(["--database", "secondary"])
        assert opts.database == "secondary"

    def test_defaults(self):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        parser = cmd.create_parser("manage.py", "drop_test_database")
        opts = parser.parse_args([])
        assert opts.interactive is True
        assert opts.user is None
        assert opts.password is None
        assert opts.dbname is None
        assert opts.router == DEFAULT_DB_ALIAS
        assert opts.database == DEFAULT_DB_ALIAS


class TestHandleUnknownDatabase:
    def test_raises_on_unknown_database(self, settings):
        settings.DATABASES = {"default": {"ENGINE": SQLITE_ENGINE, "NAME": ":memory:"}}
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        with pytest.raises(CommandError, match="Unknown database nonexistent"):
            cmd.handle(**make_options(database="nonexistent"))

    def test_raises_on_unknown_engine(self, unknown_engine_settings):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        with pytest.raises(CommandError, match="Unknown database engine"):
            cmd.handle(**make_options())

    def test_raises_when_database_name_empty(self, settings):
        settings.DATABASES = {
            "default": {
                "ENGINE": SQLITE_ENGINE,
                "NAME": "test.db",
                "TEST": {"NAME": ""},
            }
        }
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        with pytest.raises(CommandError, match="DATABASE_NAME"):
            cmd.handle(**make_options())


class TestHandleRouterDeprecation:
    def test_router_option_emits_deprecation_warning(self, settings):
        settings.DATABASES = {
            "default": {
                "ENGINE": SQLITE_ENGINE,
                "NAME": "test.sqlite3",
            },
            "secondary": {
                "ENGINE": SQLITE_ENGINE,
                "NAME": "test.sqlite3",
            },
        }
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            with patch("os.path.isfile", return_value=False):
                cmd.handle(**make_options(router="secondary"))
            deprecation_warnings = [
                x for x in w if issubclass(x.category, RemovedInNextVersionWarning)
            ]
            assert len(deprecation_warnings) == 1
            assert "--router is deprecated" in str(deprecation_warnings[0].message)


class TestHandleInteractive:
    def test_cancelled_when_user_types_no(self, sqlite_db_settings):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        out = StringIO()
        cmd.stdout = out
        with patch("builtins.input", return_value="no"):
            with patch("builtins.print") as mock_print:
                result = cmd.handle(**make_options(interactive=True))
        mock_print.assert_called_with("Reset cancelled.")
        assert result is None

    def test_proceeds_when_user_types_yes(self, sqlite_db_settings):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        with patch("builtins.input", return_value="yes"):
            with patch("os.path.isfile", return_value=False):
                # Should not raise
                cmd.handle(**make_options(interactive=True))

    def test_prints_reset_successful_when_interactive(self, sqlite_db_settings):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        with patch("builtins.input", return_value="yes"):
            with patch("os.path.isfile", return_value=False):
                with patch("builtins.print") as mock_print:
                    cmd.handle(**make_options(interactive=True))
        mock_print.assert_called_with("Reset successful.")


class TestHandleSqlite:
    def test_sqlite_no_files_to_delete(self, sqlite_db_settings):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        with patch("os.path.isfile", return_value=False) as mock_isfile:
            cmd.handle(**make_options())
        # Should check for the primary test db name
        mock_isfile.assert_called()

    def test_sqlite_deletes_existing_files(self, sqlite_db_settings):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        expected_name = TEST_DATABASE_PREFIX + "test.sqlite3"
        clone1 = "test_test_1..sqlite3"

        # isfile returns True for primary and first clone, False for second
        isfile_results = {expected_name: True, clone1: False}

        def isfile_side_effect(name):
            return isfile_results.get(name, False)

        with patch("os.path.isfile", side_effect=isfile_side_effect):
            with patch("os.unlink") as mock_unlink:
                cmd.handle(**make_options())
        mock_unlink.assert_called_once_with(expected_name)

    def test_sqlite_stops_on_missing_file(self, sqlite_db_settings):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        with patch("os.path.isfile", return_value=False):
            with patch("os.unlink") as mock_unlink:
                cmd.handle(**make_options())
        mock_unlink.assert_not_called()

    def test_sqlite_handles_oserror(self, sqlite_db_settings):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        with patch("os.path.isfile", return_value=True):
            with patch("os.unlink", side_effect=OSError("permission denied")):
                # Should not raise - OSError is caught
                cmd.handle(**make_options())

    def test_sqlite_prints_reset_successful_verbosity2(self, sqlite_db_settings):
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        with patch("os.path.isfile", return_value=False):
            with patch("builtins.print") as mock_print:
                cmd.handle(**make_options(verbosity=2))
        mock_print.assert_called_with("Reset successful.")

    def test_sqlite_test_name_from_test_settings(self, settings):
        settings.DATABASES = {
            "default": {
                "ENGINE": SQLITE_ENGINE,
                "NAME": "mydb.sqlite3",
                "TEST": {"NAME": "/tmp/custom_test.db"},
            }
        }
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        checked_names = []

        def isfile_side_effect(name):
            checked_names.append(name)
            return False

        with patch("os.path.isfile", side_effect=isfile_side_effect):
            cmd.handle(**make_options())

        assert "/tmp/custom_test.db" in checked_names

    def test_sqlite_uses_dbname_option_when_no_name(self, settings):
        settings.DATABASES = {
            "default": {
                "ENGINE": SQLITE_ENGINE,
                "NAME": None,
            }
        }
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        checked_names = []

        def isfile_side_effect(name):
            checked_names.append(name)
            return False

        with patch("os.path.isfile", side_effect=isfile_side_effect):
            cmd.handle(**make_options(dbname="override.db"))

        expected = TEST_DATABASE_PREFIX + "override.db"
        assert expected in checked_names


class TestFormatFilename:
    """Test the inner format_filename function by exercising the sqlite path."""

    def test_format_filename_with_extension(self, settings):
        settings.DATABASES = {
            "default": {
                "ENGINE": SQLITE_ENGINE,
                "NAME": "mydb.sqlite3",
            }
        }
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        checked_names = []

        def isfile_side_effect(name):
            checked_names.append(name)
            # Return True for primary and first clone, then False
            return len(checked_names) <= 2

        with patch("os.path.isfile", side_effect=isfile_side_effect):
            with patch("os.unlink"):
                cmd.handle(**make_options())

        # The clone name should follow the format: test_mydb_1..sqlite3
        primary = TEST_DATABASE_PREFIX + "mydb.sqlite3"
        assert primary in checked_names
        # Second name should be clone with number
        if len(checked_names) > 1:
            clone = checked_names[1]
            assert "_1." in clone

    def test_format_filename_without_extension(self, settings):
        settings.DATABASES = {
            "default": {
                "ENGINE": SQLITE_ENGINE,
                "NAME": "mydb",
            }
        }
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        checked_names = []

        def isfile_side_effect(name):
            checked_names.append(name)
            return len(checked_names) <= 2

        with patch("os.path.isfile", side_effect=isfile_side_effect):
            with patch("os.unlink"):
                cmd.handle(**make_options())

        if len(checked_names) > 1:
            clone = checked_names[1]
            assert "_1." in clone


class TestGetDatabaseNames:
    """Test get_database_names inner function via the sqlite path."""

    def test_yields_primary_then_clones(self, settings):
        settings.DATABASES = {
            "default": {
                "ENGINE": SQLITE_ENGINE,
                "NAME": "mydb.sqlite3",
            }
        }
        from django_extensions.management.commands.drop_test_database import Command
        cmd = Command()
        checked_names = []

        def isfile_side_effect(name):
            checked_names.append(name)
            # Allow 3 iterations
            return len(checked_names) <= 3

        with patch("os.path.isfile", side_effect=isfile_side_effect):
            with patch("os.unlink"):
                cmd.handle(**make_options())

        primary = TEST_DATABASE_PREFIX + "mydb.sqlite3"
        assert checked_names[0] == primary
        # Should yield more (clones) after primary
        assert len(checked_names) >= 2
