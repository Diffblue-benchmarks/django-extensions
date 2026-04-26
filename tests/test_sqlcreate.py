import pytest
from io import StringIO
from unittest.mock import MagicMock, patch

from django.core.management.base import CommandError
from django.db import DEFAULT_DB_ALIAS

from django_extensions.management.commands.sqlcreate import Command


@pytest.fixture
def command():
    cmd = Command()
    cmd.stdout = StringIO()
    cmd.stderr = StringIO()
    return cmd


def test_add_arguments_router_option():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--router" in c for c in calls)


def test_add_arguments_database_option():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--database" in c for c in calls)


def test_add_arguments_drop_option():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--drop" in c for c in calls)


def test_handle_unknown_database(command):
    with patch("django_extensions.management.commands.sqlcreate.settings") as mock_settings:
        mock_settings.DATABASES = {}
        with pytest.raises(CommandError, match="Unknown database"):
            command.handle(database="nonexistent", router=DEFAULT_DB_ALIAS, drop=False)


def test_handle_sqlite_engine(command, capsys):
    with patch("django_extensions.management.commands.sqlcreate.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": ":memory:",
                "USER": "",
                "PASSWORD": "",
                "HOST": "",
            }
        }
        command.handle(database="default", router=DEFAULT_DB_ALIAS, drop=False)
    captured = capsys.readouterr()
    assert "migrate" in captured.err or "sqlite3" in captured.err


def test_handle_mysql_engine(command, capsys):
    with patch("django_extensions.management.commands.sqlcreate.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.mysql",
                "NAME": "mydb",
                "USER": "myuser",
                "PASSWORD": "mypass",
                "HOST": "localhost",
            }
        }
        command.handle(database="default", router=DEFAULT_DB_ALIAS, drop=False)
    captured = capsys.readouterr()
    assert "CREATE DATABASE" in captured.out
    assert "GRANT ALL PRIVILEGES" in captured.out
    assert "utf8mb4" in captured.out


def test_handle_postgresql_engine_with_user_and_pass(command, capsys):
    with patch("django_extensions.management.commands.sqlcreate.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": "pgdb",
                "USER": "pguser",
                "PASSWORD": "pgpass",
                "HOST": "localhost",
            }
        }
        command.handle(database="default", router=DEFAULT_DB_ALIAS, drop=False)
    captured = capsys.readouterr()
    assert "CREATE USER" in captured.out
    assert "CREATE DATABASE" in captured.out
    assert "GRANT ALL PRIVILEGES" in captured.out


def test_handle_postgresql_engine_drop(command, capsys):
    with patch("django_extensions.management.commands.sqlcreate.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": "pgdb",
                "USER": "pguser",
                "PASSWORD": "pgpass",
                "HOST": "localhost",
            }
        }
        command.handle(database="default", router=DEFAULT_DB_ALIAS, drop=True)
    captured = capsys.readouterr()
    assert "DROP DATABASE IF EXISTS" in captured.out
    assert "DROP USER IF EXISTS" in captured.out


def test_handle_postgresql_engine_no_user_no_pass(command, capsys):
    with patch("django_extensions.management.commands.sqlcreate.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": "pgdb",
                "USER": "",
                "PASSWORD": "",
                "HOST": "",
            }
        }
        command.handle(database="default", router=DEFAULT_DB_ALIAS, drop=False)
    captured = capsys.readouterr()
    assert "CREATE DATABASE" in captured.out
    assert "unix domain socket" in captured.out


def test_handle_unknown_engine_fallback(command, capsys):
    with patch("django_extensions.management.commands.sqlcreate.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "some.unknown.engine",
                "NAME": "mydb",
                "USER": "myuser",
                "PASSWORD": "mypass",
                "HOST": "",
            }
        }
        command.handle(database="default", router=DEFAULT_DB_ALIAS, drop=False)
    captured = capsys.readouterr()
    assert "CREATE DATABASE" in captured.out
    assert "GRANT ALL PRIVILEGES" in captured.out


def test_handle_router_deprecated_warning(command):
    with patch("django_extensions.management.commands.sqlcreate.settings") as mock_settings, \
         patch("django_extensions.management.commands.sqlcreate.warnings") as mock_warnings:
        mock_settings.DATABASES = {
            "myrouterdb": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": ":memory:",
                "USER": "",
                "PASSWORD": "",
                "HOST": "",
            }
        }
        command.handle(database=DEFAULT_DB_ALIAS, router="myrouterdb", drop=False)
    mock_warnings.warn.assert_called_once()
    warn_args = mock_warnings.warn.call_args[0]
    assert "--router is deprecated" in warn_args[0]


def test_handle_dbhost_blank_does_not_raise(command, capsys):
    # When HOST is blank, dbhost defaults to "localhost" internally (used in GRANT for MySQL)
    with patch("django_extensions.management.commands.sqlcreate.settings") as mock_settings, \
         patch("django_extensions.management.commands.sqlcreate.socket") as mock_socket:
        mock_socket.gethostname.return_value = "localhost"
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.mysql",
                "NAME": "mydb",
                "USER": "myuser",
                "PASSWORD": "mypass",
                "HOST": "",
            }
        }
        command.handle(database="default", router=DEFAULT_DB_ALIAS, drop=False)
    captured = capsys.readouterr()
    assert "localhost" in captured.out
