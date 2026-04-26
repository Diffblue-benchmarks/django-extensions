import pytest

from django_extensions.management.mysql import parse_mysql_cnf


def test_no_options_returns_empty_strings():
    result = parse_mysql_cnf({})
    assert result == ("", "", "", "", "")


def test_options_without_read_default_file_returns_empty_strings():
    result = parse_mysql_cnf({"OPTIONS": {}})
    assert result == ("", "", "", "", "")


def test_read_default_file_none_returns_empty_strings():
    result = parse_mysql_cnf({"OPTIONS": {"read_default_file": None}})
    assert result == ("", "", "", "", "")


def test_read_default_file_with_valid_config(tmp_path):
    cnf = tmp_path / "my.cnf"
    cnf.write_text(
        "[client]\n"
        "user = dbuser\n"
        "password = secret\n"
        "database = mydb\n"
        "host = 127.0.0.1\n"
        "port = 3306\n"
        "socket = \n"
    )
    result = parse_mysql_cnf({"OPTIONS": {"read_default_file": str(cnf)}})
    assert result == ("dbuser", "secret", "mydb", "127.0.0.1", "3306")


def test_read_default_file_localhost_with_socket_uses_socket(tmp_path):
    cnf = tmp_path / "my.cnf"
    cnf.write_text(
        "[client]\n"
        "user = dbuser\n"
        "password = secret\n"
        "database = mydb\n"
        "host = localhost\n"
        "port = 3306\n"
        "socket = /var/run/mysqld/mysqld.sock\n"
    )
    result = parse_mysql_cnf({"OPTIONS": {"read_default_file": str(cnf)}})
    assert result == ("dbuser", "secret", "mydb", "/var/run/mysqld/mysqld.sock", "3306")


def test_read_default_file_missing_client_section_returns_empty_strings(tmp_path):
    cnf = tmp_path / "my.cnf"
    cnf.write_text("[mysqld]\nsome_key = value\n")
    result = parse_mysql_cnf({"OPTIONS": {"read_default_file": str(cnf)}})
    assert result == ("", "", "", "", "")


def test_read_default_file_nonexistent_file_returns_empty_strings(tmp_path):
    cnf = tmp_path / "nonexistent.cnf"
    result = parse_mysql_cnf({"OPTIONS": {"read_default_file": str(cnf)}})
    assert result == ("", "", "", "", "")


def test_read_default_file_missing_fields_uses_defaults(tmp_path):
    cnf = tmp_path / "my.cnf"
    cnf.write_text("[client]\nuser = onlyuser\n")
    result = parse_mysql_cnf({"OPTIONS": {"read_default_file": str(cnf)}})
    assert result == ("onlyuser", "", "", "", "")
