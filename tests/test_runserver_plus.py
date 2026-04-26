import os
import sys
from io import StringIO
from unittest.mock import MagicMock, patch, call

import pytest
from django.core.management import CommandParser

from django_extensions.management.commands.runserver_plus import (
    Command,
    check_errors,
    get_all_template_files,
    set_werkzeug_log_color,
)


# ---------------------------------------------------------------------------
# get_all_template_files
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_get_all_template_files_returns_set():
    with patch(
        "django_extensions.management.commands.runserver_plus.get_template_directories",
        return_value=[],
    ):
        result = get_all_template_files()
    assert isinstance(result, set)
    assert result == set()


@pytest.mark.django_db
def test_get_all_template_files_includes_files(tmp_path):
    template_dir = tmp_path / "templates"
    template_dir.mkdir()
    (template_dir / "base.html").write_text("<html/>")
    (template_dir / "index.html").write_text("<html/>")

    with patch(
        "django_extensions.management.commands.runserver_plus.get_template_directories",
        return_value=[str(template_dir)],
    ):
        result = get_all_template_files()

    assert str(template_dir / "base.html") in result
    assert str(template_dir / "index.html") in result


# ---------------------------------------------------------------------------
# check_errors
# ---------------------------------------------------------------------------


def test_check_errors_calls_wrapped_function():
    called_with = []

    def my_fn(*args, **kwargs):
        called_with.append((args, kwargs))
        return 42

    wrapped = check_errors(my_fn)
    result = wrapped(1, key="val")
    assert result == 42
    assert called_with == [((1,), {"key": "val"})]


def test_check_errors_propagates_exception_and_records_file():
    import django_extensions.management.commands.runserver_plus as rsp

    original_error_files = rsp._error_files.copy()
    rsp._error_files.clear()

    def failing_fn():
        raise ValueError("boom")

    wrapped = check_errors(failing_fn)
    with pytest.raises(ValueError, match="boom"):
        wrapped()

    assert len(rsp._error_files) > 0
    rsp._error_files.clear()
    rsp._error_files.update(original_error_files)


def test_check_errors_records_filename_from_exception():
    import django_extensions.management.commands.runserver_plus as rsp

    original_error_files = rsp._error_files.copy()
    rsp._error_files.clear()

    exc = SyntaxError("bad syntax")
    exc.filename = "/some/fake/module.py"

    def failing_fn():
        raise exc

    wrapped = check_errors(failing_fn)
    with pytest.raises(SyntaxError):
        wrapped()

    assert "/some/fake/module.py" in rsp._error_files
    rsp._error_files.clear()
    rsp._error_files.update(original_error_files)


# ---------------------------------------------------------------------------
# Command.add_arguments
# ---------------------------------------------------------------------------


@pytest.fixture
def command():
    cmd = Command()
    cmd.stdout = StringIO()
    cmd.stderr = StringIO()
    cmd.style = MagicMock()
    return cmd


@pytest.mark.django_db
def test_add_arguments_addrport(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args(["8080"])
    assert args.addrport == "8080"


@pytest.mark.django_db
def test_add_arguments_addrport_default_none(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args([])
    assert args.addrport is None


@pytest.mark.django_db
def test_add_arguments_ipv6_default_false(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args([])
    assert args.use_ipv6 is False


@pytest.mark.django_db
def test_add_arguments_ipv6_flag(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args(["--ipv6"])
    assert args.use_ipv6 is True


@pytest.mark.django_db
def test_add_arguments_noreload(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args(["--noreload"])
    assert args.use_reloader is False


@pytest.mark.django_db
def test_add_arguments_browser_default_false(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args([])
    assert args.open_browser is False


@pytest.mark.django_db
def test_add_arguments_browser_flag(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args(["--browser"])
    assert args.open_browser is True


@pytest.mark.django_db
def test_add_arguments_print_sql_default_false(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args([])
    assert args.print_sql is False


@pytest.mark.django_db
def test_add_arguments_print_sql_flag(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args(["--print-sql"])
    assert args.print_sql is True


@pytest.mark.django_db
def test_add_arguments_cert_path(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args(["--cert-file", "/tmp/server.crt"])
    assert args.cert_path == "/tmp/server.crt"


@pytest.mark.django_db
def test_add_arguments_key_file_path(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args(["--key-file", "/tmp/server.key"])
    assert args.key_file_path == "/tmp/server.key"


@pytest.mark.django_db
def test_add_arguments_extra_files_default_empty(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args([])
    assert args.extra_files == []


@pytest.mark.django_db
def test_add_arguments_extra_files_appended(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args(["--extra-file", "a.py", "--extra-file", "b.py"])
    assert args.extra_files == ["a.py", "b.py"]


@pytest.mark.django_db
def test_add_arguments_pdb_default_false(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args([])
    assert args.pdb is False


@pytest.mark.django_db
def test_add_arguments_pdb_flag(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args(["--pdb"])
    assert args.pdb is True


@pytest.mark.django_db
def test_add_arguments_startup_messages_default(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args([])
    assert args.startup_messages == "reload"


@pytest.mark.django_db
def test_add_arguments_nopin_default_false(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args([])
    assert args.nopin is False


@pytest.mark.django_db
def test_add_arguments_nopin_flag(command):
    parser = CommandParser()
    command.add_arguments(parser)
    args = parser.parse_args(["--nopin"])
    assert args.nopin is True


# ---------------------------------------------------------------------------
# Command._get_directory
# ---------------------------------------------------------------------------


def test_get_directory_returns_dir():
    assert Command._get_directory("/some/path/file.crt") == "/some/path"


def test_get_directory_empty_for_bare_filename():
    assert Command._get_directory("file.crt") == ""


# ---------------------------------------------------------------------------
# Command._get_file_name
# ---------------------------------------------------------------------------


def test_get_file_name_strips_extension():
    assert Command._get_file_name("/some/path/server.crt") == "server"


def test_get_file_name_no_extension():
    assert Command._get_file_name("/some/path/server") == "server"


def test_get_file_name_empty_string():
    assert Command._get_file_name("") == ""


# ---------------------------------------------------------------------------
# Command._get_extension
# ---------------------------------------------------------------------------


def test_get_extension_returns_ext():
    assert Command._get_extension("/some/path/server.crt") == ".crt"


def test_get_extension_no_extension():
    assert Command._get_extension("/some/path/server") == ""


def test_get_extension_empty_string():
    assert Command._get_extension("") == ""


# ---------------------------------------------------------------------------
# Command._get_directory_basing_on_file_paths
# ---------------------------------------------------------------------------


def test_get_directory_basing_uses_current_when_both_empty():
    result = Command._get_directory_basing_on_file_paths("", "")
    assert result == os.getcwd()


def test_get_directory_basing_uses_current_file_path():
    result = Command._get_directory_basing_on_file_paths("/certs/server.crt", "")
    assert result == "/certs"


def test_get_directory_basing_falls_back_to_other():
    result = Command._get_directory_basing_on_file_paths("", "/certs/server.key")
    assert result == "/certs"


# ---------------------------------------------------------------------------
# Command._determine_path_for_file
# ---------------------------------------------------------------------------


def test_determine_path_for_file_uses_given_cert():
    result = Command._determine_path_for_file(
        "/certs/server.crt", "/certs/server.key", ".crt"
    )
    assert result == "/certs/server.crt"


def test_determine_path_for_file_uses_expected_extension_when_no_extension():
    result = Command._determine_path_for_file("", "/certs/server.key", ".crt")
    assert result == "/certs/server.crt"


# ---------------------------------------------------------------------------
# Command.determine_ssl_files_paths
# ---------------------------------------------------------------------------


def test_determine_ssl_files_paths_both_provided():
    options = {"cert_path": "/certs/server.crt", "key_file_path": "/certs/server.key"}
    cert_file, key_file = Command.determine_ssl_files_paths(options)
    assert cert_file == "/certs/server.crt"
    assert key_file == "/certs/server.key"


def test_determine_ssl_files_paths_only_cert():
    options = {"cert_path": "/certs/server.crt", "key_file_path": None}
    cert_file, key_file = Command.determine_ssl_files_paths(options)
    assert cert_file.endswith(".crt")
    assert key_file.endswith(".key")


def test_determine_ssl_files_paths_only_key():
    options = {"cert_path": None, "key_file_path": "/certs/server.key"}
    cert_file, key_file = Command.determine_ssl_files_paths(options)
    assert cert_file.endswith(".crt")
    assert key_file.endswith(".key")


# ---------------------------------------------------------------------------
# Command.get_handler
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_get_handler_returns_wsgi_application(command):
    with patch(
        "django_extensions.management.commands.runserver_plus.get_internal_wsgi_application"
    ) as mock_get:
        mock_app = MagicMock()
        mock_get.return_value = mock_app
        result = command.get_handler()
    assert result is mock_app


# ---------------------------------------------------------------------------
# Command.get_error_handler
# ---------------------------------------------------------------------------


def test_get_error_handler_raises_original_exception(command):
    exc = RuntimeError("original error")
    handler = command.get_error_handler(exc)

    with pytest.raises(RuntimeError, match="original error"):
        handler({}, lambda *a: None)


def test_get_error_handler_system_check_error_strips_ansi(command):
    from django.core.management.base import SystemCheckError

    exc = SystemCheckError("\x1b[31mcheck failed\x1b[0m")
    handler = command.get_error_handler(exc)

    with pytest.raises(SystemCheckError) as exc_info:
        handler({}, lambda *a: None)

    assert "\x1b" not in str(exc_info.value)


# ---------------------------------------------------------------------------
# set_werkzeug_log_color / werk_log
# ---------------------------------------------------------------------------


def _make_fake_self():
    fake_self = MagicMock()
    fake_self.address_string.return_value = "127.0.0.1"
    fake_self.log_date_time_string.return_value = "01/Jan/2000 00:00:00"
    return fake_self


@pytest.fixture(autouse=False)
def installed_werk_log():
    """Install werk_log with a mock style and _log, yield (werk_log, mock_style, mock_log)."""
    mock_style = MagicMock()
    mock_log = MagicMock()
    with patch(
        "django_extensions.management.commands.runserver_plus.color_style",
        return_value=mock_style,
    ), patch(
        "django_extensions.management.commands.runserver_plus._log",
        mock_log,
    ):
        set_werkzeug_log_color()
        from werkzeug.serving import WSGIRequestHandler as _WSGIRequestHandler
        yield _WSGIRequestHandler.log, mock_style, mock_log


def test_werk_log_2xx_uses_http_success(installed_werk_log):
    werk_log, mock_style, mock_log = installed_werk_log
    mock_style.HTTP_SUCCESS.side_effect = lambda m: "2XX:" + m

    fake_self = _make_fake_self()
    werk_log(fake_self, "info", '"%s" %s %s', "GET /", "200", "512")

    mock_style.HTTP_SUCCESS.assert_called_once()
    mock_log.assert_called_once()


def test_werk_log_1xx_uses_http_info(installed_werk_log):
    werk_log, mock_style, mock_log = installed_werk_log
    mock_style.HTTP_INFO.side_effect = lambda m: "1XX:" + m

    fake_self = _make_fake_self()
    werk_log(fake_self, "info", '"%s" %s %s', "GET /", "100", "0")

    mock_style.HTTP_INFO.assert_called_once()
    mock_log.assert_called_once()


def test_werk_log_304_uses_http_not_modified(installed_werk_log):
    werk_log, mock_style, mock_log = installed_werk_log
    mock_style.HTTP_NOT_MODIFIED.side_effect = lambda m: "304:" + m

    fake_self = _make_fake_self()
    werk_log(fake_self, "info", '"%s" %s %s', "GET /", "304", "0")

    mock_style.HTTP_NOT_MODIFIED.assert_called_once()
    mock_log.assert_called_once()


def test_werk_log_3xx_uses_http_redirect(installed_werk_log):
    werk_log, mock_style, mock_log = installed_werk_log
    mock_style.HTTP_REDIRECT.side_effect = lambda m: "3XX:" + m

    fake_self = _make_fake_self()
    werk_log(fake_self, "info", '"%s" %s %s', "GET /", "301", "0")

    mock_style.HTTP_REDIRECT.assert_called_once()
    mock_log.assert_called_once()


def test_werk_log_404_uses_http_not_found(installed_werk_log):
    werk_log, mock_style, mock_log = installed_werk_log
    mock_style.HTTP_NOT_FOUND.side_effect = lambda m: "404:" + m

    fake_self = _make_fake_self()
    werk_log(fake_self, "info", '"%s" %s %s', "GET /", "404", "0")

    mock_style.HTTP_NOT_FOUND.assert_called_once()
    mock_log.assert_called_once()


def test_werk_log_4xx_uses_http_bad_request(installed_werk_log):
    werk_log, mock_style, mock_log = installed_werk_log
    mock_style.HTTP_BAD_REQUEST.side_effect = lambda m: "4XX:" + m

    fake_self = _make_fake_self()
    werk_log(fake_self, "info", '"%s" %s %s', "GET /", "400", "0")

    mock_style.HTTP_BAD_REQUEST.assert_called_once()
    mock_log.assert_called_once()


def test_werk_log_5xx_uses_http_server_error(installed_werk_log):
    werk_log, mock_style, mock_log = installed_werk_log
    mock_style.HTTP_SERVER_ERROR.side_effect = lambda m: "5XX:" + m

    fake_self = _make_fake_self()
    werk_log(fake_self, "info", '"%s" %s %s', "GET /", "500", "0")

    mock_style.HTTP_SERVER_ERROR.assert_called_once()
    mock_log.assert_called_once()


def test_werk_log_exception_falls_back_to_orig_log():
    orig_log = MagicMock()
    mock_style = MagicMock()
    mock_log = MagicMock()

    with patch(
        "django_extensions.management.commands.runserver_plus.color_style",
        return_value=mock_style,
    ), patch(
        "django_extensions.management.commands.runserver_plus._log",
        mock_log,
    ), patch(
        "django_extensions.management.commands.runserver_plus._WSGIRequestHandler.log",
        orig_log,
    ):
        set_werkzeug_log_color()
        from werkzeug.serving import WSGIRequestHandler as _WSGIRequestHandler
        werk_log = _WSGIRequestHandler.log

        # address_string raises so the try block fails, triggering fallback
        fake_self = _make_fake_self()
        fake_self.address_string.side_effect = Exception("address error")
        werk_log(fake_self, "info", "plain message")

    orig_log.assert_called_once()
    mock_log.assert_not_called()
