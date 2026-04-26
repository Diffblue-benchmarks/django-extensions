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


# ---------------------------------------------------------------------------
# Command.inner_run
# ---------------------------------------------------------------------------

from django.test import override_settings
from django.core.management.base import CommandError

_RSP_MODULE = "django_extensions.management.commands.runserver_plus"

_BASE_OPTIONS = {
    "keep_meta_shutdown_func": False,
    "threaded": True,
    "use_reloader": False,
    "open_browser": False,
    "reloader_interval": 1,
    "reloader_type": "auto",
    "extra_files": [],
    "exclude_patterns": [],
    "nopin": False,
    "cert_path": None,
    "key_file_path": None,
    "use_static_handler": False,
    "insecure_serving": False,
}


@pytest.fixture
def inner_run_cmd():
    cmd = Command()
    cmd.stdout = MagicMock()
    cmd.stderr = MagicMock()
    cmd.style = MagicMock()
    cmd.addr = "127.0.0.1"
    cmd.port = "8000"
    cmd._raw_ipv6 = False
    cmd.show_startup_messages = False
    cmd.check = MagicMock()
    cmd.check_migrations = MagicMock()
    cmd.get_handler = MagicMock(return_value=MagicMock())
    return cmd


def _run_inner(cmd, extra_opts=None, env_overrides=None, monkeypatch_obj=None):
    """Helper: call inner_run with run_simple and signal mocked."""
    opts = {**_BASE_OPTIONS, **(extra_opts or {})}
    patches = [
        patch(f"{_RSP_MODULE}.run_simple"),
        patch(f"{_RSP_MODULE}.runserver_plus_started"),
    ]
    with patches[0] as mock_run, patches[1] as mock_signal:
        cmd.inner_run(opts)
    return mock_run, mock_signal


# ── HAS_WERKZEUG = False ──────────────────────────────────────────────────


def test_inner_run_raises_if_no_werkzeug(inner_run_cmd):
    with patch(f"{_RSP_MODULE}.HAS_WERKZEUG", False):
        with pytest.raises(CommandError, match="Werkzeug is required"):
            inner_run_cmd.inner_run(_BASE_OPTIONS.copy())


# ── DEBUG / color ─────────────────────────────────────────────────────────


@pytest.mark.django_db
def test_inner_run_debug_calls_set_werkzeug_log_color(inner_run_cmd):
    with override_settings(DEBUG=True):
        with patch(f"{_RSP_MODULE}.set_werkzeug_log_color") as mock_color:
            _run_inner(inner_run_cmd)
    mock_color.assert_called_once()


@pytest.mark.django_db
def test_inner_run_debug_log_color_failure_prints_warning(inner_run_cmd, capsys):
    inner_run_cmd.show_startup_messages = True
    with override_settings(DEBUG=True):
        with patch(f"{_RSP_MODULE}.set_werkzeug_log_color", side_effect=Exception("fail")):
            _run_inner(inner_run_cmd)
    captured = capsys.readouterr()
    assert "Wrapping internal werkzeug logger" in captured.out


@pytest.mark.django_db
def test_inner_run_debug_log_color_failure_silent_without_startup_msgs(inner_run_cmd, capsys):
    inner_run_cmd.show_startup_messages = False
    with override_settings(DEBUG=True):
        with patch(f"{_RSP_MODULE}.set_werkzeug_log_color", side_effect=Exception("fail")):
            _run_inner(inner_run_cmd)
    captured = capsys.readouterr()
    assert "Wrapping internal werkzeug logger" not in captured.out


# ── startup messages ──────────────────────────────────────────────────────


@pytest.mark.django_db
def test_inner_run_shows_performing_system_checks(inner_run_cmd, capsys):
    inner_run_cmd.show_startup_messages = True
    _run_inner(inner_run_cmd)
    captured = capsys.readouterr()
    assert "Performing system checks" in captured.out


@pytest.mark.django_db
def test_inner_run_shows_development_server_running(inner_run_cmd, capsys):
    inner_run_cmd.show_startup_messages = True
    _run_inner(inner_run_cmd)
    captured = capsys.readouterr()
    assert "Development server is running" in captured.out


@pytest.mark.django_db
def test_inner_run_shows_werkzeug_debugger_line(inner_run_cmd, capsys):
    inner_run_cmd.show_startup_messages = True
    _run_inner(inner_run_cmd)
    captured = capsys.readouterr()
    assert "Werkzeug debugger" in captured.out


@pytest.mark.django_db
def test_inner_run_shows_quit_command_control_c_on_non_win32(inner_run_cmd, capsys):
    inner_run_cmd.show_startup_messages = True
    with patch(f"{_RSP_MODULE}.sys") as mock_sys:
        mock_sys.platform = "linux"
        _run_inner(inner_run_cmd)
    captured = capsys.readouterr()
    assert "CONTROL-C" in captured.out


# ── check_errors exception path ───────────────────────────────────────────


@pytest.mark.django_db
def test_inner_run_check_errors_exception_writes_stderr(inner_run_cmd):
    inner_run_cmd.check = MagicMock(side_effect=RuntimeError("system check failed"))
    _run_inner(inner_run_cmd)
    inner_run_cmd.stderr.write.assert_called()
    call_args = inner_run_cmd.stderr.write.call_args[0][0]
    assert "Error occurred during checks" in call_args


# ── SSL context ───────────────────────────────────────────────────────────


def test_inner_run_ssl_no_openssl_raises(inner_run_cmd):
    opts = {**_BASE_OPTIONS, "cert_path": "/some/server.crt", "key_file_path": None}
    with patch(f"{_RSP_MODULE}.HAS_OPENSSL", False):
        with pytest.raises(CommandError, match="Python OpenSSL Library is required"):
            inner_run_cmd.inner_run(opts)


@pytest.mark.django_db
def test_inner_run_ssl_uses_existing_cert_and_key(inner_run_cmd, tmp_path):
    certfile = tmp_path / "server.crt"
    keyfile = tmp_path / "server.key"
    certfile.write_text("cert")
    keyfile.write_text("key")
    opts = {**_BASE_OPTIONS, "cert_path": str(certfile), "key_file_path": str(keyfile)}
    with patch(f"{_RSP_MODULE}.HAS_OPENSSL", True):
        mock_run, _ = _run_inner(inner_run_cmd, extra_opts={
            "cert_path": str(certfile),
            "key_file_path": str(keyfile),
        })
    call_kwargs = mock_run.call_args[1]
    assert call_kwargs["ssl_context"] == (str(certfile), str(keyfile))


@pytest.mark.django_db
def test_inner_run_ssl_creates_devcert_when_files_missing(inner_run_cmd, tmp_path):
    certfile = tmp_path / "server.crt"
    keyfile = tmp_path / "server.key"
    fake_ctx = ("fake.crt", "fake.key")
    with patch(f"{_RSP_MODULE}.HAS_OPENSSL", True):
        with patch(f"{_RSP_MODULE}.make_ssl_devcert", return_value=fake_ctx):
            mock_run, _ = _run_inner(inner_run_cmd, extra_opts={
                "cert_path": str(certfile),
                "key_file_path": str(keyfile),
            })
    call_kwargs = mock_run.call_args[1]
    assert call_kwargs["ssl_context"] == fake_ctx


@pytest.mark.django_db
def test_inner_run_ssl_adhoc_on_import_error(inner_run_cmd, tmp_path):
    certfile = tmp_path / "server.crt"
    keyfile = tmp_path / "server.key"
    with patch(f"{_RSP_MODULE}.HAS_OPENSSL", True):
        with patch(f"{_RSP_MODULE}.make_ssl_devcert", side_effect=ImportError("no devcert")):
            mock_run, _ = _run_inner(inner_run_cmd, extra_opts={
                "cert_path": str(certfile),
                "key_file_path": str(keyfile),
            })
    call_kwargs = mock_run.call_args[1]
    assert call_kwargs["ssl_context"] == "adhoc"


@pytest.mark.django_db
def test_inner_run_ssl_adhoc_import_error_prints_msg_with_startup(inner_run_cmd, tmp_path, capsys):
    inner_run_cmd.show_startup_messages = True
    certfile = tmp_path / "server.crt"
    keyfile = tmp_path / "server.key"
    with patch(f"{_RSP_MODULE}.HAS_OPENSSL", True):
        with patch(f"{_RSP_MODULE}.make_ssl_devcert", side_effect=ImportError("no devcert")):
            _run_inner(inner_run_cmd, extra_opts={
                "cert_path": str(certfile),
                "key_file_path": str(keyfile),
            })
    captured = capsys.readouterr()
    assert "less than 0.9" in captured.out


@pytest.mark.django_db
def test_inner_run_no_ssl_context_when_no_cert(inner_run_cmd):
    mock_run, _ = _run_inner(inner_run_cmd)
    call_kwargs = mock_run.call_args[1]
    assert call_kwargs["ssl_context"] is None


# ── bind_url uses https when ssl_context set ──────────────────────────────


@pytest.mark.django_db
def test_inner_run_bind_url_uses_https_with_ssl(inner_run_cmd, tmp_path, capsys):
    inner_run_cmd.show_startup_messages = True
    certfile = tmp_path / "s.crt"
    keyfile = tmp_path / "s.key"
    certfile.write_text("c")
    keyfile.write_text("k")
    with patch(f"{_RSP_MODULE}.HAS_OPENSSL", True):
        _run_inner(inner_run_cmd, extra_opts={
            "cert_path": str(certfile),
            "key_file_path": str(keyfile),
        })
    captured = capsys.readouterr()
    assert "https://" in captured.out


@pytest.mark.django_db
def test_inner_run_bind_url_ipv6_format(inner_run_cmd, capsys):
    inner_run_cmd.addr = "::1"
    inner_run_cmd._raw_ipv6 = True
    inner_run_cmd.show_startup_messages = True
    _run_inner(inner_run_cmd)
    captured = capsys.readouterr()
    assert "[::1]" in captured.out


# ── open_browser ──────────────────────────────────────────────────────────


@pytest.mark.django_db
def test_inner_run_open_browser(inner_run_cmd):
    with patch(f"{_RSP_MODULE}.webbrowser") as mock_browser:
        _run_inner(inner_run_cmd, extra_opts={"open_browser": True})
    mock_browser.open.assert_called_once()


@pytest.mark.django_db
def test_inner_run_no_open_browser_by_default(inner_run_cmd):
    with patch(f"{_RSP_MODULE}.webbrowser") as mock_browser:
        _run_inner(inner_run_cmd)
    mock_browser.open.assert_not_called()


# ── use_reloader + i18n → add .mo files ──────────────────────────────────


@pytest.mark.django_db
def test_inner_run_use_reloader_adds_mo_files(inner_run_cmd, monkeypatch):
    monkeypatch.delenv("WERKZEUG_RUN_MAIN", raising=False)
    mo_files = ["/path/to/messages.mo", "/path/to/other.py"]
    with override_settings(USE_I18N=True):
        with patch(f"{_RSP_MODULE}.gen_filenames", return_value=mo_files):
            with patch(f"{_RSP_MODULE}.DebuggedApplication", return_value=MagicMock()):
                _run_inner(inner_run_cmd, extra_opts={"use_reloader": True})
    assert "/path/to/messages.mo" in inner_run_cmd.extra_files
    assert "/path/to/other.py" not in inner_run_cmd.extra_files


# ── RUNSERVER_PLUS_EXTRA_FILES setting ────────────────────────────────────


@pytest.mark.django_db
def test_inner_run_extra_files_from_settings(inner_run_cmd):
    with override_settings(RUNSERVER_PLUS_EXTRA_FILES=["/extra/file.py"]):
        _run_inner(inner_run_cmd)
    assert "/extra/file.py" in inner_run_cmd.extra_files


# ── RUNSERVER_PLUS_EXCLUDE_PATTERNS setting ───────────────────────────────


@pytest.mark.django_db
def test_inner_run_exclude_patterns_from_settings(inner_run_cmd):
    with override_settings(RUNSERVER_PLUS_EXCLUDE_PATTERNS=["*.pyc"]):
        mock_run, _ = _run_inner(inner_run_cmd)
    call_kwargs = mock_run.call_args[1]
    assert "*.pyc" in call_kwargs["exclude_patterns"]


# ── use_reloader=False sets WERKZEUG_RUN_MAIN ─────────────────────────────


@pytest.mark.django_db
def test_inner_run_no_reloader_sets_werkzeug_run_main(inner_run_cmd, monkeypatch):
    monkeypatch.delenv("WERKZEUG_RUN_MAIN", raising=False)
    _run_inner(inner_run_cmd, extra_opts={"use_reloader": False})
    assert os.environ.get("WERKZEUG_RUN_MAIN") == "true"


# ── nopin → WERKZEUG_DEBUG_PIN = "off" ───────────────────────────────────


@pytest.mark.django_db
def test_inner_run_nopin_sets_werkzeug_debug_pin(inner_run_cmd, monkeypatch):
    monkeypatch.delenv("WERKZEUG_RUN_MAIN", raising=False)
    monkeypatch.delenv("WERKZEUG_DEBUG_PIN", raising=False)
    with patch(f"{_RSP_MODULE}.DebuggedApplication", return_value=MagicMock()):
        _run_inner(inner_run_cmd, extra_opts={"use_reloader": True, "nopin": True})
    assert os.environ.get("WERKZEUG_DEBUG_PIN") == "off"


# ── DebuggedApplication wrapping ─────────────────────────────────────────


@pytest.mark.django_db
def test_inner_run_debugged_application_created(inner_run_cmd, monkeypatch):
    monkeypatch.delenv("WERKZEUG_RUN_MAIN", raising=False)
    with patch(f"{_RSP_MODULE}.DebuggedApplication") as mock_debugged:
        mock_debugged.return_value = MagicMock()
        _run_inner(inner_run_cmd, extra_opts={"use_reloader": True})
    mock_debugged.assert_called_once()


@pytest.mark.django_db
def test_inner_run_no_debugged_application_when_run_main_true(inner_run_cmd, monkeypatch):
    monkeypatch.setenv("WERKZEUG_RUN_MAIN", "true")
    with patch(f"{_RSP_MODULE}.DebuggedApplication") as mock_debugged:
        _run_inner(inner_run_cmd, extra_opts={"use_reloader": True})
    mock_debugged.assert_not_called()


# ── runserver_plus_started signal and run_simple ──────────────────────────


@pytest.mark.django_db
def test_inner_run_sends_started_signal(inner_run_cmd):
    _, mock_signal = _run_inner(inner_run_cmd)
    mock_signal.send.assert_called_once_with(sender=inner_run_cmd)


@pytest.mark.django_db
def test_inner_run_calls_run_simple_with_addr_and_port(inner_run_cmd):
    mock_run, _ = _run_inner(inner_run_cmd)
    args = mock_run.call_args[0]
    assert args[0] == "127.0.0.1"
    assert args[1] == 8000


@pytest.mark.django_db
def test_inner_run_run_simple_threaded_kwarg(inner_run_cmd):
    mock_run, _ = _run_inner(inner_run_cmd, extra_opts={"threaded": True})
    assert mock_run.call_args[1]["threaded"] is True


@pytest.mark.django_db
def test_inner_run_run_simple_reloader_interval(inner_run_cmd):
    mock_run, _ = _run_inner(inner_run_cmd, extra_opts={"reloader_interval": 3})
    assert mock_run.call_args[1]["reloader_interval"] == 3


# ── USE_STATICFILES handler ───────────────────────────────────────────────


@pytest.mark.django_db
def test_inner_run_staticfiles_handler_when_use_static_and_debug(inner_run_cmd):
    with patch(f"{_RSP_MODULE}.USE_STATICFILES", True):
        with patch(f"{_RSP_MODULE}.StaticFilesHandler") as mock_static:
            mock_static.return_value = MagicMock()
            with override_settings(DEBUG=True):
                _run_inner(inner_run_cmd, extra_opts={
                    "use_static_handler": True,
                    "insecure_serving": False,
                })
    mock_static.assert_called_once()


@pytest.mark.django_db
def test_inner_run_no_staticfiles_handler_when_not_debug(inner_run_cmd):
    with patch(f"{_RSP_MODULE}.USE_STATICFILES", True):
        with patch(f"{_RSP_MODULE}.StaticFilesHandler") as mock_static:
            with override_settings(DEBUG=False):
                _run_inner(inner_run_cmd, extra_opts={
                    "use_static_handler": True,
                    "insecure_serving": False,
                })
    mock_static.assert_not_called()


# ---------------------------------------------------------------------------
# postmortem closure (defined inside Command.handle when django_pdb is
# importable and pm=True)
# ---------------------------------------------------------------------------

import sys as _sys_module

_POSTMORTEM_HANDLE_OPTS = {
    "addrport": None,
    "startup_messages": "always",
    "pdb": False,
    "ipdb": False,
    "pm": True,
    "use_ipv6": False,
    "print_sql": False,
    "truncate_sql": 0,
    "print_sql_location": False,
    "output_file": None,
}


@pytest.fixture
def postmortem_fn(command):
    """Run Command.handle with mocked server startup to extract the postmortem closure."""
    from django.views import debug as dvd

    fake_pdb_module = MagicMock()
    fake_pdb_middleware = MagicMock()
    fake_pdb_middleware.PdbMiddleware = MagicMock()

    original_handler = dvd.technical_500_response
    with patch.dict(
        _sys_module.modules,
        {
            "django_pdb": fake_pdb_module,
            "django_pdb.middleware": fake_pdb_middleware,
        },
    ), patch(
        f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper",
    ), patch.object(
        command, "inner_run"
    ):
        command.handle(**_POSTMORTEM_HANDLE_OPTS)

    captured = dvd.technical_500_response
    dvd.technical_500_response = original_handler
    return captured


def test_postmortem_calls_pdb_post_mortem_when_no_ipdb(postmortem_fn):
    mock_tb = MagicMock()
    with patch(f"{_RSP_MODULE}.has_ipdb", return_value=False), patch(
        "pdb.post_mortem"
    ) as mock_pm:
        postmortem_fn(MagicMock(), ValueError, ValueError("error"), mock_tb)
    mock_pm.assert_called_once_with(mock_tb)


def test_postmortem_calls_ipdb_post_mortem_when_ipdb_available(postmortem_fn):
    mock_ipdb = MagicMock()
    mock_tb = MagicMock()
    with patch(f"{_RSP_MODULE}.has_ipdb", return_value=True), patch.dict(
        _sys_module.modules, {"ipdb": mock_ipdb}
    ):
        postmortem_fn(MagicMock(), ValueError, ValueError("error"), mock_tb)
    mock_ipdb.post_mortem.assert_called_once_with(mock_tb)


def test_postmortem_prints_exception_info_to_stderr(postmortem_fn, capsys):
    mock_tb = MagicMock()
    with patch(f"{_RSP_MODULE}.has_ipdb", return_value=False), patch("pdb.post_mortem"):
        postmortem_fn(MagicMock(), ValueError, ValueError("boom"), mock_tb)
    captured = capsys.readouterr()
    assert "Exception occurred" in captured.err
    assert "ValueError" in captured.err


# ---------------------------------------------------------------------------
# Command.handle
# ---------------------------------------------------------------------------

_HANDLE_BASE_OPTS = {
    "addrport": None,
    "startup_messages": "always",
    "pdb": False,
    "ipdb": False,
    "pm": False,
    "use_ipv6": False,
    "print_sql": False,
    "truncate_sql": 0,
    "print_sql_location": False,
    "output_file": None,
}


def _run_handle(command, extra_opts=None, monkeypatch=None, env_patches=None):
    """Call Command.handle with inner_run and cursordebugwrapper mocked."""
    opts = {**_HANDLE_BASE_OPTS, **(extra_opts or {})}
    with patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper"), \
         patch(f"{_RSP_MODULE}.setup_logger"), \
         patch.object(command, "inner_run"):
        command.handle(**opts)


# ── startup_messages variants ─────────────────────────────────────────────


@pytest.mark.django_db
def test_handle_startup_messages_reload_env_not_set(command, monkeypatch):
    monkeypatch.delenv("RUNSERVER_PLUS_SHOW_MESSAGES", raising=False)
    _run_handle(command, extra_opts={"startup_messages": "reload"})
    assert command.show_startup_messages is None


@pytest.mark.django_db
def test_handle_startup_messages_reload_env_set(command, monkeypatch):
    monkeypatch.setenv("RUNSERVER_PLUS_SHOW_MESSAGES", "1")
    _run_handle(command, extra_opts={"startup_messages": "reload"})
    assert command.show_startup_messages == "1"


@pytest.mark.django_db
def test_handle_startup_messages_once_env_not_set(command, monkeypatch):
    monkeypatch.delenv("RUNSERVER_PLUS_SHOW_MESSAGES", raising=False)
    _run_handle(command, extra_opts={"startup_messages": "once"})
    assert command.show_startup_messages is True


@pytest.mark.django_db
def test_handle_startup_messages_once_env_set(command, monkeypatch):
    monkeypatch.setenv("RUNSERVER_PLUS_SHOW_MESSAGES", "1")
    _run_handle(command, extra_opts={"startup_messages": "once"})
    assert command.show_startup_messages is False


@pytest.mark.django_db
def test_handle_startup_messages_never(command):
    _run_handle(command, extra_opts={"startup_messages": "never"})
    assert command.show_startup_messages is False


@pytest.mark.django_db
def test_handle_startup_messages_always(command):
    _run_handle(command, extra_opts={"startup_messages": "always"})
    assert command.show_startup_messages is True


@pytest.mark.django_db
def test_handle_sets_env_runserver_plus_show_messages(command, monkeypatch):
    monkeypatch.delenv("RUNSERVER_PLUS_SHOW_MESSAGES", raising=False)
    _run_handle(command)
    assert os.environ.get("RUNSERVER_PLUS_SHOW_MESSAGES") == "1"


# ── pdb/ipdb/pm with missing django_pdb ──────────────────────────────────


@pytest.mark.django_db
def test_handle_django_pdb_missing_no_flags_sets_pm_false(command):
    with patch.dict(_sys_module.modules, {"django_pdb": None, "django_pdb.middleware": None}):
        _run_handle(command, extra_opts={"pdb": False, "ipdb": False, "pm": False})


@pytest.mark.django_db
def test_handle_django_pdb_missing_pdb_flag_raises(command):
    with patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper"), \
         patch(f"{_RSP_MODULE}.setup_logger"), \
         patch.object(command, "inner_run"):
        with pytest.raises(CommandError, match="django-pdb is required"):
            with patch.dict(_sys_module.modules, {"django_pdb": None, "django_pdb.middleware": None}):
                command.handle(**{**_HANDLE_BASE_OPTS, "pdb": True})


@pytest.mark.django_db
def test_handle_django_pdb_missing_ipdb_flag_raises(command):
    with patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper"), \
         patch(f"{_RSP_MODULE}.setup_logger"), \
         patch.object(command, "inner_run"):
        with pytest.raises(CommandError, match="django-pdb is required"):
            with patch.dict(_sys_module.modules, {"django_pdb": None, "django_pdb.middleware": None}):
                command.handle(**{**_HANDLE_BASE_OPTS, "ipdb": True})


@pytest.mark.django_db
def test_handle_django_pdb_missing_pm_flag_raises(command):
    with patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper"), \
         patch(f"{_RSP_MODULE}.setup_logger"), \
         patch.object(command, "inner_run"):
        with pytest.raises(CommandError, match="django-pdb is required"):
            with patch.dict(_sys_module.modules, {"django_pdb": None, "django_pdb.middleware": None}):
                command.handle(**{**_HANDLE_BASE_OPTS, "pm": True})


# ── pdb/ipdb with django_pdb available ───────────────────────────────────


@pytest.mark.django_db
def test_handle_pdb_option_sets_always_break(command):
    fake_pdb_module = MagicMock()
    fake_middleware_cls = MagicMock()
    fake_pdb_module_middleware = MagicMock()
    fake_pdb_module_middleware.PdbMiddleware = fake_middleware_cls

    with override_settings(MIDDLEWARE=["django.middleware.common.CommonMiddleware"]), \
         patch.dict(
             _sys_module.modules,
             {"django_pdb": fake_pdb_module, "django_pdb.middleware": fake_pdb_module_middleware},
         ), patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper"), \
         patch(f"{_RSP_MODULE}.setup_logger"), \
         patch.object(command, "inner_run"):
        command.handle(**{**_HANDLE_BASE_OPTS, "pdb": True})

    assert fake_middleware_cls.always_break == "pdb"


@pytest.mark.django_db
def test_handle_ipdb_option_sets_always_break(command):
    fake_pdb_module = MagicMock()
    fake_middleware_cls = MagicMock()
    fake_pdb_module_middleware = MagicMock()
    fake_pdb_module_middleware.PdbMiddleware = fake_middleware_cls

    with override_settings(MIDDLEWARE=["django.middleware.common.CommonMiddleware"]), \
         patch.dict(
             _sys_module.modules,
             {"django_pdb": fake_pdb_module, "django_pdb.middleware": fake_pdb_module_middleware},
         ), patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper"), \
         patch(f"{_RSP_MODULE}.setup_logger"), \
         patch.object(command, "inner_run"):
        command.handle(**{**_HANDLE_BASE_OPTS, "ipdb": True})

    assert fake_middleware_cls.always_break == "ipdb"


# ── IPv6 support ──────────────────────────────────────────────────────────


@pytest.mark.django_db
def test_handle_use_ipv6_without_socket_support_raises(command):
    with patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper"), \
         patch(f"{_RSP_MODULE}.setup_logger"), \
         patch.object(command, "inner_run"), \
         patch(f"{_RSP_MODULE}.socket") as mock_socket:
        mock_socket.has_ipv6 = False
        with pytest.raises(CommandError, match="IPv6"):
            command.handle(**{**_HANDLE_BASE_OPTS, "use_ipv6": True})


# ── addrport parsing ──────────────────────────────────────────────────────


@pytest.mark.django_db
def test_handle_no_addrport_uses_default_port(command):
    _run_handle(command, extra_opts={"addrport": None})
    assert command.port == "8000"
    assert command.addr == "127.0.0.1"


@pytest.mark.django_db
def test_handle_addrport_from_settings(command):
    with override_settings(RUNSERVER_PLUS_SERVER_ADDRESS_PORT="9000"):
        _run_handle(command, extra_opts={"addrport": None})
    assert command.port == "9000"


@pytest.mark.django_db
def test_handle_addrport_port_only(command):
    _run_handle(command, extra_opts={"addrport": "9090"})
    assert command.port == "9090"
    assert command.addr == "127.0.0.1"


@pytest.mark.django_db
def test_handle_addrport_ip_and_port(command):
    _run_handle(command, extra_opts={"addrport": "192.168.1.1:7777"})
    assert command.addr == "192.168.1.1"
    assert command.port == "7777"


@pytest.mark.django_db
def test_handle_addrport_invalid_raises(command):
    with patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper"), \
         patch(f"{_RSP_MODULE}.setup_logger"), \
         patch.object(command, "inner_run"):
        with pytest.raises(CommandError, match="not a valid port number or address"):
            command.handle(**{**_HANDLE_BASE_OPTS, "addrport": "not_valid!"})


@pytest.mark.django_db
def test_handle_addrport_invalid_port_raises(command):
    with patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper"), \
         patch(f"{_RSP_MODULE}.setup_logger"), \
         patch.object(command, "inner_run"):
        with pytest.raises(CommandError, match="not a valid port number"):
            command.handle(**{**_HANDLE_BASE_OPTS, "addrport": "localhost:abc"})


@pytest.mark.django_db
def test_handle_addrport_ipv6_brackets(command):
    _run_handle(command, extra_opts={"addrport": "[::1]:8080"})
    assert command.addr == "::1"
    assert command.port == "8080"
    assert command.use_ipv6 is True
    assert command._raw_ipv6 is True


@pytest.mark.django_db
def test_handle_addrport_fqdn_with_use_ipv6_raises(command):
    with patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper"), \
         patch(f"{_RSP_MODULE}.setup_logger"), \
         patch.object(command, "inner_run"):
        with pytest.raises(CommandError, match="not a valid IPv6 address"):
            command.handle(**{**_HANDLE_BASE_OPTS, "addrport": "192.168.1.1:8080", "use_ipv6": True})


@pytest.mark.django_db
def test_handle_no_addr_with_ipv6_uses_ipv6_loopback(command):
    _run_handle(command, extra_opts={"addrport": "8080", "use_ipv6": True})
    assert command.addr == "::1"
    assert command._raw_ipv6 is True


# ── inner_run is called ───────────────────────────────────────────────────


@pytest.mark.django_db
def test_handle_calls_inner_run(command):
    with patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper"), \
         patch(f"{_RSP_MODULE}.setup_logger"), \
         patch.object(command, "inner_run") as mock_inner:
        command.handle(**_HANDLE_BASE_OPTS)
    mock_inner.assert_called_once()


# ── print_sql from settings ───────────────────────────────────────────────


@pytest.mark.django_db
def test_handle_print_sql_from_settings(command):
    with override_settings(RUNSERVER_PLUS_PRINT_SQL=True):
        with patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper") as mock_patch, \
             patch(f"{_RSP_MODULE}.setup_logger"), \
             patch.object(command, "inner_run"):
            command.handle(**_HANDLE_BASE_OPTS)
    mock_patch.assert_called_once()
    call_kwargs = mock_patch.call_args[1]
    assert call_kwargs["print_sql"] is True


@pytest.mark.django_db
def test_handle_print_sql_from_option(command):
    with patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper") as mock_patch, \
         patch(f"{_RSP_MODULE}.setup_logger"), \
         patch.object(command, "inner_run"):
        command.handle(**{**_HANDLE_BASE_OPTS, "print_sql": True})
    call_kwargs = mock_patch.call_args[1]
    assert call_kwargs["print_sql"] is True


@pytest.mark.django_db
def test_handle_truncate_sql_zero_means_none(command):
    with patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper") as mock_patch, \
         patch(f"{_RSP_MODULE}.setup_logger"), \
         patch.object(command, "inner_run"):
        command.handle(**{**_HANDLE_BASE_OPTS, "truncate_sql": 0})
    call_kwargs = mock_patch.call_args[1]
    assert call_kwargs["truncate"] is None


@pytest.mark.django_db
def test_handle_truncate_sql_nonzero_passed_through(command):
    with patch(f"{_RSP_MODULE}.monkey_patch_cursordebugwrapper") as mock_patch, \
         patch(f"{_RSP_MODULE}.setup_logger"), \
         patch.object(command, "inner_run"):
        command.handle(**{**_HANDLE_BASE_OPTS, "truncate_sql": 100})
    call_kwargs = mock_patch.call_args[1]
    assert call_kwargs["truncate"] == 100


# ---------------------------------------------------------------------------
# WrappedReloaderLoop.trigger_reload
# ---------------------------------------------------------------------------

try:
    from werkzeug import _reloader as _werkzeug_reloader

    _WrappedReloaderLoop = _werkzeug_reloader.reloader_loops.get("stat")
    _HAS_WRAPPED_RELOADER = _WrappedReloaderLoop is not None and _WrappedReloaderLoop.__name__ == "WrappedReloaderLoop"
except Exception:
    _HAS_WRAPPED_RELOADER = False
    _WrappedReloaderLoop = None


@pytest.fixture
def wrapped_reloader_instance():
    """Return a WrappedReloaderLoop instance with template file scanning patched out."""
    with patch(
        "django_extensions.management.commands.runserver_plus.get_all_template_files",
        return_value=set(),
    ):
        instance = _WrappedReloaderLoop()
    return instance


@pytest.mark.skipif(not _HAS_WRAPPED_RELOADER, reason="werkzeug not available")
def test_trigger_reload_calls_super_when_no_handler_returns_truthy(wrapped_reloader_instance):
    base_cls = _WrappedReloaderLoop.__bases__[0]
    with patch(
        "django_extensions.management.commands.runserver_plus.file_changed"
    ) as mock_signal, \
         patch.object(base_cls, "trigger_reload") as mock_super_reload:
        mock_signal.send.return_value = [(None, False), (None, None)]

        wrapped_reloader_instance.trigger_reload("/some/file.py")

    mock_signal.send.assert_called_once()
    call_kwargs = mock_signal.send.call_args
    assert call_kwargs.kwargs["file_path"].name == "file.py"
    mock_super_reload.assert_called_once_with("/some/file.py")


@pytest.mark.skipif(not _HAS_WRAPPED_RELOADER, reason="werkzeug not available")
def test_trigger_reload_logs_and_registers_when_handler_returns_truthy(wrapped_reloader_instance):
    with patch(
        "django_extensions.management.commands.runserver_plus.file_changed"
    ) as mock_signal, \
         patch.object(wrapped_reloader_instance, "register_file_changed") as mock_register, \
         patch("django_extensions.management.commands.runserver_plus._log") as mock_log:
        mock_signal.send.return_value = [(None, True)]

        wrapped_reloader_instance.trigger_reload("/some/template.html")

    mock_register.assert_called_once_with("/some/template.html")
    mock_log.assert_called_once()
    log_args = mock_log.call_args[0]
    assert log_args[0] == "info"
    assert "/some/template.html" in log_args[1]


@pytest.mark.skipif(not _HAS_WRAPPED_RELOADER, reason="werkzeug not available")
def test_trigger_reload_passes_path_object_to_file_changed(wrapped_reloader_instance):
    from pathlib import Path

    with patch(
        "django_extensions.management.commands.runserver_plus.file_changed"
    ) as mock_signal, \
         patch.object(_WrappedReloaderLoop.__bases__[0], "trigger_reload"):
        mock_signal.send.return_value = []

        wrapped_reloader_instance.trigger_reload("/some/path/module.py")

    _, kwargs = mock_signal.send.call_args
    assert isinstance(kwargs["file_path"], Path)
    assert kwargs["file_path"] == Path("/some/path/module.py")
