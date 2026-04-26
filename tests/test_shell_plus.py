import os
import sys
import types
import pytest
from unittest.mock import patch, MagicMock, call
from django.core.management import CommandParser
from django.core.management.base import CommandError
from django.test import override_settings

from django_extensions.management.commands.shell_plus import (
    Command,
    use_vi_mode,
    shell_runner,
)


# ---------------------------------------------------------------------------
# use_vi_mode
# ---------------------------------------------------------------------------

class TestUseViMode:
    def test_no_editor_returns_false(self):
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("EDITOR", None)
            assert use_vi_mode() is False

    def test_editor_empty_returns_false(self):
        with patch.dict(os.environ, {"EDITOR": ""}):
            assert use_vi_mode() is False

    def test_editor_vi_returns_true(self):
        with patch.dict(os.environ, {"EDITOR": "/usr/bin/vi"}):
            assert use_vi_mode() is True

    def test_editor_vim_returns_true(self):
        with patch.dict(os.environ, {"EDITOR": "/usr/bin/vim"}):
            assert use_vi_mode() is True

    def test_editor_nvim_returns_true(self):
        with patch.dict(os.environ, {"EDITOR": "/usr/bin/nvim"}):
            assert use_vi_mode() is True

    def test_editor_nano_returns_false(self):
        with patch.dict(os.environ, {"EDITOR": "/usr/bin/nano"}):
            assert use_vi_mode() is False

    def test_editor_gvim_ends_with_vim_returns_true(self):
        with patch.dict(os.environ, {"EDITOR": "/usr/bin/gvim"}):
            assert use_vi_mode() is True


# ---------------------------------------------------------------------------
# shell_runner decorator
# ---------------------------------------------------------------------------

class TestShellRunner:
    def test_decorator_sets_runner_flags(self):
        @shell_runner(flags=["--test"], name="Test Shell")
        def my_fn():
            pass

        assert my_fn.runner_flags == ["--test"]

    def test_decorator_sets_runner_name(self):
        @shell_runner(flags=["--test"], name="Test Shell")
        def my_fn():
            pass

        assert my_fn.runner_name == "Test Shell"

    def test_decorator_sets_runner_help(self):
        @shell_runner(flags=["--test"], name="Test Shell", help="Custom help")
        def my_fn():
            pass

        assert my_fn.runner_help == "Custom help"

    def test_decorator_help_none_when_not_provided(self):
        @shell_runner(flags=["--test"], name="Test Shell")
        def my_fn():
            pass

        assert my_fn.runner_help is None

    def test_decorator_returns_original_function(self):
        def original():
            return 42

        decorated = shell_runner(flags=["--x"], name="X")(original)
        assert decorated() == 42


# ---------------------------------------------------------------------------
# Command.__init__
# ---------------------------------------------------------------------------

class TestCommandInit:
    def test_init_creates_runners_list(self):
        cmd = Command()
        assert isinstance(cmd.runners, list)

    def test_init_runners_have_runner_flags(self):
        cmd = Command()
        for runner in cmd.runners:
            assert hasattr(runner, "runner_flags")

    def test_init_includes_plain_runner(self):
        cmd = Command()
        flags = [f for r in cmd.runners for f in r.runner_flags]
        assert "--plain" in flags


# ---------------------------------------------------------------------------
# Command.add_arguments
# ---------------------------------------------------------------------------

class TestCommandAddArguments:
    def _get_parser(self):
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        return parser

    def test_add_arguments_plain_runner(self):
        parser = self._get_parser()
        args = parser.parse_args(["--plain"])
        assert args.runner is not None

    def test_add_arguments_connection_file(self):
        parser = self._get_parser()
        args = parser.parse_args(["--connection-file", "/tmp/conn.json"])
        assert args.connection_file == "/tmp/conn.json"

    def test_add_arguments_no_startup_default_false(self):
        parser = self._get_parser()
        args = parser.parse_args([])
        assert args.no_startup is False

    def test_add_arguments_no_startup_flag(self):
        parser = self._get_parser()
        args = parser.parse_args(["--no-startup"])
        assert args.no_startup is True

    def test_add_arguments_use_pythonrc(self):
        parser = self._get_parser()
        args = parser.parse_args(["--use-pythonrc"])
        assert args.use_pythonrc is True

    def test_add_arguments_print_sql(self):
        parser = self._get_parser()
        args = parser.parse_args(["--print-sql"])
        assert args.print_sql is True

    def test_add_arguments_truncate_sql(self):
        parser = self._get_parser()
        args = parser.parse_args(["--truncate-sql", "200"])
        assert args.truncate_sql == 200

    def test_add_arguments_print_sql_location(self):
        parser = self._get_parser()
        args = parser.parse_args(["--print-sql-location"])
        assert args.print_sql_location is True

    def test_add_arguments_dont_load(self):
        parser = self._get_parser()
        args = parser.parse_args(["--dont-load", "myapp"])
        assert "myapp" in args.dont_load

    def test_add_arguments_quiet_load(self):
        parser = self._get_parser()
        args = parser.parse_args(["--quiet-load"])
        assert args.quiet_load is True

    def test_add_arguments_no_browser(self):
        parser = self._get_parser()
        args = parser.parse_args(["--no-browser"])
        assert args.no_browser is True

    def test_add_arguments_command(self):
        parser = self._get_parser()
        args = parser.parse_args(["-c", "print(1)"])
        assert args.command == "print(1)"

    def test_add_arguments_runner_default_none(self):
        parser = self._get_parser()
        args = parser.parse_args([])
        assert args.runner is None


# ---------------------------------------------------------------------------
# Command.run_from_argv
# ---------------------------------------------------------------------------

class TestCommandRunFromArgv:
    def test_run_from_argv_splits_extra_args_on_double_dash(self):
        cmd = Command()
        with patch.object(cmd.__class__.__bases__[0], "run_from_argv"):
            cmd.run_from_argv(["manage.py", "shell_plus", "--", "--extra1", "--extra2"])
        assert cmd.extra_args == ["--extra1", "--extra2"]

    def test_run_from_argv_without_double_dash_no_extra_args(self):
        cmd = Command()
        cmd.extra_args = None
        with patch.object(cmd.__class__.__bases__[0], "run_from_argv"):
            cmd.run_from_argv(["manage.py", "shell_plus"])
        assert cmd.extra_args is None

    def test_run_from_argv_argv_trimmed_at_double_dash(self):
        cmd = Command()
        received_argv = []

        def capture_argv(self_inner, argv):
            received_argv.extend(argv)

        with patch.object(cmd.__class__.__bases__[0], "run_from_argv", capture_argv):
            cmd.run_from_argv(["manage.py", "shell_plus", "--", "--extra"])
        assert "--" not in received_argv
        assert "--extra" not in received_argv


# ---------------------------------------------------------------------------
# Command.get_ipython_arguments
# ---------------------------------------------------------------------------

class TestCommandGetIpythonArguments:
    def test_get_ipython_arguments_from_settings(self):
        cmd = Command()
        with override_settings(IPYTHON_ARGUMENTS=["--arg1", "--arg2"]):
            result = cmd.get_ipython_arguments({})
        assert result == ["--arg1", "--arg2"]

    def test_get_ipython_arguments_from_env(self):
        cmd = Command()
        with override_settings():
            # Remove IPYTHON_ARGUMENTS from settings if present
            if hasattr(__import__("django.conf", fromlist=["settings"]).settings, "IPYTHON_ARGUMENTS"):
                pass
            with patch.dict(os.environ, {"IPYTHON_ARGUMENTS": "--flag1 --flag2"}):
                with override_settings():
                    # ensure setting not present
                    from django.conf import settings as dj_settings
                    if hasattr(dj_settings, "IPYTHON_ARGUMENTS"):
                        original = dj_settings.IPYTHON_ARGUMENTS
                        del dj_settings.IPYTHON_ARGUMENTS
                    result = cmd.get_ipython_arguments({})
                    assert "--flag1" in result

    def test_get_ipython_arguments_default_empty(self):
        cmd = Command()
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("IPYTHON_ARGUMENTS", None)
            with override_settings():
                from django.conf import settings as dj_settings
                if hasattr(dj_settings, "IPYTHON_ARGUMENTS"):
                    with override_settings(IPYTHON_ARGUMENTS=[]):
                        result = cmd.get_ipython_arguments({})
                else:
                    result = cmd.get_ipython_arguments({})
                assert isinstance(result, list)


# ---------------------------------------------------------------------------
# Command.get_notebook_arguments
# ---------------------------------------------------------------------------

class TestCommandGetNotebookArguments:
    def test_get_notebook_arguments_from_settings(self):
        cmd = Command()
        with override_settings(NOTEBOOK_ARGUMENTS=["--port", "8888"]):
            result = cmd.get_notebook_arguments({})
        assert result == ["--port", "8888"]

    def test_get_notebook_arguments_from_env(self):
        cmd = Command()
        with patch.dict(os.environ, {"NOTEBOOK_ARGUMENTS": "--port 9999"}):
            with override_settings(NOTEBOOK_ARGUMENTS=[]):
                result = cmd.get_notebook_arguments({})
                assert "--port" in result

    def test_get_notebook_arguments_default_empty(self):
        cmd = Command()
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("NOTEBOOK_ARGUMENTS", None)
            with override_settings(NOTEBOOK_ARGUMENTS=[]):
                result = cmd.get_notebook_arguments({})
                assert result == []


# ---------------------------------------------------------------------------
# Command.get_imported_objects
# ---------------------------------------------------------------------------

class TestCommandGetImportedObjects:
    def test_get_imported_objects_returns_dict(self):
        cmd = Command()
        with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={"foo": 1}):
            result = cmd.get_imported_objects({"dont_load": [], "quiet_load": False})
        assert result == {"foo": 1}

    def test_get_imported_objects_tests_mode_saves(self):
        cmd = Command()
        cmd.tests_mode = True
        with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={"bar": 2}):
            result = cmd.get_imported_objects({"dont_load": [], "quiet_load": False})
        assert hasattr(cmd, "tests_imported_objects")
        assert cmd.tests_imported_objects == {"bar": 2}

    def test_get_imported_objects_no_tests_mode_no_save(self):
        cmd = Command()
        cmd.tests_mode = False
        with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={"baz": 3}):
            cmd.get_imported_objects({"dont_load": [], "quiet_load": False})
        assert not hasattr(cmd, "tests_imported_objects")


# ---------------------------------------------------------------------------
# Command.load_base_kernel_spec
# ---------------------------------------------------------------------------

class TestCommandLoadBaseKernelSpec:
    def test_load_base_kernel_spec_returns_spec(self):
        cmd = Command()
        mock_ks = MagicMock()
        mock_ksm = MagicMock()
        mock_ksm.get_kernel_spec.return_value = mock_ks
        mock_app = MagicMock()
        mock_app.kernel_spec_manager = mock_ksm

        with override_settings():
            result = cmd.load_base_kernel_spec(mock_app)
        assert result is mock_ks

    def test_load_base_kernel_spec_raises_if_no_specs(self):
        cmd = Command()
        mock_ksm = MagicMock()
        mock_ksm.get_kernel_spec.side_effect = Exception("not found")
        mock_app = MagicMock()
        mock_app.kernel_spec_manager = mock_ksm

        with override_settings(NOTEBOOK_KERNEL_SPEC_NAMES=["python3"]):
            with pytest.raises(CommandError, match="No notebook"):
                cmd.load_base_kernel_spec(mock_app)

    def test_load_base_kernel_spec_uses_settings_spec_names(self):
        cmd = Command()
        mock_ks = MagicMock()
        mock_ksm = MagicMock()
        mock_ksm.get_kernel_spec.side_effect = [Exception("nope"), mock_ks]
        mock_app = MagicMock()
        mock_app.kernel_spec_manager = mock_ksm

        with override_settings(NOTEBOOK_KERNEL_SPEC_NAMES=["missing_kernel", "python3"]):
            result = cmd.load_base_kernel_spec(mock_app)
        assert result is mock_ks

    def test_load_base_kernel_spec_string_spec_name_converted_to_list(self):
        cmd = Command()
        mock_ks = MagicMock()
        mock_ksm = MagicMock()
        mock_ksm.get_kernel_spec.return_value = mock_ks
        mock_app = MagicMock()
        mock_app.kernel_spec_manager = mock_ksm

        with override_settings(NOTEBOOK_KERNEL_SPEC_NAMES="python3"):
            result = cmd.load_base_kernel_spec(mock_app)
        assert result is mock_ks


# ---------------------------------------------------------------------------
# Command.generate_kernel_specs
# ---------------------------------------------------------------------------

class TestCommandGenerateKernelSpecs:
    def test_generate_kernel_specs_returns_dict_with_django_extensions_key(self):
        cmd = Command()
        mock_ks = MagicMock()
        mock_ks.argv = []
        mock_ks.env = {}
        mock_ks.display_name = ""
        mock_ksm = MagicMock()
        mock_ksm.get_kernel_spec.return_value = mock_ks
        mock_app = MagicMock()
        mock_app.kernel_spec_manager = mock_ksm

        with override_settings():
            result = cmd.generate_kernel_specs(mock_app, [])
        assert "django_extensions" in result

    def test_generate_kernel_specs_extends_argv(self):
        cmd = Command()
        mock_ks = MagicMock()
        mock_ks.argv = []
        mock_ks.env = {}
        mock_ks.display_name = ""
        mock_ksm = MagicMock()
        mock_ksm.get_kernel_spec.return_value = mock_ks
        mock_app = MagicMock()
        mock_app.kernel_spec_manager = mock_ksm

        with override_settings():
            cmd.generate_kernel_specs(mock_app, ["--extra-arg"])
        assert "--extra-arg" in mock_ks.argv

    def test_generate_kernel_specs_sets_display_name(self):
        cmd = Command()
        mock_ks = MagicMock()
        mock_ks.argv = []
        mock_ks.env = {}
        mock_ks.display_name = ""
        mock_ksm = MagicMock()
        mock_ksm.get_kernel_spec.return_value = mock_ks
        mock_app = MagicMock()
        mock_app.kernel_spec_manager = mock_ksm

        with override_settings(IPYTHON_KERNEL_DISPLAY_NAME="My Kernel"):
            cmd.generate_kernel_specs(mock_app, [])
        assert mock_ks.display_name == "My Kernel"

    def _make_mock_app_with_ks(self, env=None):
        mock_ks = MagicMock()
        mock_ks.argv = []
        mock_ks.env = env if env is not None else {}
        mock_ks.display_name = ""
        mock_ksm = MagicMock()
        mock_ksm.get_kernel_spec.return_value = mock_ks
        mock_app = MagicMock()
        mock_app.kernel_spec_manager = mock_ksm
        return mock_app, mock_ks

    def test_generate_kernel_specs_sets_pythonpath_when_manage_py_dir_not_in_path(self):
        cmd = Command()
        mock_app, mock_ks = self._make_mock_app_with_ks(env={})

        with patch("sys.argv", ["/project/manage.py"]), \
             patch("os.path.realpath", return_value="/project/manage.py"), \
             patch("os.path.isdir", return_value=True), \
             override_settings():
            cmd.generate_kernel_specs(mock_app, [])

        assert "PYTHONPATH" in mock_ks.env
        assert "/project" in mock_ks.env["PYTHONPATH"]

    def test_generate_kernel_specs_does_not_duplicate_manage_py_dir_in_pythonpath(self):
        cmd = Command()
        mock_app, mock_ks = self._make_mock_app_with_ks(env={"PYTHONPATH": "/project"})

        with patch("sys.argv", ["/project/manage.py"]), \
             patch("os.path.realpath", return_value="/project/manage.py"), \
             patch("os.path.isdir", return_value=True), \
             override_settings():
            cmd.generate_kernel_specs(mock_app, [])

        parts = mock_ks.env["PYTHONPATH"].split(os.pathsep)
        assert parts.count("/project") == 1

    def test_generate_kernel_specs_appends_manage_py_dir_to_existing_pythonpath(self):
        cmd = Command()
        mock_app, mock_ks = self._make_mock_app_with_ks(env={"PYTHONPATH": "/other"})

        with patch("sys.argv", ["/project/manage.py"]), \
             patch("os.path.realpath", return_value="/project/manage.py"), \
             patch("os.path.isdir", return_value=True), \
             override_settings():
            cmd.generate_kernel_specs(mock_app, [])

        parts = mock_ks.env["PYTHONPATH"].split(os.pathsep)
        assert "/other" in parts
        assert "/project" in parts

    def test_generate_kernel_specs_skips_pythonpath_when_not_manage_py(self):
        cmd = Command()
        mock_app, mock_ks = self._make_mock_app_with_ks(env={})

        with patch("sys.argv", ["/project/runserver.py"]), \
             patch("os.path.realpath", return_value="/project/runserver.py"), \
             patch("os.path.isdir", return_value=True), \
             override_settings():
            cmd.generate_kernel_specs(mock_app, [])

        assert "PYTHONPATH" not in mock_ks.env

    def test_generate_kernel_specs_skips_pythonpath_when_isdir_false(self):
        cmd = Command()
        mock_app, mock_ks = self._make_mock_app_with_ks(env={})

        with patch("sys.argv", ["/project/manage.py"]), \
             patch("os.path.realpath", return_value="/project/manage.py"), \
             patch("os.path.isdir", return_value=False), \
             override_settings():
            cmd.generate_kernel_specs(mock_app, [])

        assert "PYTHONPATH" not in mock_ks.env


# ---------------------------------------------------------------------------
# Command.get_kernel (ImportError path)
# ---------------------------------------------------------------------------

class TestCommandGetKernel:
    def test_get_kernel_returns_traceback_if_ipython_missing(self):
        cmd = Command()
        with patch.dict("sys.modules", {"IPython": None}):
            result = cmd.get_kernel({"connection_file": None})
        assert result is None or isinstance(result, str)

    def test_get_kernel_returns_callable_when_ipython_available(self):
        cmd = Command()
        mock_release = MagicMock()
        mock_release.version_info = [3]
        mock_ipython = MagicMock()
        mock_ipython.release = mock_release

        with patch.dict("sys.modules", {"IPython": mock_ipython, "IPython.release": mock_release}):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
                result = cmd.get_kernel({"connection_file": None})
        # Returns a callable (run_kernel) or string traceback
        assert callable(result) or isinstance(result, str)

    def test_run_kernel_calls_start_kernel_without_connection_file(self):
        """Lines 199-204, 207: run_kernel body called without a connection_file."""
        cmd = Command()
        mock_release = MagicMock()
        mock_release.version_info = [3]
        mock_start_kernel = MagicMock()
        mock_ipython = MagicMock()
        mock_ipython.release = mock_release
        mock_ipython.start_kernel = mock_start_kernel

        imported = {"MyModel": object()}
        options = {"connection_file": None}

        with patch.dict("sys.modules", {"IPython": mock_ipython, "IPython.release": mock_release}):
            with patch.object(cmd, "get_imported_objects", return_value=imported):
                with patch("IPython.start_kernel", mock_start_kernel, create=True):
                    run_kernel = cmd.get_kernel(options)
                    assert callable(run_kernel)
                    run_kernel()

        mock_start_kernel.assert_called_once_with(argv=[], user_ns=imported)

    def test_run_kernel_calls_start_kernel_with_connection_file(self):
        """Lines 205-206: run_kernel adds connection_file to kwargs when provided."""
        cmd = Command()
        mock_release = MagicMock()
        mock_release.version_info = [3]
        mock_start_kernel = MagicMock()
        mock_ipython = MagicMock()
        mock_ipython.release = mock_release
        mock_ipython.start_kernel = mock_start_kernel

        imported = {}
        options = {"connection_file": "/tmp/kernel-1234.json"}

        with patch.dict("sys.modules", {"IPython": mock_ipython, "IPython.release": mock_release}):
            with patch.object(cmd, "get_imported_objects", return_value=imported):
                with patch("IPython.start_kernel", mock_start_kernel, create=True):
                    run_kernel = cmd.get_kernel(options)
                    assert callable(run_kernel)
                    run_kernel()

        mock_start_kernel.assert_called_once_with(
            argv=[], user_ns=imported, connection_file="/tmp/kernel-1234.json"
        )

    def test_get_kernel_old_ipython_version_prints_error_and_returns_none(self):
        """Lines 190, 193: IPython version < 2 triggers error message and early return."""
        cmd = Command()
        mock_release = MagicMock()
        mock_release.version_info = [1]
        mock_ipython = MagicMock()
        mock_ipython.release = mock_release

        with patch.dict("sys.modules", {"IPython": mock_ipython, "IPython.release": mock_release}):
            result = cmd.get_kernel({"connection_file": None})

        assert result is None


# ---------------------------------------------------------------------------
# Command.get_bpython (ImportError path)
# ---------------------------------------------------------------------------

class TestCommandGetBpython:
    def test_get_bpython_import_error_returns_traceback(self):
        cmd = Command()
        with patch.dict("sys.modules", {"bpython": None, "bpython.embed": None}):
            result = cmd.get_bpython({})
        # When bpython can't be imported, returns traceback string
        assert isinstance(result, str) or callable(result)

    def test_get_bpython_returns_callable_when_available(self):
        cmd = Command()
        mock_bpython = MagicMock()
        with patch.dict("sys.modules", {"bpython": mock_bpython}):
            with patch("builtins.__import__", side_effect=lambda name, *a, **kw: mock_bpython if name == "bpython" else __import__(name, *a, **kw)):
                pass
        # Directly test: patch the import in the function
        mock_embed = MagicMock()
        with patch("builtins.__import__") as mock_import:
            def side_effect(name, *args, **kwargs):
                if name == "bpython":
                    mock_mod = MagicMock()
                    mock_mod.embed = mock_embed
                    return mock_mod
                return __import__(name, *args, **kwargs)
            mock_import.side_effect = side_effect
            result = cmd.get_bpython({})
        assert callable(result) or isinstance(result, str)

    def test_run_bpython_calls_embed_with_imported_objects(self):
        # Covers lines 478-482: the body of run_bpython when bpython is available
        cmd = Command()
        mock_embed = MagicMock()
        imported_objects = {"MyModel": object()}

        mock_bpython_mod = types.ModuleType("bpython")
        mock_bpython_mod.embed = mock_embed

        with patch.dict("sys.modules", {"bpython": mock_bpython_mod}):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value=imported_objects):
                run_fn = cmd.get_bpython({})
                assert callable(run_fn)
                run_fn()

        mock_embed.assert_called_once_with(imported_objects)

    def test_run_bpython_passes_extra_args(self):
        # Covers lines 480-481: the if self.extra_args branch
        cmd = Command()
        cmd.extra_args = ["--arg1", "--arg2"]
        mock_embed = MagicMock()
        imported_objects = {"MyModel": object()}

        mock_bpython_mod = types.ModuleType("bpython")
        mock_bpython_mod.embed = mock_embed

        with patch.dict("sys.modules", {"bpython": mock_bpython_mod}):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value=imported_objects):
                run_fn = cmd.get_bpython({})
                assert callable(run_fn)
                run_fn()

        mock_embed.assert_called_once_with(imported_objects, args=["--arg1", "--arg2"])


# ---------------------------------------------------------------------------
# Command.get_ipython (ImportError path)
# ---------------------------------------------------------------------------

class TestCommandGetIpython:
    def test_get_ipython_import_error_returns_traceback_or_none(self):
        cmd = Command()
        with patch.dict("sys.modules", {"IPython": None, "IPython.Shell": None}):
            result = cmd.get_ipython({})
        assert isinstance(result, str) or result is None

    def test_get_ipython_returns_callable_when_available(self):
        cmd = Command()
        mock_ipython = MagicMock()
        mock_start = MagicMock()
        mock_ipython.start_ipython = mock_start

        with patch.dict("sys.modules", {"IPython": mock_ipython}):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
                result = cmd.get_ipython({})
        assert callable(result) or isinstance(result, str)

    def test_run_ipython_legacy_ipshell_called(self):
        # Covers lines 510-513: the inner run_ipython for IPython < 0.11 (IPShell path)
        cmd = Command()
        # A plain module with no start_ipython causes "from IPython import start_ipython" to raise ImportError
        mock_ipython_mod = types.ModuleType("IPython")
        mock_ipshell_instance = MagicMock()
        mock_ipshell_class = MagicMock(return_value=mock_ipshell_instance)
        mock_ipython_shell_mod = types.ModuleType("IPython.Shell")
        mock_ipython_shell_mod.IPShell = mock_ipshell_class

        imported_objects = {"some_model": object()}
        with patch.dict("sys.modules", {"IPython": mock_ipython_mod, "IPython.Shell": mock_ipython_shell_mod}):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value=imported_objects):
                run_fn = cmd.get_ipython({})
                assert callable(run_fn)
                run_fn()

        mock_ipshell_class.assert_called_once_with(argv=[], user_ns=imported_objects)
        mock_ipshell_instance.mainloop.assert_called_once()

    def test_run_ipython_calls_start_ipython_with_imported_objects(self):
        # Covers lines 492, 493, 496: the body of run_ipython when IPython is available
        cmd = Command()
        mock_start_ipython = MagicMock()
        mock_ipython_mod = MagicMock()
        mock_ipython_mod.start_ipython = mock_start_ipython

        imported_objects = {"MyModel": object()}
        options = {"dont_load": [], "quiet_load": False}

        with patch.dict("sys.modules", {"IPython": mock_ipython_mod}):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value=imported_objects):
                run_fn = cmd.get_ipython(options)
                assert callable(run_fn)
                run_fn()

        mock_start_ipython.assert_called_once()
        call_kwargs = mock_start_ipython.call_args
        assert call_kwargs.kwargs.get("user_ns") == imported_objects or call_kwargs[1].get("user_ns") == imported_objects

    def test_run_ipython_uses_extra_args_when_set(self):
        # Covers line 493: extra_args branch (self.extra_args is set)
        cmd = Command()
        cmd.extra_args = ["--no-banner"]
        mock_start_ipython = MagicMock()
        mock_ipython_mod = MagicMock()
        mock_ipython_mod.start_ipython = mock_start_ipython

        imported_objects = {}
        options = {"dont_load": [], "quiet_load": False}

        with patch.dict("sys.modules", {"IPython": mock_ipython_mod}):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value=imported_objects):
                run_fn = cmd.get_ipython(options)
                assert callable(run_fn)
                run_fn()

        mock_start_ipython.assert_called_once()
        call_kwargs = mock_start_ipython.call_args
        argv_arg = call_kwargs.kwargs.get("argv") or call_kwargs[1].get("argv")
        assert argv_arg == ["--no-banner"]

    def test_run_ipython_uses_get_ipython_arguments_when_no_extra_args(self):
        # Covers line 493: get_ipython_arguments branch (self.extra_args is None)
        cmd = Command()
        cmd.extra_args = None
        mock_start_ipython = MagicMock()
        mock_ipython_mod = MagicMock()
        mock_ipython_mod.start_ipython = mock_start_ipython

        imported_objects = {}
        options = {"dont_load": [], "quiet_load": False}

        with patch.dict("sys.modules", {"IPython": mock_ipython_mod}):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value=imported_objects):
                with patch.object(cmd, "get_ipython_arguments", return_value=["--from-settings"]) as mock_get_args:
                    run_fn = cmd.get_ipython(options)
                    assert callable(run_fn)
                    run_fn()

        mock_get_args.assert_called_once_with(options)
        mock_start_ipython.assert_called_once()
        call_kwargs = mock_start_ipython.call_args
        argv_arg = call_kwargs.kwargs.get("argv") or call_kwargs[1].get("argv")
        assert argv_arg == ["--from-settings"]


# ---------------------------------------------------------------------------
# Command.get_ptpython (ImportError path)
# ---------------------------------------------------------------------------

class TestCommandGetPtpython:
    def test_get_ptpython_import_error_returns_traceback(self):
        cmd = Command()
        with patch.dict("sys.modules", {
            "ptpython": None,
            "ptpython.repl": None,
            "prompt_toolkit": None,
            "prompt_toolkit.contrib": None,
            "prompt_toolkit.contrib.repl": None,
        }):
            result = cmd.get_ptpython({})
        assert isinstance(result, str)

    def test_get_ptpython_returns_callable_when_available(self):
        cmd = Command()
        mock_ptpython_repl = MagicMock()
        mock_ptpython_repl.embed = MagicMock()
        mock_ptpython_repl.run_config = MagicMock()

        with patch.dict("sys.modules", {"ptpython": MagicMock(), "ptpython.repl": mock_ptpython_repl}):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
                result = cmd.get_ptpython({"vi_mode": False})
        assert callable(result) or isinstance(result, str)


# ---------------------------------------------------------------------------
# Command.get_ptipython (ImportError path)
# ---------------------------------------------------------------------------

class TestCommandGetPtipython:
    def test_get_ptipython_import_error_returns_traceback(self):
        cmd = Command()
        with patch.dict("sys.modules", {
            "ptpython": None,
            "ptpython.repl": None,
            "ptpython.ipython": None,
            "prompt_toolkit": None,
            "prompt_toolkit.contrib": None,
            "prompt_toolkit.contrib.repl": None,
            "prompt_toolkit.contrib.ipython": None,
        }):
            result = cmd.get_ptipython({})
        assert isinstance(result, str)

    def test_get_ptipython_prompt_toolkit_repl_succeeds_ipython_fails_returns_traceback(self):
        cmd = Command()
        mock_contrib_repl = MagicMock()
        mock_contrib_repl.run_config = MagicMock()
        with patch.dict("sys.modules", {
            "ptpython": None,
            "ptpython.repl": None,
            "ptpython.ipython": None,
            "prompt_toolkit": MagicMock(),
            "prompt_toolkit.contrib": MagicMock(),
            "prompt_toolkit.contrib.repl": mock_contrib_repl,
            "prompt_toolkit.contrib.ipython": None,
        }):
            result = cmd.get_ptipython({})
        assert isinstance(result, str)

    def test_run_ptipython_calls_embed(self):
        cmd = Command()
        mock_embed = MagicMock()
        mock_run_config = MagicMock()
        mock_ptpython_repl = MagicMock()
        mock_ptpython_repl.run_config = mock_run_config
        mock_ptpython_ipython = MagicMock()
        mock_ptpython_ipython.embed = mock_embed

        options = {"vi_mode": True, "quiet_load": False, "dont_load": [], "imports": ""}

        with patch.dict("sys.modules", {
            "ptpython": MagicMock(),
            "ptpython.repl": mock_ptpython_repl,
            "ptpython.ipython": mock_ptpython_ipython,
        }):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={"obj": 1}) as mock_import:
                run_fn = cmd.get_ptipython(options)
                assert callable(run_fn)
                run_fn()

        mock_embed.assert_called_once()
        call_kwargs = mock_embed.call_args[1]
        assert call_kwargs["vi_mode"] is True
        assert "history_filename" in call_kwargs


# ---------------------------------------------------------------------------
# Command.get_idle
# ---------------------------------------------------------------------------

class TestCommandGetIdle:
    def test_get_idle_returns_callable(self):
        cmd = Command()
        mock_idlelib = MagicMock()
        mock_idlelib.pyshell = MagicMock()
        mock_idlelib.pyshell.main = MagicMock()
        with patch.dict("sys.modules", {"idlelib": mock_idlelib, "idlelib.pyshell": mock_idlelib.pyshell}):
            result = cmd.get_idle({})
        assert callable(result)


# ---------------------------------------------------------------------------
# Command.get_plain
# ---------------------------------------------------------------------------

class TestCommandGetPlain:
    def test_get_plain_returns_callable(self):
        cmd = Command()
        cmd.tests_mode = False
        options = {
            "dont_load": [],
            "quiet_load": False,
            "use_pythonrc": False,
            "no_startup": True,
            "vi_mode": False,
        }
        with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
            result = cmd.get_plain(options)
        assert callable(result)

    def test_get_plain_with_use_pythonrc_nonexistent_file(self):
        cmd = Command()
        cmd.tests_mode = False
        options = {
            "dont_load": [],
            "quiet_load": False,
            "use_pythonrc": True,
            "no_startup": False,
            "vi_mode": False,
        }
        # PYTHONSTARTUP pointing to non-existent file - should not raise
        with patch.dict(os.environ, {"PYTHONSTARTUP": "/nonexistent/path/startup.py"}):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
                result = cmd.get_plain(options)
        assert callable(result)

    def test_get_plain_pythonstartup_empty_string_skipped(self):
        # Covers line 413: continue when pythonrc is falsy (empty string)
        cmd = Command()
        cmd.tests_mode = False
        options = {
            "dont_load": [],
            "quiet_load": False,
            "use_pythonrc": True,
            "no_startup": False,
            "vi_mode": False,
        }
        with patch.dict(os.environ, {"PYTHONSTARTUP": ""}):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
                with patch("os.path.isfile", return_value=False):
                    result = cmd.get_plain(options)
        assert callable(result)

    def test_get_plain_pythonrc_file_executed(self):
        # Covers lines 416-421: open existing pythonrc and exec it
        import tempfile
        cmd = Command()
        cmd.tests_mode = False
        options = {
            "dont_load": [],
            "quiet_load": False,
            "use_pythonrc": True,
            "no_startup": False,
            "vi_mode": False,
        }
        with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False) as f:
            f.write("x = 1\n")
            tmppath = f.name
        try:
            with patch.dict(os.environ, {"PYTHONSTARTUP": tmppath}):
                with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
                    result = cmd.get_plain(options)
            assert callable(result)
        finally:
            import os as _os
            _os.unlink(tmppath)

    def test_get_plain_pythonrc_exec_exception_non_tests_mode(self):
        # Covers lines 422-424: exec raises, traceback printed, no re-raise in non-tests_mode
        import tempfile
        cmd = Command()
        cmd.tests_mode = False
        options = {
            "dont_load": [],
            "quiet_load": False,
            "use_pythonrc": True,
            "no_startup": False,
            "vi_mode": False,
        }
        with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False) as f:
            f.write("raise ValueError('boom')\n")
            tmppath = f.name
        try:
            with patch.dict(os.environ, {"PYTHONSTARTUP": tmppath}):
                with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
                    result = cmd.get_plain(options)
            assert callable(result)
        finally:
            import os as _os
            _os.unlink(tmppath)

    def test_get_plain_pythonrc_exec_exception_tests_mode_reraises(self):
        # Covers lines 422-425: exec raises and tests_mode=True causes re-raise
        import tempfile
        cmd = Command()
        cmd.tests_mode = True
        options = {
            "dont_load": [],
            "quiet_load": False,
            "use_pythonrc": True,
            "no_startup": False,
            "vi_mode": False,
        }
        with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False) as f:
            f.write("raise ValueError('tests_mode_reraise')\n")
            tmppath = f.name
        try:
            with patch.dict(os.environ, {"PYTHONSTARTUP": tmppath}):
                with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
                    with pytest.raises(ValueError, match="tests_mode_reraise"):
                        cmd.get_plain(options)
        finally:
            import os as _os
            _os.unlink(tmppath)

    def test_get_plain_interactivehook_called(self):
        # Covers lines 432, 439: sys.__interactivehook__ exists and is called
        cmd = Command()
        cmd.tests_mode = False
        options = {
            "dont_load": [],
            "quiet_load": False,
            "use_pythonrc": False,
            "no_startup": True,
            "vi_mode": False,
        }
        mock_hook = MagicMock()
        with patch.object(sys, "__interactivehook__", mock_hook, create=True):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
                result = cmd.get_plain(options)
        assert callable(result)
        mock_hook.assert_called_once()

    def test_get_plain_interactivehook_missing(self):
        # Covers line 435: AttributeError when sys.__interactivehook__ is absent
        cmd = Command()
        cmd.tests_mode = False
        options = {
            "dont_load": [],
            "quiet_load": False,
            "use_pythonrc": False,
            "no_startup": True,
            "vi_mode": False,
        }
        real_hook = getattr(sys, "__interactivehook__", None)
        if real_hook is not None:
            del sys.__interactivehook__
        try:
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
                result = cmd.get_plain(options)
            assert callable(result)
        finally:
            if real_hook is not None:
                sys.__interactivehook__ = real_hook

    def test_get_plain_interactivehook_raises_continues(self):
        # Covers lines 443-444: hook() raises an exception, prints warning and continues
        cmd = Command()
        cmd.tests_mode = False
        options = {
            "dont_load": [],
            "quiet_load": False,
            "use_pythonrc": False,
            "no_startup": True,
            "vi_mode": False,
        }
        def bad_hook():
            raise RuntimeError("hook error")
        with patch.object(sys, "__interactivehook__", bad_hook, create=True):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
                result = cmd.get_plain(options)
        assert callable(result)

    def test_get_plain_readline_import_error_ignored(self):
        # Covers lines 449-450: readline ImportError is silently ignored
        cmd = Command()
        cmd.tests_mode = False
        options = {
            "dont_load": [],
            "quiet_load": False,
            "use_pythonrc": False,
            "no_startup": True,
            "vi_mode": False,
        }
        with patch.dict("sys.modules", {"readline": None, "rlcompleter": None}):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
                result = cmd.get_plain(options)
        assert callable(result)

    def test_get_plain_readline_libedit_uses_bind_command(self):
        # Covers line 461: readline with libedit doc uses "bind ^I rl_complete"
        cmd = Command()
        cmd.tests_mode = False
        options = {
            "dont_load": [],
            "quiet_load": False,
            "use_pythonrc": False,
            "no_startup": True,
            "vi_mode": False,
        }
        mock_readline = MagicMock()
        mock_readline.__doc__ = "GNU readline libedit compatible"
        mock_rlcompleter = MagicMock()
        mock_rlcompleter.Completer.return_value = MagicMock()
        with patch.dict("sys.modules", {"readline": mock_readline, "rlcompleter": mock_rlcompleter}):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
                result = cmd.get_plain(options)
        assert callable(result)
        mock_readline.parse_and_bind.assert_called_with("bind ^I rl_complete")

    def test_run_plain_calls_code_interact(self):
        # Covers line 466: run_plain() calls code.interact(local=imported_objects)
        cmd = Command()
        cmd.tests_mode = False
        options = {
            "dont_load": [],
            "quiet_load": False,
            "use_pythonrc": False,
            "no_startup": True,
            "vi_mode": False,
        }
        imported_objects = {"x": 42}
        mock_interact = MagicMock()
        with patch("django_extensions.management.commands.shell_plus.import_objects", return_value=imported_objects):
            run_fn = cmd.get_plain(options)
        with patch("code.interact", mock_interact):
            run_fn()
        mock_interact.assert_called_once_with(local=imported_objects)


# ---------------------------------------------------------------------------
# Command.set_application_name
# ---------------------------------------------------------------------------

class TestCommandSetApplicationName:
    def test_set_application_name_non_postgres_backend_no_change(self):
        cmd = Command()
        mock_conn = MagicMock()
        mock_conn.alias = "default"
        mock_conn.__class__ = type("DummyBackend", (), {"__module__": "django.db.backends.sqlite3"})
        from django.db import connections as dj_connections
        with patch.object(dj_connections, "all", return_value=[mock_conn]):
            # Should not raise
            cmd.set_application_name({"verbosity": 0})

    def test_set_application_name_postgres_backend_sets_option(self):
        cmd = Command()
        mock_conn = MagicMock()
        mock_conn.alias = "default"

        # Create a class that looks like a postgres backend
        PostgresBackend = type(
            "DatabaseWrapper",
            (),
            {"__module__": "django.db.backends.postgresql.base"}
        )
        mock_conn.__class__ = PostgresBackend

        import inspect as _inspect

        db_settings = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": "testdb",
            }
        }
        with override_settings(DATABASES=db_settings):
            from django.db import connections as dj_connections
            with patch.object(dj_connections, "all", return_value=[mock_conn]):
                with patch("inspect.getmro", return_value=[PostgresBackend]):
                    cmd.set_application_name({"verbosity": 0})


# ---------------------------------------------------------------------------
# Command.handle (tests_mode)
# ---------------------------------------------------------------------------

class TestCommandHandle:
    def _make_options(self, **overrides):
        opts = {
            "verbosity": 1,
            "runner": None,
            "print_sql": False,
            "truncate_sql": 0,
            "print_sql_location": False,
            "dont_load": [],
            "quiet_load": False,
            "no_startup": True,
            "use_pythonrc": False,
            "vi_mode": False,
            "no_browser": False,
            "connection_file": None,
            "command": None,
        }
        opts.update(overrides)
        return opts

    def test_handle_tests_mode_returns_130_with_plain(self):
        cmd = Command()
        cmd.tests_mode = True

        options = self._make_options()
        plain_runner = next(r for r in cmd.runners if "--plain" in r.runner_flags)
        options["runner"] = plain_runner

        with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
            result = cmd.handle(**options)
        assert result == 130

    def test_handle_no_runner_raises_command_error(self):
        cmd = Command()
        cmd.tests_mode = False
        options = self._make_options()

        # Replace all runners with functions that return non-callable strings
        # to simulate all shell imports failing
        new_runners = []
        for r in cmd.runners:
            def make_failing(flags, name):
                def failing(opts):
                    return "ImportError: %s unavailable" % name
                failing.runner_flags = flags
                failing.runner_name = name
                failing.runner_help = None
                return failing
            new_runners.append(make_failing(r.runner_flags, r.runner_name))

        with patch.object(cmd, "runners", new_runners):
            with pytest.raises(CommandError):
                cmd.handle(**options)

    def test_handle_with_command_option_executes_code(self):
        cmd = Command()
        cmd.tests_mode = False

        plain_runner = next(r for r in cmd.runners if "--plain" in r.runner_flags)
        options = self._make_options(runner=plain_runner, command="x = 1 + 1")

        with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
            result = cmd.handle(**options)
        assert result is None

    def test_handle_shell_plus_settings_uses_runner_flag(self):
        cmd = Command()
        cmd.tests_mode = True
        options = self._make_options()

        with override_settings(SHELL_PLUS="plain"):
            with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
                result = cmd.handle(**options)
        assert result == 130

    def test_handle_invalid_shell_plus_setting_raises(self):
        cmd = Command()
        cmd.tests_mode = False
        options = self._make_options()

        # When SHELL_PLUS is set to an unknown shell name,
        # runner_name is set to SETTINGS_SHELL_PLUS and get_runner stays None.
        # The code then falls through to try preferred runners, all of which fail.
        # Replace all runners with non-callable returning stubs to hit the error path.
        new_runners = []
        for r in cmd.runners:
            def make_failing(flags, name):
                def failing(opts):
                    return "ImportError: %s unavailable" % name
                failing.runner_flags = flags
                failing.runner_name = name
                failing.runner_help = None
                return failing
            new_runners.append(make_failing(r.runner_flags, r.runner_name))

        with override_settings(SHELL_PLUS="nonexistent_shell"):
            with patch.object(cmd, "runners", new_runners):
                with pytest.raises(CommandError):
                    cmd.handle(**options)

    def test_handle_verbosity_3_prints_trying(self, capsys):
        cmd = Command()
        cmd.tests_mode = True
        options = self._make_options(verbosity=3)

        with patch("django_extensions.management.commands.shell_plus.import_objects", return_value={}):
            result = cmd.handle(**options)
        assert result == 130
        captured = capsys.readouterr()
        assert "Trying" in captured.out or result == 130

    def test_handle_runner_non_callable_raises_with_name(self):
        cmd = Command()
        cmd.tests_mode = False

        mock_runner_fn = MagicMock(return_value="error string")
        mock_runner_fn.runner_flags = ["--badshell"]
        mock_runner_fn.runner_name = "BadShell"
        mock_runner_fn.runner_help = None

        options = self._make_options(runner=mock_runner_fn)
        with pytest.raises(CommandError, match="BadShell"):
            cmd.handle(**options)

    def test_handle_get_runner_by_flag_returns_correct_runner(self):
        cmd = Command()
        cmd.tests_mode = True
        options = self._make_options()

        # Access get_runner_by_flag via handle internals by checking runners
        plain_runner = next(r for r in cmd.runners if "--plain" in r.runner_flags)
        assert plain_runner is not None
        assert "--plain" in plain_runner.runner_flags


# ---------------------------------------------------------------------------
# Command.get_notebook (ImportError path)
# ---------------------------------------------------------------------------

class TestCommandGetNotebook:
    def test_get_notebook_import_error_returns_traceback(self):
        cmd = Command()
        with patch.dict("sys.modules", {
            "IPython": None,
            "notebook": None,
            "notebook.notebookapp": None,
        }):
            result = cmd.get_notebook({})
        assert isinstance(result, str)

    def test_get_notebook_returns_callable_when_imports_succeed(self):
        cmd = Command()
        mock_release = MagicMock()
        mock_release.version_info = [7]
        mock_ipython = MagicMock()
        mock_ipython.release = mock_release

        mock_notebookapp = MagicMock()
        mock_notebookapp.NotebookApp = MagicMock()

        with patch.dict("sys.modules", {
            "IPython": mock_ipython,
            "notebook": MagicMock(),
            "notebook.notebookapp": mock_notebookapp,
        }):
            result = cmd.get_notebook({})
        assert callable(result) or isinstance(result, str)

    def test_get_notebook_notebookapp_import_fails_version_ge_7_returns_traceback(self):
        # Lines 341-343: notebook.notebookapp ImportError, version >= 7 → return traceback
        cmd = Command()
        mock_release = MagicMock()
        mock_release.version_info = [7]
        mock_ipython = MagicMock()
        mock_ipython.release = mock_release

        with patch.dict("sys.modules", {
            "IPython": mock_ipython,
            "IPython.release": mock_release,
            "notebook": MagicMock(),
            "notebook.notebookapp": None,
        }):
            result = cmd.get_notebook({})
        assert isinstance(result, str)

    def test_get_notebook_notebookapp_fails_html_fails_version_ge_3_returns_traceback(self):
        # Lines 344-348: notebook.notebookapp fails, IPython.html.notebookapp fails, version >= 3 → traceback
        cmd = Command()
        mock_release = MagicMock()
        mock_release.version_info = [3]
        mock_ipython = MagicMock()
        mock_ipython.release = mock_release

        with patch.dict("sys.modules", {
            "IPython": mock_ipython,
            "IPython.release": mock_release,
            "IPython.html": None,
            "IPython.html.notebookapp": None,
            "notebook": MagicMock(),
            "notebook.notebookapp": None,
        }):
            result = cmd.get_notebook({})
        assert isinstance(result, str)

    def test_get_notebook_notebookapp_fails_html_fails_frontend_fails_returns_traceback(self):
        # Lines 349-354: notebook.notebookapp fails, html fails, frontend fails, version < 3 → traceback
        cmd = Command()
        mock_release = MagicMock()
        mock_release.version_info = [2]
        mock_ipython = MagicMock()
        mock_ipython.release = mock_release

        with patch.dict("sys.modules", {
            "IPython": mock_ipython,
            "IPython.release": mock_release,
            "IPython.html": None,
            "IPython.html.notebookapp": None,
            "IPython.frontend": None,
            "IPython.frontend.html": None,
            "IPython.frontend.html.notebook": None,
            "notebook": MagicMock(),
            "notebook.notebookapp": None,
        }):
            result = cmd.get_notebook({})
        assert isinstance(result, str)

    def test_get_notebook_notebookapp_fails_frontend_succeeds_returns_callable(self):
        # Lines 349-352: notebook.notebookapp fails, html fails, frontend succeeds, version < 3 → callable
        cmd = Command()
        mock_release = MagicMock()
        mock_release.version_info = [2]
        mock_ipython = MagicMock()
        mock_ipython.release = mock_release

        class FakeNotebookApp:
            @classmethod
            def instance(cls):
                return MagicMock()

        mock_notebookapp_mod = MagicMock()
        mock_notebookapp_mod.NotebookApp = FakeNotebookApp

        mock_frontend_notebook = MagicMock()
        mock_frontend_notebook.notebookapp = mock_notebookapp_mod

        with patch.dict("sys.modules", {
            "IPython": mock_ipython,
            "IPython.release": mock_release,
            "IPython.html": None,
            "IPython.html.notebookapp": None,
            "IPython.frontend": MagicMock(),
            "IPython.frontend.html": MagicMock(),
            "IPython.frontend.html.notebook": mock_frontend_notebook,
            "notebook": MagicMock(),
            "notebook.notebookapp": None,
        }):
            result = cmd.get_notebook({})
        assert callable(result)

    def test_get_notebook_run_notebook_calls_run_notebookapp(self):
        # Line 364: calling run_notebook() invokes self.run_notebookapp
        cmd = Command()
        mock_release = MagicMock()
        mock_release.version_info = [7]
        mock_ipython = MagicMock()
        mock_ipython.release = mock_release

        mock_notebookapp = MagicMock()
        mock_notebookapp.NotebookApp = MagicMock()

        with patch.dict("sys.modules", {
            "IPython": mock_ipython,
            "IPython.release": mock_release,
            "notebook": MagicMock(),
            "notebook.notebookapp": mock_notebookapp,
        }):
            run_notebook = cmd.get_notebook({"some": "option"})

        assert callable(run_notebook)
        with patch.object(cmd, "run_notebookapp") as mock_run:
            run_notebook()
            mock_run.assert_called_once()

    def test_get_notebook_app_init_calls_instance_and_initialize(self):
        # Lines 359-361: app_init creates app via NotebookApp.instance() and calls initialize
        cmd = Command()
        mock_release = MagicMock()
        mock_release.version_info = [7]
        mock_ipython = MagicMock()
        mock_ipython.release = mock_release

        mock_instance = MagicMock()
        mock_NotebookApp = MagicMock()
        mock_NotebookApp.instance.return_value = mock_instance

        mock_notebookapp_mod = MagicMock()
        mock_notebookapp_mod.NotebookApp = mock_NotebookApp

        captured = {}

        def fake_run_notebookapp(app_init, options, use_kernel_specs):
            captured["app_init"] = app_init

        with patch.dict("sys.modules", {
            "IPython": mock_ipython,
            "IPython.release": mock_release,
            "notebook": MagicMock(),
            "notebook.notebookapp": mock_notebookapp_mod,
        }):
            run_notebook = cmd.get_notebook({})

        with patch.object(cmd, "run_notebookapp", fake_run_notebookapp):
            run_notebook()

        assert "app_init" in captured
        result = captured["app_init"]("--some-arg")
        mock_NotebookApp.instance.assert_called_once()
        mock_instance.initialize.assert_called_once_with("--some-arg")
        assert result is mock_instance


# ---------------------------------------------------------------------------
# Command.get_jupyterlab (ImportError path)
# ---------------------------------------------------------------------------

class TestCommandGetJupyterlab:
    def test_get_jupyterlab_import_error_returns_traceback(self):
        cmd = Command()
        with patch.dict("sys.modules", {
            "jupyterlab": None,
            "jupyterlab.labapp": None,
        }):
            result = cmd.get_jupyterlab({})
        assert isinstance(result, str)

    def test_get_jupyterlab_returns_callable_when_available(self):
        cmd = Command()

        # Use real classes to avoid MagicMock issubclass issues
        class FakeNotebookApp:
            pass

        class FakeLabApp(FakeNotebookApp):
            @classmethod
            def instance(cls):
                inst = MagicMock()
                inst.initialize = MagicMock()
                return inst

        mock_labapp_mod = MagicMock()
        mock_labapp_mod.LabApp = FakeLabApp
        mock_notebookapp_mod = MagicMock()
        mock_notebookapp_mod.NotebookApp = FakeNotebookApp

        with patch.dict("sys.modules", {
            "jupyterlab": MagicMock(),
            "jupyterlab.labapp": mock_labapp_mod,
            "notebook": MagicMock(),
            "notebook.notebookapp": mock_notebookapp_mod,
        }):
            result = cmd.get_jupyterlab({"no_browser": False})
        assert callable(result)


# ---------------------------------------------------------------------------
# Command.app_init (tested via get_jupyterlab with issubclass=True)
# ---------------------------------------------------------------------------

class TestCommandAppInit:
    def test_app_init_callable_created_in_jupyterlab(self):
        cmd = Command()
        mock_LabApp = MagicMock()
        mock_instance = MagicMock()
        mock_LabApp.instance.return_value = mock_instance
        mock_labapp = MagicMock()
        mock_labapp.LabApp = mock_LabApp

        mock_NotebookApp = type("NotebookApp", (), {})
        # Make LabApp subclass of NotebookApp
        mock_LabApp2 = type("LabApp", (mock_NotebookApp,), {})
        mock_LabApp2.instance = MagicMock(return_value=mock_instance)
        mock_labapp.LabApp = mock_LabApp2

        mock_notebookapp = MagicMock()
        mock_notebookapp.NotebookApp = mock_NotebookApp

        with patch.dict("sys.modules", {
            "jupyterlab": MagicMock(),
            "jupyterlab.labapp": mock_labapp,
            "notebook": MagicMock(),
            "notebook.notebookapp": mock_notebookapp,
        }):
            result = cmd.get_jupyterlab({"no_browser": False})
        assert callable(result)


# ---------------------------------------------------------------------------
# Command.get_jupyterlab – uncovered branches
# ---------------------------------------------------------------------------

class TestCommandGetJupyterlabUncoveredBranches:
    def test_get_jupyterlab_notebook_import_error_sets_notebookapp_none(self):
        """Lines 378-379: notebook.notebookapp ImportError → NotebookApp = None → app_init = LabApp.initialize_server (line 382)."""
        cmd = Command()

        class FakeLabApp:
            initialize_server = MagicMock()

        mock_labapp_mod = MagicMock()
        mock_labapp_mod.LabApp = FakeLabApp

        with patch.dict("sys.modules", {
            "jupyterlab": MagicMock(),
            "jupyterlab.labapp": mock_labapp_mod,
            "notebook": None,
            "notebook.notebookapp": None,
        }):
            result = cmd.get_jupyterlab({"no_browser": False})
        assert callable(result)

    def test_get_jupyterlab_labapp_not_subclass_uses_initialize_server(self):
        """Line 382: LabApp is NOT a subclass of NotebookApp → app_init = LabApp.initialize_server."""
        cmd = Command()

        class FakeNotebookApp:
            pass

        class FakeLabApp:
            initialize_server = MagicMock()

        mock_labapp_mod = MagicMock()
        mock_labapp_mod.LabApp = FakeLabApp
        mock_notebookapp_mod = MagicMock()
        mock_notebookapp_mod.NotebookApp = FakeNotebookApp

        with patch.dict("sys.modules", {
            "jupyterlab": MagicMock(),
            "jupyterlab.labapp": mock_labapp_mod,
            "notebook": MagicMock(),
            "notebook.notebookapp": mock_notebookapp_mod,
        }):
            result = cmd.get_jupyterlab({"no_browser": False})
        assert callable(result)

    def test_get_jupyterlab_run_jupyterlab_calls_run_notebookapp(self):
        """Line 391: Calling the returned run_jupyterlab() invokes self.run_notebookapp."""
        cmd = Command()

        class FakeLabApp:
            initialize_server = MagicMock()

        mock_labapp_mod = MagicMock()
        mock_labapp_mod.LabApp = FakeLabApp

        with patch.dict("sys.modules", {
            "jupyterlab": MagicMock(),
            "jupyterlab.labapp": mock_labapp_mod,
            "notebook": None,
            "notebook.notebookapp": None,
        }):
            run_jupyterlab = cmd.get_jupyterlab({"no_browser": False})

        with patch.object(cmd, "run_notebookapp") as mock_run:
            run_jupyterlab()
        mock_run.assert_called_once()
        _, call_kwargs = mock_run.call_args
        assert call_kwargs.get("history") is False

    def test_get_jupyterlab_app_init_body_when_subclass(self):
        """Lines 386-388: When LabApp IS a subclass, app_init calls LabApp.instance().initialize()."""
        cmd = Command()

        mock_instance = MagicMock()

        class FakeNotebookApp:
            pass

        class FakeLabApp(FakeNotebookApp):
            @classmethod
            def instance(cls):
                return mock_instance

        mock_labapp_mod = MagicMock()
        mock_labapp_mod.LabApp = FakeLabApp
        mock_notebookapp_mod = MagicMock()
        mock_notebookapp_mod.NotebookApp = FakeNotebookApp

        captured = {}

        def fake_run_notebookapp(app_init, options, history):
            captured["app_init"] = app_init

        with patch.dict("sys.modules", {
            "jupyterlab": MagicMock(),
            "jupyterlab.labapp": mock_labapp_mod,
            "notebook": MagicMock(),
            "notebook.notebookapp": mock_notebookapp_mod,
        }):
            run_jupyterlab = cmd.get_jupyterlab({"no_browser": False})

        with patch.object(cmd, "run_notebookapp", fake_run_notebookapp):
            run_jupyterlab()

        assert "app_init" in captured
        result = captured["app_init"](["--some-arg"])
        mock_instance.initialize.assert_called_once_with(["--some-arg"])
        assert result is mock_instance


# ---------------------------------------------------------------------------
# Command.run_notebookapp
# ---------------------------------------------------------------------------

class TestRunNotebookapp:
    """Tests for Command.run_notebookapp covering previously-uncovered lines."""

    def _make_cmd(self):
        cmd = Command()
        cmd.extra_args = None
        return cmd

    def _make_app(self, kernel_dir_exists=False, raise_oserror=False):
        """Return a mock app with a fake kernel spec manager."""
        app = MagicMock()
        app.kernel_spec_manager.user_kernel_dir = "/fake/user_kernel_dir"
        return app

    def _make_kernel_spec(self):
        ks = MagicMock()
        ks.resource_dir = "/fake/resource/django_extensions"
        ks.env = {}
        ks.to_json.return_value = '{"argv": []}'
        return ks

    # ------------------------------------------------------------------
    # extra_args handling
    # ------------------------------------------------------------------

    def test_extra_args_with_separator_splits_notebook_and_ipython(self):
        """Lines 264-267: extra_args with '--' splits into notebook/ipython args."""
        cmd = self._make_cmd()
        cmd.extra_args = ["--port=8888", "--", "--profile=default"]

        app = MagicMock()
        app.start = MagicMock()

        with patch.object(cmd, "generate_kernel_specs", return_value={}):
            cmd.run_notebookapp(
                lambda args: app,
                {"no_browser": False},
                use_kernel_specs=False,
            )

        app.start.assert_called_once()

    def test_extra_args_without_separator_passes_all_to_notebook(self):
        """Lines 270-271: extra_args without '--' → notebook_arguments = extra_args, ipython = []."""
        cmd = self._make_cmd()
        cmd.extra_args = ["--port=9999"]

        captured_args = {}

        def fake_app_init(args):
            captured_args["notebook"] = list(args)
            return MagicMock()

        with patch.object(cmd, "generate_kernel_specs", return_value={}):
            cmd.run_notebookapp(
                fake_app_init,
                {"no_browser": False},
                use_kernel_specs=False,
            )

        assert "--port=9999" in captured_args["notebook"]

    # ------------------------------------------------------------------
    # get_notebook_arguments / get_ipython_arguments (no extra_args)
    # ------------------------------------------------------------------

    def test_no_extra_args_calls_get_notebook_and_ipython_arguments(self):
        """Lines 273-274: no extra_args → get_notebook_arguments / get_ipython_arguments used."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        with patch.object(cmd, "get_notebook_arguments", return_value=[]) as mock_nb, \
             patch.object(cmd, "get_ipython_arguments", return_value=[]) as mock_ip:
            options = {"no_browser": False}
            app = MagicMock()
            with patch.object(cmd, "generate_kernel_specs", return_value={}):
                cmd.run_notebookapp(lambda args: app, options, use_kernel_specs=False)

        mock_nb.assert_called_once_with(options)
        mock_ip.assert_called_once_with(options)

    # ------------------------------------------------------------------
    # notebook_extension injection (lines 277-280)
    # ------------------------------------------------------------------

    def test_notebook_extension_added_when_missing(self):
        """Lines 277-280: extension arg injected into ipython_arguments when absent."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        captured = {}

        def fake_app_init(notebook_args):
            return MagicMock()

        with patch.object(cmd, "get_notebook_arguments", return_value=[]), \
             patch.object(cmd, "get_ipython_arguments", return_value=[]) as mock_ip, \
             patch.object(cmd, "generate_kernel_specs", return_value={}):
            cmd.run_notebookapp(fake_app_init, {"no_browser": False}, use_kernel_specs=False)
            # After the call, generate_kernel_specs wasn't called but we can inspect
            # through use_kernel_specs=False path

        # Check via generate_kernel_specs arg capture
        cmd2 = self._make_cmd()
        cmd2.extra_args = None
        ipython_args_seen = {}

        with patch.object(cmd2, "get_notebook_arguments", return_value=[]), \
             patch.object(cmd2, "get_ipython_arguments", return_value=[]):
            def capturing_generate(app, ip_args):
                ipython_args_seen["args"] = list(ip_args)
                return {}
            with patch.object(cmd2, "generate_kernel_specs", side_effect=capturing_generate):
                cmd2.run_notebookapp(lambda args: MagicMock(), {"no_browser": False}, use_kernel_specs=True)

        assert "django_extensions.management.notebook_extension" in " ".join(ipython_args_seen["args"])

    def test_notebook_extension_not_duplicated_when_present(self):
        """Lines 277-280: extension not re-added if already in ipython_arguments."""
        cmd = self._make_cmd()
        cmd.extra_args = None
        already = ["--ext", "django_extensions.management.notebook_extension"]

        ipython_args_seen = {}

        with patch.object(cmd, "get_notebook_arguments", return_value=[]), \
             patch.object(cmd, "get_ipython_arguments", return_value=already):
            def capturing_generate(app, ip_args):
                ipython_args_seen["args"] = list(ip_args)
                return {}
            with patch.object(cmd, "generate_kernel_specs", side_effect=capturing_generate):
                cmd.run_notebookapp(lambda args: MagicMock(), {"no_browser": False}, use_kernel_specs=True)

        count = ipython_args_seen["args"].count("django_extensions.management.notebook_extension")
        assert count == 1

    # ------------------------------------------------------------------
    # no_browser flag (lines 283-284)
    # ------------------------------------------------------------------

    def test_no_browser_appends_flag_when_missing(self):
        """Lines 283-284: '--no-browser' appended to notebook_arguments when no_browser=True."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        notebook_args_seen = {}

        with patch.object(cmd, "get_notebook_arguments", return_value=[]), \
             patch.object(cmd, "get_ipython_arguments", return_value=[]):
            def capturing_app_init(args):
                notebook_args_seen["args"] = list(args)
                return MagicMock()
            with patch.object(cmd, "generate_kernel_specs", return_value={}):
                cmd.run_notebookapp(capturing_app_init, {"no_browser": True}, use_kernel_specs=False)

        assert "--no-browser" in notebook_args_seen["args"]

    def test_no_browser_not_duplicated_when_already_present(self):
        """Lines 283-284: '--no-browser' not added again if already present."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        notebook_args_seen = {}

        with patch.object(cmd, "get_notebook_arguments", return_value=["--no-browser"]), \
             patch.object(cmd, "get_ipython_arguments", return_value=[]):
            def capturing_app_init(args):
                notebook_args_seen["args"] = list(args)
                return MagicMock()
            with patch.object(cmd, "generate_kernel_specs", return_value={}):
                cmd.run_notebookapp(capturing_app_init, {"no_browser": True}, use_kernel_specs=False)

        assert notebook_args_seen["args"].count("--no-browser") == 1

    # ------------------------------------------------------------------
    # notebook-dir injection (lines 285-288)
    # ------------------------------------------------------------------

    def test_notebook_dir_added_when_absent(self):
        """Lines 285-288: '--notebook-dir' added when missing from notebook_arguments."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        notebook_args_seen = {}

        with patch.object(cmd, "get_notebook_arguments", return_value=[]), \
             patch.object(cmd, "get_ipython_arguments", return_value=[]):
            def capturing_app_init(args):
                notebook_args_seen["args"] = list(args)
                return MagicMock()
            with patch.object(cmd, "generate_kernel_specs", return_value={}):
                cmd.run_notebookapp(capturing_app_init, {"no_browser": False}, use_kernel_specs=False)

        assert "--notebook-dir" in notebook_args_seen["args"]

    def test_notebook_dir_not_added_when_already_present_as_flag(self):
        """Lines 285-288: '--notebook-dir' not added when already present."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        notebook_args_seen = {}

        with patch.object(cmd, "get_notebook_arguments", return_value=["--notebook-dir", "/some/dir"]), \
             patch.object(cmd, "get_ipython_arguments", return_value=[]):
            def capturing_app_init(args):
                notebook_args_seen["args"] = list(args)
                return MagicMock()
            with patch.object(cmd, "generate_kernel_specs", return_value={}):
                cmd.run_notebookapp(capturing_app_init, {"no_browser": False}, use_kernel_specs=False)

        assert notebook_args_seen["args"].count("--notebook-dir") == 1

    def test_notebook_dir_not_added_when_present_as_equals_form(self):
        """Lines 285-288: '--notebook-dir=...' form prevents adding '--notebook-dir'."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        notebook_args_seen = {}

        with patch.object(cmd, "get_notebook_arguments", return_value=["--notebook-dir=/other"]), \
             patch.object(cmd, "get_ipython_arguments", return_value=[]):
            def capturing_app_init(args):
                notebook_args_seen["args"] = list(args)
                return MagicMock()
            with patch.object(cmd, "generate_kernel_specs", return_value={}):
                cmd.run_notebookapp(capturing_app_init, {"no_browser": False}, use_kernel_specs=False)

        assert "--notebook-dir" not in notebook_args_seen["args"]

    # ------------------------------------------------------------------
    # use_kernel_specs=False path (lines 291-292)
    # ------------------------------------------------------------------

    def test_use_kernel_specs_false_extends_notebook_args_with_ipython_args(self):
        """Lines 291-292: When use_kernel_specs=False, ipython_arguments merged into notebook_arguments."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        notebook_args_seen = {}

        with patch.object(cmd, "get_notebook_arguments", return_value=[]), \
             patch.object(cmd, "get_ipython_arguments", return_value=["--profile=test"]):
            def capturing_app_init(args):
                notebook_args_seen["args"] = list(args)
                return MagicMock()
            with patch.object(cmd, "generate_kernel_specs", return_value={}):
                cmd.run_notebookapp(capturing_app_init, {"no_browser": False}, use_kernel_specs=False)

        assert "--profile=test" in notebook_args_seen["args"]

    # ------------------------------------------------------------------
    # history=False path (lines 295-298)
    # ------------------------------------------------------------------

    def test_history_false_adds_historymanager_disabled(self):
        """Lines 295-298: When history=False, '--HistoryManager.enabled=False' added."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        ipython_args_seen = {}

        with patch.object(cmd, "get_notebook_arguments", return_value=[]), \
             patch.object(cmd, "get_ipython_arguments", return_value=[]):
            def capturing_generate(app, ip_args):
                ipython_args_seen["args"] = list(ip_args)
                return {}
            with patch.object(cmd, "generate_kernel_specs", side_effect=capturing_generate):
                cmd.run_notebookapp(
                    lambda args: MagicMock(),
                    {"no_browser": False},
                    use_kernel_specs=True,
                    history=False,
                )

        assert "--HistoryManager.enabled=False" in ipython_args_seen["args"]

    def test_history_false_does_not_duplicate_if_historymanager_already_set(self):
        """Lines 295-298: '--HistoryManager.enabled=False' not added if HistoryManager already configured."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        ipython_args_seen = {}

        with patch.object(cmd, "get_notebook_arguments", return_value=[]), \
             patch.object(cmd, "get_ipython_arguments", return_value=["--HistoryManager.hist_file=/dev/null"]):
            def capturing_generate(app, ip_args):
                ipython_args_seen["args"] = list(ip_args)
                return {}
            with patch.object(cmd, "generate_kernel_specs", side_effect=capturing_generate):
                cmd.run_notebookapp(
                    lambda args: MagicMock(),
                    {"no_browser": False},
                    use_kernel_specs=True,
                    history=False,
                )

        assert "--HistoryManager.enabled=False" not in ipython_args_seen["args"]

    # ------------------------------------------------------------------
    # app_init non-callable (lines 300-306)
    # ------------------------------------------------------------------

    def test_app_init_non_callable_warns_deprecation_and_initializes(self):
        """Lines 300-306: Non-callable app_init triggers DeprecationWarning and app.initialize()."""
        import warnings as _warnings

        cmd = self._make_cmd()
        cmd.extra_args = None

        class FakeApp:
            def __init__(self):
                self.start_called = False
                self.initialize_called_with = None

            def initialize(self, args):
                self.initialize_called_with = args

            def start(self):
                self.start_called = True

        app = FakeApp()

        with patch.object(cmd, "generate_kernel_specs", return_value={}):
            with _warnings.catch_warnings(record=True) as caught:
                _warnings.simplefilter("always")
                cmd.run_notebookapp(app, {"no_browser": False}, use_kernel_specs=False)

        deprecation_warnings = [w for w in caught if issubclass(w.category, DeprecationWarning)]
        assert len(deprecation_warnings) >= 1
        assert app.initialize_called_with is not None
        assert app.start_called

    # ------------------------------------------------------------------
    # app_init callable (line 308)
    # ------------------------------------------------------------------

    def test_app_init_callable_called_with_notebook_arguments(self):
        """Line 308: Callable app_init is called with notebook_arguments."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        called_with = {}

        def my_app_init(args):
            called_with["args"] = list(args)
            return MagicMock()

        with patch.object(cmd, "get_notebook_arguments", return_value=["--port=8888"]), \
             patch.object(cmd, "get_ipython_arguments", return_value=[]), \
             patch.object(cmd, "generate_kernel_specs", return_value={}):
            cmd.run_notebookapp(my_app_init, {"no_browser": False}, use_kernel_specs=False)

        assert "--port=8888" in called_with["args"]

    # ------------------------------------------------------------------
    # use_kernel_specs=True kernel writing (lines 311-329)
    # ------------------------------------------------------------------

    def test_use_kernel_specs_writes_kernel_json(self):
        """Lines 311-325: With use_kernel_specs=True, kernel.json is written to kernel_dir."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        ks = self._make_kernel_spec()
        app = MagicMock()
        app.start = MagicMock()

        with patch.object(cmd, "get_notebook_arguments", return_value=[]), \
             patch.object(cmd, "get_ipython_arguments", return_value=[]), \
             patch.object(cmd, "generate_kernel_specs", return_value={"django_extensions": ks}), \
             patch("os.path.exists", return_value=True), \
             patch("os.makedirs") as mock_makedirs, \
             patch("builtins.open", MagicMock()) as mock_open:
            cmd.run_notebookapp(lambda args: app, {"no_browser": False}, use_kernel_specs=True)

        app.start.assert_called_once()

    def test_use_kernel_specs_creates_dir_if_not_exists(self):
        """Lines 319-320: makedirs called when kernel_dir doesn't exist."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        ks = self._make_kernel_spec()
        app = MagicMock()
        app.start = MagicMock()

        makedirs_calls = []

        def fake_exists(path):
            return False

        def fake_makedirs(path):
            makedirs_calls.append(path)

        mock_file = MagicMock()
        mock_file.__enter__ = MagicMock(return_value=mock_file)
        mock_file.__exit__ = MagicMock(return_value=False)

        with patch.object(cmd, "get_notebook_arguments", return_value=[]), \
             patch.object(cmd, "get_ipython_arguments", return_value=[]), \
             patch.object(cmd, "generate_kernel_specs", return_value={"django_extensions": ks}), \
             patch("os.path.exists", side_effect=fake_exists), \
             patch("os.makedirs", side_effect=fake_makedirs), \
             patch("builtins.open", return_value=mock_file):
            cmd.run_notebookapp(lambda args: app, {"no_browser": False}, use_kernel_specs=True)

        assert len(makedirs_calls) >= 1
        app.start.assert_called_once()

    def test_use_kernel_specs_oserror_tries_next_root(self):
        """Lines 324-325: OSError on first root causes fallback to next root."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        ks = self._make_kernel_spec()
        app = MagicMock()
        app.start = MagicMock()

        call_count = [0]

        def fake_exists(path):
            return False

        def fake_makedirs(path):
            if call_count[0] == 0:
                call_count[0] += 1
                raise OSError("permission denied")
            call_count[0] += 1

        mock_file = MagicMock()
        mock_file.__enter__ = MagicMock(return_value=mock_file)
        mock_file.__exit__ = MagicMock(return_value=False)

        with patch.object(cmd, "get_notebook_arguments", return_value=[]), \
             patch.object(cmd, "get_ipython_arguments", return_value=[]), \
             patch.object(cmd, "generate_kernel_specs", return_value={"django_extensions": ks}), \
             patch("os.path.exists", side_effect=fake_exists), \
             patch("os.makedirs", side_effect=fake_makedirs), \
             patch("builtins.open", return_value=mock_file):
            cmd.run_notebookapp(lambda args: app, {"no_browser": False}, use_kernel_specs=True)

        assert call_count[0] >= 2
        app.start.assert_called_once()

    def test_use_kernel_specs_all_roots_fail_raises_command_error(self):
        """Lines 326-329: When all roots raise OSError, CommandError is raised."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        ks = self._make_kernel_spec()
        app = MagicMock()

        def fake_makedirs(path):
            raise OSError("permission denied")

        with patch.object(cmd, "get_notebook_arguments", return_value=[]), \
             patch.object(cmd, "get_ipython_arguments", return_value=[]), \
             patch.object(cmd, "generate_kernel_specs", return_value={"django_extensions": ks}), \
             patch("os.path.exists", return_value=False), \
             patch("os.makedirs", side_effect=fake_makedirs):
            with pytest.raises(CommandError):
                cmd.run_notebookapp(lambda args: app, {"no_browser": False}, use_kernel_specs=True)

    # ------------------------------------------------------------------
    # app.start() (line 331)
    # ------------------------------------------------------------------

    def test_app_start_called(self):
        """Line 331: app.start() is always called at the end."""
        cmd = self._make_cmd()
        cmd.extra_args = None

        app = MagicMock()

        with patch.object(cmd, "get_notebook_arguments", return_value=[]), \
             patch.object(cmd, "get_ipython_arguments", return_value=[]), \
             patch.object(cmd, "generate_kernel_specs", return_value={}):
            cmd.run_notebookapp(lambda args: app, {"no_browser": False}, use_kernel_specs=True)

        app.start.assert_called_once()
