import pytest
import warnings
from unittest.mock import patch, MagicMock, call

from django.core.management import CommandError
from django.db import DEFAULT_DB_ALIAS

from django_extensions.management.commands.reset_schema import Command


def _make_parser_options(cmd, extra_args=None):
    parser = cmd.create_parser("manage.py", "reset_schema")
    args = extra_args or []
    opts = parser.parse_args(args)
    return vars(opts)


class TestAddArguments:
    def test_add_arguments_noinput_default_true(self):
        cmd = Command()
        options = _make_parser_options(cmd, [])
        assert options["interactive"] is True

    def test_add_arguments_noinput_flag(self):
        cmd = Command()
        options = _make_parser_options(cmd, ["--noinput"])
        assert options["interactive"] is False

    def test_add_arguments_router_default(self):
        cmd = Command()
        options = _make_parser_options(cmd, [])
        assert options["router"] == DEFAULT_DB_ALIAS

    def test_add_arguments_router_custom(self):
        cmd = Command()
        options = _make_parser_options(cmd, ["-R", "secondary"])
        assert options["router"] == "secondary"

    def test_add_arguments_database_default(self):
        cmd = Command()
        options = _make_parser_options(cmd, [])
        assert options["database"] == DEFAULT_DB_ALIAS

    def test_add_arguments_database_custom(self):
        cmd = Command()
        options = _make_parser_options(cmd, ["--database", "mydb"])
        assert options["database"] == "mydb"

    def test_add_arguments_schema_default(self):
        cmd = Command()
        options = _make_parser_options(cmd, [])
        assert options["schema"] == "public"

    def test_add_arguments_schema_custom(self):
        cmd = Command()
        options = _make_parser_options(cmd, ["-S", "myschema"])
        assert options["schema"] == "myschema"


POSTGRESQL_ENGINE = "django.db.backends.postgresql"
SQLITE_ENGINE = "django.db.backends.sqlite3"


class TestHandleRouterDeprecation:
    def test_handle_router_option_emits_deprecation_warning(self):
        cmd = Command()
        fake_databases = {
            "secondary": {"ENGINE": POSTGRESQL_ENGINE, "NAME": "testdb"},
        }
        mock_cursor = MagicMock()
        mock_cursor.__enter__ = MagicMock(return_value=mock_cursor)
        mock_cursor.__exit__ = MagicMock(return_value=False)
        mock_connection = MagicMock()
        mock_connection.cursor.return_value = mock_cursor

        with patch("django.conf.settings.DATABASES", fake_databases), \
             patch("django_extensions.management.commands.reset_schema.connections", {
                 "secondary": mock_connection
             }):
            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter("always")
                cmd.handle(router="secondary", database=DEFAULT_DB_ALIAS, schema="public", interactive=False)
                assert any("--router is deprecated" in str(warning.message) for warning in w)

    def test_handle_router_uses_router_database(self):
        cmd = Command()
        fake_databases = {
            "secondary": {"ENGINE": POSTGRESQL_ENGINE, "NAME": "testdb"},
        }
        mock_cursor = MagicMock()
        mock_cursor.__enter__ = MagicMock(return_value=mock_cursor)
        mock_cursor.__exit__ = MagicMock(return_value=False)
        mock_connection = MagicMock()
        mock_connection.cursor.return_value = mock_cursor

        with patch("django.conf.settings.DATABASES", fake_databases), \
             patch("django_extensions.management.commands.reset_schema.connections", {
                 "secondary": mock_connection
             }):
            with warnings.catch_warnings(record=True):
                warnings.simplefilter("always")
                cmd.handle(router="secondary", database=DEFAULT_DB_ALIAS, schema="public", interactive=False)
                mock_connection.cursor.assert_called_once()


class TestHandleUnknownDatabase:
    def test_handle_raises_for_unknown_database(self):
        cmd = Command()
        with patch("django.conf.settings.DATABASES", {}):
            with pytest.raises(CommandError, match="Unknown database"):
                cmd.handle(router=DEFAULT_DB_ALIAS, database="nonexistent", schema="public", interactive=False)


class TestHandleNonPostgresDatabase:
    def test_handle_raises_for_non_postgresql_engine(self):
        cmd = Command()
        fake_databases = {
            DEFAULT_DB_ALIAS: {"ENGINE": SQLITE_ENGINE, "NAME": ":memory:"},
        }
        with patch("django.conf.settings.DATABASES", fake_databases):
            with pytest.raises(CommandError, match="PostgreSQL"):
                cmd.handle(router=DEFAULT_DB_ALIAS, database=DEFAULT_DB_ALIAS, schema="public", interactive=False)


class TestHandleNonInteractive:
    def test_handle_executes_drop_and_create_schema(self):
        cmd = Command()
        fake_databases = {
            DEFAULT_DB_ALIAS: {"ENGINE": POSTGRESQL_ENGINE, "NAME": "testdb"},
        }
        mock_cursor = MagicMock()
        mock_cursor.__enter__ = MagicMock(return_value=mock_cursor)
        mock_cursor.__exit__ = MagicMock(return_value=False)
        mock_connection = MagicMock()
        mock_connection.cursor.return_value = mock_cursor

        with patch("django.conf.settings.DATABASES", fake_databases), \
             patch("django_extensions.management.commands.reset_schema.connections", {
                 DEFAULT_DB_ALIAS: mock_connection
             }):
            cmd.handle(router=DEFAULT_DB_ALIAS, database=DEFAULT_DB_ALIAS, schema="public", interactive=False)

        mock_cursor.execute.assert_any_call("DROP SCHEMA public CASCADE")
        mock_cursor.execute.assert_any_call("CREATE SCHEMA public")

    def test_handle_non_interactive_custom_schema(self):
        cmd = Command()
        fake_databases = {
            DEFAULT_DB_ALIAS: {"ENGINE": POSTGRESQL_ENGINE, "NAME": "testdb"},
        }
        mock_cursor = MagicMock()
        mock_cursor.__enter__ = MagicMock(return_value=mock_cursor)
        mock_cursor.__exit__ = MagicMock(return_value=False)
        mock_connection = MagicMock()
        mock_connection.cursor.return_value = mock_cursor

        with patch("django.conf.settings.DATABASES", fake_databases), \
             patch("django_extensions.management.commands.reset_schema.connections", {
                 DEFAULT_DB_ALIAS: mock_connection
             }):
            cmd.handle(router=DEFAULT_DB_ALIAS, database=DEFAULT_DB_ALIAS, schema="myschema", interactive=False)

        mock_cursor.execute.assert_any_call("DROP SCHEMA myschema CASCADE")
        mock_cursor.execute.assert_any_call("CREATE SCHEMA myschema")


class TestHandleInteractive:
    def test_handle_interactive_yes_executes_sql(self):
        cmd = Command()
        fake_databases = {
            DEFAULT_DB_ALIAS: {"ENGINE": POSTGRESQL_ENGINE, "NAME": "testdb"},
        }
        mock_cursor = MagicMock()
        mock_cursor.__enter__ = MagicMock(return_value=mock_cursor)
        mock_cursor.__exit__ = MagicMock(return_value=False)
        mock_connection = MagicMock()
        mock_connection.cursor.return_value = mock_cursor

        with patch("django.conf.settings.DATABASES", fake_databases), \
             patch("django_extensions.management.commands.reset_schema.connections", {
                 DEFAULT_DB_ALIAS: mock_connection
             }), \
             patch("builtins.input", return_value="yes"):
            cmd.handle(router=DEFAULT_DB_ALIAS, database=DEFAULT_DB_ALIAS, schema="public", interactive=True)

        mock_cursor.execute.assert_any_call("DROP SCHEMA public CASCADE")

    def test_handle_interactive_no_cancels(self, capsys):
        cmd = Command()
        fake_databases = {
            DEFAULT_DB_ALIAS: {"ENGINE": POSTGRESQL_ENGINE, "NAME": "testdb"},
        }
        mock_connection = MagicMock()

        with patch("django.conf.settings.DATABASES", fake_databases), \
             patch("django_extensions.management.commands.reset_schema.connections", {
                 DEFAULT_DB_ALIAS: mock_connection
             }), \
             patch("builtins.input", return_value="no"):
            cmd.handle(router=DEFAULT_DB_ALIAS, database=DEFAULT_DB_ALIAS, schema="public", interactive=True)

        mock_connection.cursor.assert_not_called()
        captured = capsys.readouterr()
        assert "Reset cancelled." in captured.out
