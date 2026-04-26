import pytest
import warnings
from io import StringIO
from unittest.mock import patch, MagicMock, call
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from django_extensions.management.commands.reset_db import Command


SQLITE_DB = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": "/tmp/test_reset_db_file.db",
    }
}

SQLITE_MEMORY = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

POSTGRESQL_DB = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "testdb",
        "USER": "testuser",
        "PASSWORD": "testpass",
        "HOST": "localhost",
        "PORT": "5432",
    }
}

MYSQL_DB = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": "testdb",
        "USER": "testuser",
        "PASSWORD": "testpass",
        "HOST": "localhost",
        "PORT": "3306",
    }
}


class TestResetDbAddArguments:
    def test_add_arguments_registers_noinput(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--noinput"])
        assert args.interactive is False

    def test_add_arguments_registers_no_utf8(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--no-utf8"])
        assert args.no_utf8_support is True

    def test_add_arguments_registers_user(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--user", "myuser"])
        assert args.user == "myuser"

    def test_add_arguments_registers_owner(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--owner", "myowner"])
        assert args.owner == "myowner"

    def test_add_arguments_registers_password(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--password", "secret"])
        assert args.password == "secret"

    def test_add_arguments_registers_dbname(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--dbname", "mydb"])
        assert args.dbname == "mydb"

    def test_add_arguments_registers_router(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--router", "secondary"])
        assert args.router == "secondary"

    def test_add_arguments_registers_close_sessions(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--close-sessions"])
        assert args.close_sessions is True

    def test_add_arguments_defaults(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.interactive is True
        assert args.no_utf8_support is False
        assert args.user is None
        assert args.owner is None
        assert args.password is None
        assert args.dbname is None
        assert args.close_sessions is False


class TestResetDbHandleSqlite:
    def test_handle_sqlite_unlinks_database(self):
        with override_settings(DATABASES=SQLITE_DB):
            with patch("os.unlink") as mock_unlink:
                call_command("reset_db", "--noinput", verbosity=0)
                mock_unlink.assert_called_once_with("/tmp/test_reset_db_file.db")

    def test_handle_sqlite_unlink_oserror_ignored(self):
        with override_settings(DATABASES=SQLITE_DB):
            with patch("os.unlink", side_effect=OSError("no such file")):
                # should not raise
                call_command("reset_db", "--noinput", verbosity=0)

    def test_handle_sqlite_verbosity_2_prints_reset_successful(self, capsys):
        with override_settings(DATABASES=SQLITE_DB):
            with patch("os.unlink"):
                call_command("reset_db", "--noinput", verbosity=2)
        captured = capsys.readouterr()
        assert "Reset successful." in captured.out

    def test_handle_sqlite_interactive_prints_reset_successful(self, capsys):
        with override_settings(DATABASES=SQLITE_DB):
            with patch("builtins.input", return_value="yes"):
                with patch("os.unlink"):
                    call_command("reset_db", verbosity=0)
        captured = capsys.readouterr()
        assert "Reset successful." in captured.out

    def test_handle_sqlite_cancel_on_no(self, capsys):
        with override_settings(DATABASES=SQLITE_DB):
            with patch("builtins.input", return_value="no"):
                call_command("reset_db", verbosity=0)
        captured = capsys.readouterr()
        assert "Reset cancelled." in captured.out


class TestResetDbHandleErrors:
    def test_handle_raises_for_unknown_database(self):
        with override_settings(DATABASES=SQLITE_MEMORY):
            with pytest.raises(CommandError, match="Unknown database"):
                call_command("reset_db", "--noinput", "--database=nonexistent")

    def test_handle_raises_for_empty_database_name(self):
        empty_name_db = {
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": "",
            }
        }
        with override_settings(DATABASES=empty_name_db):
            with pytest.raises(CommandError, match="You need to specify DATABASE_NAME"):
                call_command("reset_db", "--noinput")

    def test_handle_raises_for_unknown_engine(self):
        unknown_engine_db = {
            "default": {
                "ENGINE": "unknown_engine",
                "NAME": "mydb",
            }
        }
        with override_settings(DATABASES=unknown_engine_db):
            with pytest.raises(CommandError, match="Unknown database engine"):
                call_command("reset_db", "--noinput")


class TestResetDbRouterDeprecation:
    def test_handle_router_deprecated_warning(self):
        dbs = {
            **SQLITE_DB,
            "secondary": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": "/tmp/test_reset_db_secondary.db",
            },
        }
        with override_settings(DATABASES=dbs):
            with patch("os.unlink"):
                with warnings.catch_warnings(record=True) as w:
                    warnings.simplefilter("always")
                    call_command("reset_db", "--noinput", "--router=secondary")
                    assert any("--router is deprecated" in str(warning.message) for warning in w)

    def test_handle_router_uses_secondary_database(self):
        dbs = {
            **SQLITE_DB,
            "secondary": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": "/tmp/test_reset_db_secondary.db",
            },
        }
        with override_settings(DATABASES=dbs):
            with patch("os.unlink") as mock_unlink:
                with warnings.catch_warnings(record=True):
                    warnings.simplefilter("always")
                    call_command("reset_db", "--noinput", "--router=secondary")
                mock_unlink.assert_called_once_with("/tmp/test_reset_db_secondary.db")


class TestResetDbHandlePostgresql:
    def _make_mock_db(self):
        mock_cursor = MagicMock()
        mock_conn = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        return mock_conn, mock_cursor

    def test_handle_postgresql_drop_and_create(self):
        mock_conn, mock_cursor = self._make_mock_db()
        mock_module = MagicMock()
        mock_module.connect.return_value = mock_conn
        mock_module.ProgrammingError = Exception

        with override_settings(DATABASES=POSTGRESQL_DB, DEFAULT_TABLESPACE=""):
            with patch("importlib.util.find_spec", return_value=None):
                with patch.dict("sys.modules", {"psycopg2": mock_module}):
                    call_command("reset_db", "--noinput", verbosity=0)

        assert mock_cursor.execute.call_count >= 2
        calls = [str(c) for c in mock_cursor.execute.call_args_list]
        assert any("DROP DATABASE" in c for c in calls)
        assert any("CREATE DATABASE" in c for c in calls)

    def test_handle_postgresql_with_close_sessions(self):
        mock_conn, mock_cursor = self._make_mock_db()
        mock_module = MagicMock()
        mock_module.connect.return_value = mock_conn
        mock_module.ProgrammingError = Exception

        with override_settings(DATABASES=POSTGRESQL_DB, DEFAULT_TABLESPACE=""):
            with patch("importlib.util.find_spec", return_value=None):
                with patch.dict("sys.modules", {"psycopg2": mock_module}):
                    call_command("reset_db", "--noinput", "--close-sessions", verbosity=0)

        calls = [str(c) for c in mock_cursor.execute.call_args_list]
        assert any("pg_terminate_backend" in c for c in calls)

    def test_handle_postgresql_with_owner(self):
        mock_conn, mock_cursor = self._make_mock_db()
        mock_module = MagicMock()
        mock_module.connect.return_value = mock_conn
        mock_module.ProgrammingError = Exception

        with override_settings(DATABASES=POSTGRESQL_DB, DEFAULT_TABLESPACE=""):
            with patch("importlib.util.find_spec", return_value=None):
                with patch.dict("sys.modules", {"psycopg2": mock_module}):
                    call_command("reset_db", "--noinput", "--owner=myowner", verbosity=0)

        calls = [str(c) for c in mock_cursor.execute.call_args_list]
        assert any("myowner" in c for c in calls)

    def test_handle_postgresql_psycopg3_sets_autocommit(self):
        mock_conn, mock_cursor = self._make_mock_db()
        mock_module = MagicMock()
        mock_module.connect.return_value = mock_conn
        mock_module.ProgrammingError = Exception
        mock_spec = MagicMock()

        with override_settings(DATABASES=POSTGRESQL_DB, DEFAULT_TABLESPACE=""):
            with patch("importlib.util.find_spec", return_value=mock_spec):
                with patch.dict("sys.modules", {"psycopg": mock_module}):
                    call_command("reset_db", "--noinput", verbosity=0)

        assert mock_conn.autocommit is True

    def test_handle_postgresql_no_user_password_host(self):
        mock_conn, mock_cursor = self._make_mock_db()
        mock_module = MagicMock()
        mock_module.connect.return_value = mock_conn
        mock_module.ProgrammingError = Exception

        pg_db_no_auth = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": "testdb",
                "USER": "",
                "PASSWORD": "",
                "HOST": "",
                "PORT": "",
            }
        }

        with override_settings(DATABASES=pg_db_no_auth, DEFAULT_TABLESPACE=""):
            with patch("importlib.util.find_spec", return_value=None):
                with patch.dict("sys.modules", {"psycopg2": mock_module}):
                    call_command("reset_db", "--noinput", verbosity=0)

        conn_params = mock_module.connect.call_args[1]
        assert "user" not in conn_params
        assert "password" not in conn_params
        assert "host" not in conn_params

    def test_handle_postgresql_with_tablespace(self):
        mock_conn, mock_cursor = self._make_mock_db()
        mock_module = MagicMock()
        mock_module.connect.return_value = mock_conn
        mock_module.ProgrammingError = Exception

        with override_settings(DATABASES=POSTGRESQL_DB, DEFAULT_TABLESPACE="pg_default"):
            with patch("importlib.util.find_spec", return_value=None):
                with patch.dict("sys.modules", {"psycopg2": mock_module}):
                    call_command("reset_db", "--noinput", verbosity=0)

        calls = [str(c) for c in mock_cursor.execute.call_args_list]
        assert any("TABLESPACE" in c for c in calls)

    def test_handle_postgresql_host_unix_socket(self):
        pg_db_unix = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": "testdb",
                "USER": "testuser",
                "PASSWORD": "testpass",
                "HOST": "/var/run/postgresql",
                "PORT": "",
            }
        }
        mock_conn, mock_cursor = self._make_mock_db()
        mock_module = MagicMock()
        mock_module.connect.return_value = mock_conn
        mock_module.ProgrammingError = Exception

        with override_settings(DATABASES=pg_db_unix, DEFAULT_TABLESPACE=""):
            with patch("importlib.util.find_spec", return_value=None):
                with patch.dict("sys.modules", {"psycopg2": mock_module}):
                    call_command("reset_db", "--noinput", verbosity=0)

        conn_params = mock_module.connect.call_args[1]
        assert conn_params["host"] == "/var/run/postgresql"

    def test_handle_postgresql_psycopg2_set_isolation_level(self):
        mock_conn, mock_cursor = self._make_mock_db()
        mock_module = MagicMock()
        mock_module.connect.return_value = mock_conn
        mock_module.ProgrammingError = Exception

        with override_settings(DATABASES=POSTGRESQL_DB, DEFAULT_TABLESPACE=""):
            with patch("importlib.util.find_spec", return_value=None):
                with patch.dict("sys.modules", {"psycopg2": mock_module}):
                    call_command("reset_db", "--noinput", verbosity=0)

        mock_conn.set_isolation_level.assert_called_once_with(0)


class TestResetDbHandleMysql:
    def test_handle_mysql_drop_and_create(self):
        mock_conn = MagicMock()
        mock_module = MagicMock()
        mock_module.connect.return_value = mock_conn

        with override_settings(DATABASES=MYSQL_DB):
            with patch("django_extensions.management.mysql.parse_mysql_cnf", return_value=("testuser", "testpass", "testdb", "localhost", "3306")):
                with patch.dict("sys.modules", {"MySQLdb": mock_module}):
                    call_command("reset_db", "--noinput", verbosity=0)

        assert mock_conn.query.call_count >= 2
        calls = [str(c) for c in mock_conn.query.call_args_list]
        assert any("DROP DATABASE" in c for c in calls)
        assert any("CREATE DATABASE" in c for c in calls)

    def test_handle_mysql_utf8_support_by_default(self):
        mock_conn = MagicMock()
        mock_module = MagicMock()
        mock_module.connect.return_value = mock_conn

        with override_settings(DATABASES=MYSQL_DB):
            with patch("django_extensions.management.mysql.parse_mysql_cnf", return_value=("testuser", "testpass", "testdb", "localhost", "3306")):
                with patch.dict("sys.modules", {"MySQLdb": mock_module}):
                    call_command("reset_db", "--noinput", verbosity=0)

        calls = [str(c) for c in mock_conn.query.call_args_list]
        assert any("utf8mb4" in c.lower() for c in calls)

    def test_handle_mysql_no_utf8_support(self):
        mock_conn = MagicMock()
        mock_module = MagicMock()
        mock_module.connect.return_value = mock_conn

        with override_settings(DATABASES=MYSQL_DB):
            with patch("django_extensions.management.mysql.parse_mysql_cnf", return_value=("testuser", "testpass", "testdb", "localhost", "3306")):
                with patch.dict("sys.modules", {"MySQLdb": mock_module}):
                    call_command("reset_db", "--noinput", "--no-utf8", verbosity=0)

        calls = [str(c) for c in mock_conn.query.call_args_list]
        assert not any("utf8mb4" in c.lower() for c in calls)

    def test_handle_mysql_with_port(self):
        mock_conn = MagicMock()
        mock_module = MagicMock()
        mock_module.connect.return_value = mock_conn

        with override_settings(DATABASES=MYSQL_DB):
            with patch("django_extensions.management.mysql.parse_mysql_cnf", return_value=("testuser", "testpass", "testdb", "localhost", "3306")):
                with patch.dict("sys.modules", {"MySQLdb": mock_module}):
                    call_command("reset_db", "--noinput", verbosity=0)

        conn_kwargs = mock_module.connect.call_args[1]
        assert conn_kwargs.get("port") == 3306

    def test_handle_mysql_unix_socket_host(self):
        mysql_db_unix = {
            "default": {
                "ENGINE": "django.db.backends.mysql",
                "NAME": "testdb",
                "USER": "testuser",
                "PASSWORD": "testpass",
                "HOST": "/var/run/mysqld/mysqld.sock",
                "PORT": "",
            }
        }
        mock_conn = MagicMock()
        mock_module = MagicMock()
        mock_module.connect.return_value = mock_conn

        with override_settings(DATABASES=mysql_db_unix):
            with patch("django_extensions.management.mysql.parse_mysql_cnf", return_value=("testuser", "testpass", "testdb", "/var/run/mysqld/mysqld.sock", "")):
                with patch.dict("sys.modules", {"MySQLdb": mock_module}):
                    call_command("reset_db", "--noinput", verbosity=0)

        conn_kwargs = mock_module.connect.call_args[1]
        assert "unix_socket" in conn_kwargs
        assert "host" not in conn_kwargs
