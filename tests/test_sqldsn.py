import pytest
from io import StringIO
from unittest.mock import patch

from django.core.management.base import CommandError
from django.db import DEFAULT_DB_ALIAS

from django_extensions.management.commands.sqldsn import (
    Command,
    _sqlite_name,
    _mysql_keyvalue,
    _mysql_args,
    _postgresql_keyvalue,
    _postgresql_kwargs,
    _postgresql_pgpass,
    _uri,
)


@pytest.fixture
def command():
    cmd = Command()
    cmd.stdout = StringIO()
    cmd.stderr = StringIO()
    return cmd


# Tests for _sqlite_name
def test_sqlite_name_returns_dbname():
    result = _sqlite_name("localhost", None, "mydb", "user", "pass")
    assert result == "mydb"


def test_sqlite_name_ignores_host_and_port():
    result = _sqlite_name("ignored_host", 5432, "testdb", "testuser", "testpass")
    assert result == "testdb"


# Tests for _mysql_keyvalue
def test_mysql_keyvalue_without_port():
    result = _mysql_keyvalue("localhost", None, "mydb", "user", "pass")
    assert 'host="localhost"' in result
    assert 'db="mydb"' in result
    assert 'user="user"' in result
    assert 'passwd="pass"' in result
    assert "port" not in result


def test_mysql_keyvalue_with_port():
    result = _mysql_keyvalue("localhost", 3306, "mydb", "user", "pass")
    assert 'port="3306"' in result


# Tests for _mysql_args
def test_mysql_args_without_port():
    result = _mysql_args("localhost", None, "mydb", "user", "pass")
    assert '-h "localhost"' in result
    assert '-D "mydb"' in result
    assert '-u "user"' in result
    assert '-p "pass"' in result
    assert "-P" not in result


def test_mysql_args_with_port():
    result = _mysql_args("localhost", 3306, "mydb", "user", "pass")
    assert "-P 3306" in result


# Tests for _postgresql_keyvalue
def test_postgresql_keyvalue_without_port():
    result = _postgresql_keyvalue("localhost", None, "mydb", "user", "pass")
    assert "host='localhost'" in result
    assert "dbname='mydb'" in result
    assert "user='user'" in result
    assert "password='pass'" in result
    assert "port" not in result


def test_postgresql_keyvalue_with_port():
    result = _postgresql_keyvalue("localhost", 5432, "mydb", "user", "pass")
    assert "port='5432'" in result


# Tests for _postgresql_kwargs
def test_postgresql_kwargs_without_port():
    result = _postgresql_kwargs("localhost", None, "mydb", "user", "pass")
    assert "host='localhost'" in result
    assert "database='mydb'" in result
    assert "user='user'" in result
    assert "password='pass'" in result
    assert "port" not in result


def test_postgresql_kwargs_with_port():
    result = _postgresql_kwargs("localhost", 5432, "mydb", "user", "pass")
    assert "port=5432" in result


# Tests for _postgresql_pgpass
def test_postgresql_pgpass_returns_colon_joined():
    result = _postgresql_pgpass("localhost", 5432, "mydb", "user", "pass")
    assert result == "localhost:5432:mydb:user:pass"


def test_postgresql_pgpass_with_none_port():
    result = _postgresql_pgpass("localhost", None, "mydb", "user", "pass")
    assert result == "localhost:None:mydb:user:pass"


# Tests for _uri
def test_uri_basic():
    inner = _uri("postgresql")
    result = inner("localhost", None, "mydb", "user", "pass")
    assert result == "postgresql://user:pass@localhost/mydb"


def test_uri_with_port():
    inner = _uri("mysql")
    result = inner("localhost", 3306, "mydb", "user", "pass")
    assert result == "mysql://user:pass@localhost:3306/mydb"


def test_uri_without_user():
    inner = _uri("sqlite")
    result = inner("", None, "/path/to/db", "", "")
    assert result == "sqlite:////path/to/db"


def test_uri_without_password():
    inner = _uri("postgresql")
    result = inner("localhost", None, "mydb", "user", "")
    assert result == "postgresql://user@localhost/mydb"


def test_uri_sqlite_engine():
    inner = _uri("sqlite")
    result = inner("", None, "mydb", "", "")
    assert result.startswith("sqlite://")


# Tests for Command.add_arguments
def test_add_arguments_has_router_option():
    from unittest.mock import MagicMock
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    all_calls = str(parser.add_argument.call_args_list) + str(
        parser.add_mutually_exclusive_group.return_value.add_argument.call_args_list
    )
    assert "--router" in all_calls or "-R" in all_calls


def test_add_arguments_has_database_option():
    from unittest.mock import MagicMock
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    all_calls = str(parser.add_argument.call_args_list) + str(
        parser.add_mutually_exclusive_group.return_value.add_argument.call_args_list
    )
    assert "--database" in all_calls


def test_add_arguments_has_style_option():
    from unittest.mock import MagicMock
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = str(parser.add_argument.call_args_list)
    assert "--style" in calls or "-s" in calls


def test_add_arguments_has_quiet_option():
    from unittest.mock import MagicMock
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = str(parser.add_argument.call_args_list)
    assert "--quiet" in calls or "-q" in calls


# Tests for Command.handle
def test_handle_uses_default_database(command):
    with patch("django_extensions.management.commands.sqldsn.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": "test.db",
                "USER": "",
                "PASSWORD": "",
                "HOST": "",
                "PORT": "",
            }
        }
        options = {
            "all": False,
            "database": "default",
            "router": DEFAULT_DB_ALIAS,
            "style": None,
            "quiet": True,
        }
        output = StringIO()
        with patch("sys.stdout", output):
            command.handle(**options)
        assert "test.db" in output.getvalue()


def test_handle_all_databases(command):
    with patch("django_extensions.management.commands.sqldsn.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": "default.db",
                "USER": "",
                "PASSWORD": "",
                "HOST": "",
                "PORT": "",
            },
            "secondary": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": "secondary.db",
                "USER": "",
                "PASSWORD": "",
                "HOST": "",
                "PORT": "",
            },
        }
        options = {
            "all": True,
            "database": "default",
            "router": DEFAULT_DB_ALIAS,
            "style": None,
            "quiet": True,
        }
        output = StringIO()
        with patch("sys.stdout", output):
            command.handle(**options)
        result = output.getvalue()
        assert "default.db" in result
        assert "secondary.db" in result


def test_handle_router_deprecated(command):
    import warnings
    from django_extensions.utils.deprecation import RemovedInNextVersionWarning

    with patch("django_extensions.management.commands.sqldsn.settings") as mock_settings:
        mock_settings.DATABASES = {
            "myrouter": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": "router.db",
                "USER": "",
                "PASSWORD": "",
                "HOST": "",
                "PORT": "",
            }
        }
        options = {
            "all": False,
            "database": DEFAULT_DB_ALIAS,
            "router": "myrouter",
            "style": None,
            "quiet": True,
        }
        output = StringIO()
        with patch("sys.stdout", output):
            with pytest.warns(RemovedInNextVersionWarning):
                command.handle(**options)
        assert "router.db" in output.getvalue()


# Tests for Command.show_dsn
def test_show_dsn_unknown_database_raises(command):
    with patch("django_extensions.management.commands.sqldsn.settings") as mock_settings:
        mock_settings.DATABASES = {}
        with pytest.raises(CommandError, match="Unknown database"):
            command.show_dsn("nonexistent", {"quiet": False, "style": None})


def test_show_dsn_sqlite_default_style(command):
    with patch("django_extensions.management.commands.sqldsn.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": "mydb.sqlite3",
                "USER": "",
                "PASSWORD": "",
                "HOST": "",
                "PORT": "",
            }
        }
        output = StringIO()
        with patch("sys.stdout", output):
            command.show_dsn("default", {"quiet": True, "style": None})
        assert "mydb.sqlite3" in output.getvalue()


def test_show_dsn_sqlite_quiet_false(command):
    with patch("django_extensions.management.commands.sqldsn.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": "mydb.sqlite3",
                "USER": "",
                "PASSWORD": "",
                "HOST": "",
                "PORT": "",
            }
        }
        output = StringIO()
        with patch("sys.stdout", output):
            command.show_dsn("default", {"quiet": False, "style": None})
        result = output.getvalue()
        assert "mydb.sqlite3" in result
        assert "default" in result


def test_show_dsn_mysql_keyvalue(command):
    with patch("django_extensions.management.commands.sqldsn.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.mysql",
                "NAME": "mydb",
                "USER": "root",
                "PASSWORD": "secret",
                "HOST": "localhost",
                "PORT": "",
            }
        }
        output = StringIO()
        with patch("sys.stdout", output):
            command.show_dsn("default", {"quiet": True, "style": "keyvalue"})
        result = output.getvalue()
        assert 'host="localhost"' in result
        assert 'db="mydb"' in result


def test_show_dsn_mysql_uri(command):
    with patch("django_extensions.management.commands.sqldsn.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.mysql",
                "NAME": "mydb",
                "USER": "root",
                "PASSWORD": "secret",
                "HOST": "localhost",
                "PORT": "",
            }
        }
        output = StringIO()
        with patch("sys.stdout", output):
            command.show_dsn("default", {"quiet": True, "style": "uri"})
        result = output.getvalue()
        assert "mysql://" in result


def test_show_dsn_postgresql_keyvalue(command):
    with patch("django_extensions.management.commands.sqldsn.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": "mydb",
                "USER": "pguser",
                "PASSWORD": "pgpass",
                "HOST": "localhost",
                "PORT": "",
            }
        }
        output = StringIO()
        with patch("sys.stdout", output):
            command.show_dsn("default", {"quiet": True, "style": "keyvalue"})
        result = output.getvalue()
        assert "host='localhost'" in result
        assert "dbname='mydb'" in result


def test_show_dsn_postgresql_pgpass(command):
    with patch("django_extensions.management.commands.sqldsn.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": "mydb",
                "USER": "pguser",
                "PASSWORD": "pgpass",
                "HOST": "localhost",
                "PORT": "5432",
            }
        }
        output = StringIO()
        with patch("sys.stdout", output):
            command.show_dsn("default", {"quiet": True, "style": "pgpass"})
        result = output.getvalue()
        assert "localhost:5432:mydb:pguser:pgpass" in result


def test_show_dsn_all_style(command):
    with patch("django_extensions.management.commands.sqldsn.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": "mydb",
                "USER": "pguser",
                "PASSWORD": "pgpass",
                "HOST": "localhost",
                "PORT": "",
            }
        }
        output = StringIO()
        with patch("sys.stdout", output):
            command.show_dsn("default", {"quiet": True, "style": "all"})
        result = output.getvalue()
        # "all" should produce multiple DSN formats
        assert result.count("\n") > 1


def test_show_dsn_invalid_style_shows_error(command):
    with patch("django_extensions.management.commands.sqldsn.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": "mydb",
                "USER": "",
                "PASSWORD": "",
                "HOST": "",
                "PORT": "",
            }
        }
        output = StringIO()
        with patch("sys.stdout", output):
            command.show_dsn("default", {"quiet": True, "style": "nonexistent"})
        result = output.getvalue()
        assert "Invalid style" in result or "can't generate" in result.lower() or "available" in result.lower()


def test_show_dsn_unknown_engine_shows_error(command):
    with patch("django_extensions.management.commands.sqldsn.settings") as mock_settings:
        mock_settings.DATABASES = {
            "default": {
                "ENGINE": "unknown.db.backend",
                "NAME": "mydb",
                "USER": "",
                "PASSWORD": "",
                "HOST": "",
                "PORT": "",
            }
        }
        output = StringIO()
        with patch("sys.stdout", output):
            command.show_dsn("default", {"quiet": True, "style": None})
        result = output.getvalue()
        assert "Unknown database" in result or "can't generate" in result.lower()
