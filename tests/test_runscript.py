import os
import sys
import inspect
import pytest
import importlib
from argparse import ArgumentTypeError
from unittest.mock import patch, MagicMock

from django.conf import settings
from django.core.management import CommandError
from django.test import override_settings

from django_extensions.management.commands.runscript import (
    check_is_directory,
    BadCustomDirectoryException,
    Command,
    DirPolicyChoices,
)

_real_import_module = importlib.import_module


class TestCheckIsDirectory:
    def test_raises_for_none(self):
        with pytest.raises(ArgumentTypeError):
            check_is_directory(None)

    def test_raises_for_nonexistent_path(self):
        with pytest.raises(ArgumentTypeError):
            check_is_directory("/nonexistent/path/that/does/not/exist/__xyz__")

    def test_raises_for_file_path(self, tmp_path):
        f = tmp_path / "afile.txt"
        f.write_text("data")
        with pytest.raises(ArgumentTypeError):
            check_is_directory(str(f))

    def test_returns_valid_directory(self, tmp_path):
        result = check_is_directory(str(tmp_path))
        assert result == str(tmp_path)

    def test_error_message_contains_value(self, tmp_path):
        fake = str(tmp_path / "nonexistent")
        with pytest.raises(ArgumentTypeError, match="is not a directory"):
            check_is_directory(fake)


class TestBadCustomDirectoryException:
    def test_init_stores_message(self):
        exc = BadCustomDirectoryException("Something failed. ")
        assert "Something failed." in exc.message
        assert "RUNSCRIPT_CHDIR" in exc.message

    def test_init_mentions_dir_policy(self):
        exc = BadCustomDirectoryException("X. ")
        assert "dir-policy" in exc.message or "--dir" in exc.message

    def test_str_returns_message(self):
        exc = BadCustomDirectoryException("Error. ")
        assert str(exc) == exc.message

    def test_is_exception(self):
        exc = BadCustomDirectoryException("msg. ")
        assert isinstance(exc, Exception)


class TestCommandInit:
    def test_init_sets_current_directory(self):
        cmd = Command()
        assert cmd.current_directory == os.getcwd()

    def test_init_sets_last_exit_code_zero(self):
        cmd = Command()
        assert cmd.last_exit_code == 0


class TestCommandAddArguments:
    def _parse(self, cmd, extra_args=None):
        parser = cmd.create_parser("manage.py", "runscript")
        args = extra_args or []
        return vars(parser.parse_args(args))

    def test_script_argument(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript"])
        assert options["script"] == ["myscript"]

    def test_multiple_scripts(self):
        cmd = Command()
        options = self._parse(cmd, ["script1", "script2"])
        assert options["script"] == ["script1", "script2"]

    def test_fixtures_default_false(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript"])
        assert options["infixtures"] is False

    def test_fixtures_flag(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript", "--fixtures"])
        assert options["infixtures"] is True

    def test_noscripts_default_false(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript"])
        assert options["noscripts"] is False

    def test_noscripts_flag(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript", "--noscripts"])
        assert options["noscripts"] is True

    def test_silent_default_false(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript"])
        assert options["silent"] is False

    def test_silent_flag(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript", "--silent"])
        assert options["silent"] is True

    def test_continue_on_error_default_false(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript"])
        assert options["continue_on_error"] is False

    def test_continue_on_error_flag(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript", "--continue-on-error"])
        assert options["continue_on_error"] is True

    def test_no_traceback_default_false(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript"])
        assert options["no_traceback"] is False

    def test_no_traceback_flag(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript", "--no-traceback"])
        assert options["no_traceback"] is True

    def test_script_args_default_none(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript"])
        assert options["script_args"] is None

    def test_script_args_values(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript", "--script-args", "a", "b"])
        assert options["script_args"] == ["a", "b"]

    def test_dir_policy_default_none(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript"])
        assert options["dir_policy"] is None

    def test_dir_policy_none_choice(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript", "--dir-policy", "none"])
        assert options["dir_policy"] == DirPolicyChoices.NONE

    def test_dir_policy_each_choice(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript", "--dir-policy", "each"])
        assert options["dir_policy"] == DirPolicyChoices.EACH

    def test_dir_policy_root_choice(self):
        cmd = Command()
        options = self._parse(cmd, ["myscript", "--dir-policy", "root"])
        assert options["dir_policy"] == DirPolicyChoices.ROOT


def _make_handle_options(**kwargs):
    defaults = {
        "script": ["myscript"],
        "infixtures": False,
        "noscripts": False,
        "silent": False,
        "continue_on_error": False,
        "no_traceback": False,
        "traceback": False,
        "script_args": None,
        "dir_policy": None,
        "chdir": None,
        "verbosity": 1,
        "email_notifications": False,
    }
    defaults.update(kwargs)
    return defaults


def _make_mock_module(name="scripts.myscript", run_return=None):
    mock_mod = MagicMock()
    mock_mod.__name__ = name
    mock_mod.run.return_value = run_return
    return mock_mod


def _make_fake_import(parent, mod_name, mock_mod):
    """Build a fake importlib.import_module that serves parent and mod_name, falls back to real import."""
    def fake_import(name, *args, **kwargs):
        if name == parent:
            return MagicMock()
        elif name == mod_name:
            return mock_mod
        return _real_import_module(name, *args, **kwargs)
    return fake_import


class TestCommandHandleNoSubdirs:
    def test_no_subdirs_when_noscripts_and_no_fixtures(self, capsys):
        cmd = Command()
        options = _make_handle_options(noscripts=True, infixtures=False)
        cmd.handle(**options)
        captured = capsys.readouterr()
        assert "No subdirs" in captured.out

    def test_no_subdirs_returns_early(self):
        cmd = Command()
        options = _make_handle_options(noscripts=True, infixtures=False)
        result = cmd.handle(**options)
        assert result is None


class TestCommandHandleScriptNotFound:
    def test_script_not_found_prints_error(self, capsys):
        cmd = Command()
        with patch("django.apps.apps.get_app_configs", return_value=[]):
            options = _make_handle_options(
                script=["no_such_script_xyz"], verbosity=1
            )
            with pytest.raises(CommandError):
                cmd.handle(**options)
        captured = capsys.readouterr()
        assert "No (valid) module" in captured.out

    def test_script_not_found_sets_exit_code(self):
        cmd = Command()
        with patch("django.apps.apps.get_app_configs", return_value=[]):
            options = _make_handle_options(script=["no_such_script_xyz"], verbosity=0)
            with pytest.raises(CommandError):
                cmd.handle(**options)
        assert cmd.last_exit_code == 1

    def test_script_not_found_silent_no_output(self, capsys):
        cmd = Command()
        cmd.running_tests = True
        with patch("django.apps.apps.get_app_configs", return_value=[]):
            options = _make_handle_options(
                script=["no_such_script_xyz"], silent=True, verbosity=1
            )
            cmd.handle(**options)
        captured = capsys.readouterr()
        assert "No (valid) module" not in captured.out

    def test_script_not_found_low_verbosity_hint(self, capsys):
        cmd = Command()
        with patch("django.apps.apps.get_app_configs", return_value=[]):
            options = _make_handle_options(
                script=["no_such_script_xyz"], verbosity=0
            )
            with pytest.raises(CommandError):
                cmd.handle(**options)
        captured = capsys.readouterr()
        assert "verbosity" in captured.out or "-v" in captured.out

    def test_script_not_found_raises_command_error(self):
        cmd = Command()
        with patch("django.apps.apps.get_app_configs", return_value=[]):
            options = _make_handle_options(
                script=["no_such_script_xyz"],
                verbosity=0,
            )
            with pytest.raises(CommandError):
                cmd.handle(**options)


class TestCommandHandleRunScript:
    def _run_with_mock_module(self, cmd, mock_mod, **handle_kwargs):
        """Helper: run handle with a mocked importlib so mock_mod is found."""
        mod_name = mock_mod.__name__
        parent, _ = mod_name.rsplit(".", 1)
        fake_import = _make_fake_import(parent, mod_name, mock_mod)

        with patch("django.apps.apps.get_app_configs", return_value=[]):
            with patch("importlib.import_module", side_effect=fake_import):
                with patch("os.chdir"):
                    options = _make_handle_options(
                        script=[mod_name],
                        noscripts=True,
                        infixtures=True,
                        **handle_kwargs,
                    )
                    cmd.handle(**options)

    def test_run_is_called_on_found_module(self):
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript")
        self._run_with_mock_module(cmd, mock_mod, verbosity=0)
        mock_mod.run.assert_called_once()

    def test_script_args_passed_to_run(self):
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript")
        self._run_with_mock_module(
            cmd, mock_mod, script_args=["arg1", "arg2"], verbosity=0
        )
        mock_mod.run.assert_called_once_with("arg1", "arg2")

    def test_run_returns_zero_exit_code(self):
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript", run_return=None)
        self._run_with_mock_module(cmd, mock_mod, verbosity=0)
        assert cmd.last_exit_code == 0

    def test_run_returns_nonzero_exit_code(self):
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript", run_return=2)
        with pytest.raises(CommandError):
            self._run_with_mock_module(cmd, mock_mod, continue_on_error=True, verbosity=0)
        assert cmd.last_exit_code == 2

    def test_run_returns_boolean_true_treated_as_failure(self):
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript", run_return=True)
        with pytest.raises(CommandError):
            self._run_with_mock_module(cmd, mock_mod, continue_on_error=True, verbosity=0)
        assert cmd.last_exit_code == 1

    def test_run_returns_boolean_false_treated_as_success(self):
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript", run_return=False)
        self._run_with_mock_module(cmd, mock_mod, verbosity=0)
        assert cmd.last_exit_code == 0

    def test_run_exception_reraises_without_continue_on_error(self):
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript")
        mock_mod.run.side_effect = RuntimeError("oops")
        with pytest.raises(RuntimeError):
            self._run_with_mock_module(cmd, mock_mod, verbosity=0)

    def test_run_exception_with_continue_on_error_raises_command_error(self):
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript")
        mock_mod.run.side_effect = RuntimeError("oops")
        with pytest.raises(CommandError):
            self._run_with_mock_module(cmd, mock_mod, continue_on_error=True, verbosity=0)
        assert cmd.last_exit_code == 1

    def test_run_exception_silent_does_not_raise(self):
        cmd = Command()
        cmd.running_tests = True
        mock_mod = _make_mock_module("pkg.myscript")
        mock_mod.run.side_effect = RuntimeError("oops")
        self._run_with_mock_module(cmd, mock_mod, silent=True, verbosity=0)
        assert cmd.last_exit_code == 1

    def test_run_exception_no_traceback_raises_command_error(self):
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript")
        mock_mod.run.side_effect = RuntimeError("oops")
        with pytest.raises((RuntimeError, CommandError)):
            self._run_with_mock_module(
                cmd, mock_mod, no_traceback=True, verbosity=0
            )

    def test_verbosity_prints_running_script(self, capsys):
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript")
        self._run_with_mock_module(cmd, mock_mod, verbosity=2)
        captured = capsys.readouterr()
        assert "pkg.myscript" in captured.out


class TestCommandHandleSetDirectory:
    def _run_with_chdir_mock(self, cmd, mock_chdir, mock_mod, **handle_kwargs):
        mod_name = mock_mod.__name__
        parent, _ = mod_name.rsplit(".", 1)
        fake_import = _make_fake_import(parent, mod_name, mock_mod)

        with patch("django.apps.apps.get_app_configs", return_value=[]):
            with patch("importlib.import_module", side_effect=fake_import):
                with patch("os.chdir", mock_chdir):
                    options = _make_handle_options(
                        script=[mod_name],
                        noscripts=True,
                        infixtures=True,
                        verbosity=0,
                        **handle_kwargs,
                    )
                    cmd.handle(**options)

    def test_set_directory_with_chdir_option(self, tmp_path):
        cmd = Command()
        mock_chdir = MagicMock()
        mock_mod = _make_mock_module("pkg.myscript")
        self._run_with_chdir_mock(
            cmd, mock_chdir, mock_mod, chdir=str(tmp_path)
        )
        mock_chdir.assert_called()

    def test_set_directory_with_dir_policy_none_uses_cwd(self):
        cmd = Command()
        mock_chdir = MagicMock()
        mock_mod = _make_mock_module("pkg.myscript")
        self._run_with_chdir_mock(
            cmd, mock_chdir, mock_mod, dir_policy=DirPolicyChoices.NONE
        )
        mock_chdir.assert_called_once_with(os.path.abspath(cmd.current_directory))

    @override_settings(BASE_DIR="/tmp/fake_base_dir")
    def test_set_directory_with_dir_policy_root(self, tmp_path):
        cmd = Command()
        mock_chdir = MagicMock()
        mock_mod = _make_mock_module("pkg.myscript")
        self._run_with_chdir_mock(
            cmd, mock_chdir, mock_mod, dir_policy=DirPolicyChoices.ROOT
        )
        mock_chdir.assert_called_once_with(os.path.abspath("/tmp/fake_base_dir"))


class TestFindModulesForScriptAppSubdir:
    """Cover lines 285-288: the inner subdir loop when an app has a matching module."""

    def _fake_import_for_app(self, app_name, script_name, mock_mod):
        subdir = "scripts"
        full = "%s.%s.%s" % (app_name, subdir, script_name)
        parent_pkg = "%s.%s" % (app_name, subdir)

        def fake_import(name, *args, **kwargs):
            if name in (app_name, parent_pkg):
                return MagicMock()
            elif name == full:
                return mock_mod
            return _real_import_module(name, *args, **kwargs)

        return fake_import

    def test_module_found_in_app_subdir_is_run(self):
        """Module found via app subdir lookup (lines 285-288) should be executed."""
        cmd = Command()
        mock_mod = MagicMock()
        mock_mod.__name__ = "myapp.scripts.myscript"
        mock_mod.run.return_value = None

        mock_app = MagicMock()
        mock_app.name = "myapp"

        fake_import = self._fake_import_for_app("myapp", "myscript", mock_mod)

        with patch("django.apps.apps.get_app_configs", return_value=[mock_app]):
            with patch("importlib.import_module", side_effect=fake_import):
                with patch("os.chdir"):
                    options = _make_handle_options(
                        script=["myscript"],
                        noscripts=False,
                        infixtures=False,
                        verbosity=0,
                    )
                    cmd.handle(**options)

        mock_mod.run.assert_called_once()

    def test_module_found_in_app_subdir_appended_to_run_list(self):
        """Module found in app subdir should be collected and run (covering line 288)."""
        cmd = Command()
        mock_mod = MagicMock()
        mock_mod.__name__ = "testapp.scripts.myscript"
        mock_mod.run.return_value = None

        mock_app = MagicMock()
        mock_app.name = "testapp"

        fake_import = self._fake_import_for_app("testapp", "myscript", mock_mod)

        with patch("django.apps.apps.get_app_configs", return_value=[mock_app]):
            with patch("importlib.import_module", side_effect=fake_import):
                with patch("os.chdir"):
                    options = _make_handle_options(
                        script=["myscript"],
                        noscripts=False,
                        infixtures=False,
                        verbosity=0,
                    )
                    cmd.handle(**options)

        assert mock_mod.run.call_count == 1


class TestMyImportUncoveredBranches:
    """Tests targeting uncovered lines 243-265, 272-273 in Command.handle (my_import closure)."""

    def _run_with_import_error(self, cmd, script_dotted, find_spec_kwargs=None, **handle_kwargs):
        """Run handle with ImportError on full module path; parent package import succeeds."""
        parent = script_dotted.rsplit(".", 1)[0]

        def fake_import(name, *args, **kwargs):
            if name == parent:
                return MagicMock()
            elif name == script_dotted:
                raise ImportError("simulated import error for %s" % script_dotted)
            return _real_import_module(name, *args, **kwargs)

        options = _make_handle_options(
            script=[script_dotted],
            noscripts=True,
            infixtures=True,
            **handle_kwargs,
        )
        fskw = find_spec_kwargs if find_spec_kwargs is not None else {"return_value": None}
        with patch("django.apps.apps.get_app_configs", return_value=[]):
            with patch("importlib.import_module", side_effect=fake_import):
                with patch("importlib.util.find_spec", **fskw):
                    cmd.handle(**options)

    def test_import_error_find_spec_none_returns_false(self):
        """Lines 246-247: ImportError + find_spec returns None → my_import returns False."""
        cmd = Command()
        with pytest.raises(CommandError):
            self._run_with_import_error(
                cmd, "fakepkg.myscript",
                find_spec_kwargs={"return_value": None},
                verbosity=0,
            )
        assert cmd.last_exit_code == 1

    @override_settings(BASE_DIR="/tmp/nonexistent_base_xyz_abc")
    def test_import_error_find_spec_raises_file_missing(self):
        """Lines 248-254: find_spec raises Exception, file not found → returns False."""
        cmd = Command()
        with pytest.raises(CommandError):
            self._run_with_import_error(
                cmd, "fakepkg.myscript",
                find_spec_kwargs={"side_effect": Exception("find_spec crashed")},
                verbosity=0,
            )
        assert cmd.last_exit_code == 1

    def test_import_error_silent_returns_false_silently(self):
        """Lines 256-257: find_spec returns non-None, silent=True → returns False silently."""
        cmd = Command()
        cmd.running_tests = True
        self._run_with_import_error(
            cmd, "fakepkg.myscript",
            find_spec_kwargs={"return_value": MagicMock()},
            silent=True,
        )
        assert cmd.last_exit_code == 1

    def test_import_error_show_traceback(self, capsys):
        """Lines 258-259: not silent, show_traceback=True → traceback printed to stderr."""
        cmd = Command()
        with pytest.raises(CommandError):
            self._run_with_import_error(
                cmd, "fakepkg.myscript",
                find_spec_kwargs={"return_value": MagicMock()},
                verbosity=0,
                no_traceback=False,
            )
        captured = capsys.readouterr()
        assert "ImportError" in captured.err or "simulated import error" in captured.err

    def test_import_error_verbose_prints_cannot_import(self, capsys):
        """Lines 260-265: find_spec returns non-None, verbosity > 0, no_traceback → prints error."""
        cmd = Command()
        with pytest.raises(CommandError):
            self._run_with_import_error(
                cmd, "fakepkg.myscript",
                find_spec_kwargs={"return_value": MagicMock()},
                verbosity=1,
                no_traceback=True,
            )
        captured = capsys.readouterr()
        assert "Cannot import module" in captured.out

    def test_module_without_run_not_collected(self):
        """Module imported but has no run() → not collected (my_import returns None)."""
        cmd = Command()
        mock_mod_no_run = MagicMock(spec=["__name__"])
        mock_mod_no_run.__name__ = "fakepkg.noscript"

        def fake_import(name, *args, **kwargs):
            if name == "fakepkg":
                return MagicMock()
            elif name == "fakepkg.noscript":
                return mock_mod_no_run
            return _real_import_module(name, *args, **kwargs)

        with patch("django.apps.apps.get_app_configs", return_value=[]):
            with patch("importlib.import_module", side_effect=fake_import):
                options = _make_handle_options(
                    script=["fakepkg.noscript"],
                    noscripts=True,
                    infixtures=True,
                    verbosity=0,
                )
                with pytest.raises(CommandError):
                    cmd.handle(**options)
        assert cmd.last_exit_code == 1

    def test_module_without_run_verbose_prints_message(self, capsys):
        """Lines 272-273: module imported, no run(), verbosity > 1 → prints 'no run() function found'."""
        cmd = Command()
        mock_mod_no_run = MagicMock(spec=["__name__"])
        mock_mod_no_run.__name__ = "fakepkg.noscript"

        def fake_import(name, *args, **kwargs):
            if name == "fakepkg":
                return MagicMock()
            elif name == "fakepkg.noscript":
                return mock_mod_no_run
            return _real_import_module(name, *args, **kwargs)

        with patch("django.apps.apps.get_app_configs", return_value=[]):
            with patch("importlib.import_module", side_effect=fake_import):
                options = _make_handle_options(
                    script=["fakepkg.noscript"],
                    noscripts=True,
                    infixtures=True,
                    verbosity=2,
                )
                with pytest.raises(CommandError):
                    cmd.handle(**options)
        captured = capsys.readouterr()
        assert "no run() function found" in captured.out


class TestFindModulesForScriptSubdirImport:
    """Cover line 300: the else-branch subdir import when script has no dot."""

    def test_module_found_via_subdir_import_is_run(self):
        """Module found via subdir import (line 300) should be collected and run."""
        cmd = Command()
        mock_mod = MagicMock()
        mock_mod.__name__ = "scripts.myscript"
        mock_mod.run.return_value = None

        def fake_import(name, *args, **kwargs):
            if name == "scripts":
                return MagicMock()
            elif name == "scripts.myscript":
                return mock_mod
            return _real_import_module(name, *args, **kwargs)

        with patch("django.apps.apps.get_app_configs", return_value=[]):
            with patch("importlib.import_module", side_effect=fake_import):
                with patch("os.chdir"):
                    options = _make_handle_options(
                        script=["myscript"],
                        noscripts=False,
                        infixtures=False,
                        verbosity=0,
                    )
                    cmd.handle(**options)

        mock_mod.run.assert_called_once()

    def test_subdir_import_not_used_when_script_has_dot(self):
        """When script contains a dot, the else-branch (line 297-300) is not taken."""
        cmd = Command()
        mock_mod = MagicMock()
        mock_mod.__name__ = "pkg.myscript"
        mock_mod.run.return_value = None

        def fake_import(name, *args, **kwargs):
            if name == "pkg":
                return MagicMock()
            elif name == "pkg.myscript":
                return mock_mod
            return _real_import_module(name, *args, **kwargs)

        with patch("django.apps.apps.get_app_configs", return_value=[]):
            with patch("importlib.import_module", side_effect=fake_import):
                with patch("os.chdir"):
                    options = _make_handle_options(
                        script=["pkg.myscript"],
                        noscripts=False,
                        infixtures=False,
                        verbosity=0,
                    )
                    cmd.handle(**options)

        mock_mod.run.assert_called_once()


class TestRunScriptUncoveredLines:
    """Tests targeting uncovered lines 201, 206, 214, 220 in run_script closure."""

    def _run_with_mock_module(self, cmd, mock_mod, **handle_kwargs):
        mod_name = mock_mod.__name__
        parent, _ = mod_name.rsplit(".", 1)

        def fake_import(name, *args, **kwargs):
            if name == parent:
                return MagicMock()
            elif name == mod_name:
                return mock_mod
            return _real_import_module(name, *args, **kwargs)

        with patch("django.apps.apps.get_app_configs", return_value=[]):
            with patch("importlib.import_module", side_effect=fake_import):
                with patch("os.chdir"):
                    options = _make_handle_options(
                        script=[mod_name],
                        noscripts=True,
                        infixtures=True,
                        **handle_kwargs,
                    )
                    cmd.handle(**options)

    def test_line_206_email_notification_on_success(self):
        """Line 206: send_email_notification called after successful run when email_notifications=True."""
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript", run_return=None)
        cmd.send_email_notification = MagicMock()

        self._run_with_mock_module(cmd, mock_mod, email_notifications=True, verbosity=0)

        cmd.send_email_notification.assert_called_once_with(notification_id="pkg.myscript")

    def test_line_214_prints_exception_message_when_verbosity_gt_0(self, capsys):
        """Line 214: print error message when exception raised and verbosity > 0."""
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript")
        mock_mod.run.side_effect = RuntimeError("boom")

        with pytest.raises(RuntimeError):
            self._run_with_mock_module(cmd, mock_mod, verbosity=1)

        captured = capsys.readouterr()
        assert "Exception while running run()" in captured.out
        assert "pkg.myscript" in captured.out

    def test_line_220_email_notification_on_exception_without_continue_on_error(self):
        """Line 220: send_email_notification with include_traceback=True when exception and continue_on_error=False."""
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript")
        mock_mod.run.side_effect = RuntimeError("fail")
        cmd.send_email_notification = MagicMock()

        with pytest.raises(RuntimeError):
            self._run_with_mock_module(
                cmd, mock_mod,
                email_notifications=True,
                continue_on_error=False,
                verbosity=0,
            )

        cmd.send_email_notification.assert_called_once_with(
            notification_id="pkg.myscript", include_traceback=True
        )

    def test_line_201_typeerror_fallback_command_error(self):
        """Line 201: fallback CommandError raised when CommandError(returncode=...) raises TypeError."""
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript", run_return=2)

        original_command_error = __import__(
            "django.core.management.base", fromlist=["CommandError"]
        ).CommandError

        def patched_command_error(*args, **kwargs):
            if "returncode" in kwargs:
                raise TypeError("returncode not supported in this Django version")
            return original_command_error(*args)

        with patch(
            "django_extensions.management.commands.runscript.CommandError",
            side_effect=patched_command_error,
        ):
            with pytest.raises((CommandError, Exception)):
                self._run_with_mock_module(
                    cmd, mock_mod, continue_on_error=True, verbosity=0
                )


class TestHandleEmptyScriptsList:
    """Cover lines 151-152: when scripts list is empty."""

    def test_empty_scripts_prints_error_and_returns(self, capsys):
        cmd = Command()
        options = _make_handle_options(script=[])
        result = cmd.handle(**options)
        assert result is None
        captured = capsys.readouterr()
        assert "Script name required" in captured.out

    def test_empty_scripts_does_not_set_exit_code(self):
        cmd = Command()
        options = _make_handle_options(script=[])
        cmd.handle(**options)
        assert cmd.last_exit_code == 0


class TestGetDirectoryFromChdirException:
    """Cover lines 158-159: BadCustomDirectoryException raised from get_directory_from_chdir."""

    def _run_with_mock_module(self, cmd, mock_mod, **handle_kwargs):
        mod_name = mock_mod.__name__
        parent, _ = mod_name.rsplit(".", 1)
        fake_import = _make_fake_import(parent, mod_name, mock_mod)

        with patch("django.apps.apps.get_app_configs", return_value=[]):
            with patch("importlib.import_module", side_effect=fake_import):
                options = _make_handle_options(
                    script=[mod_name],
                    noscripts=True,
                    infixtures=True,
                    **handle_kwargs,
                )
                cmd.handle(**options)

    def test_invalid_chdir_raises_bad_custom_directory_exception(self):
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript")
        with pytest.raises(BadCustomDirectoryException):
            self._run_with_mock_module(
                cmd, mock_mod, chdir="/nonexistent/__invalid_path_xyz__", verbosity=0
            )

    def test_invalid_runscript_chdir_setting_raises_bad_custom_directory_exception(self):
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript")
        with override_settings(RUNSCRIPT_CHDIR="/nonexistent/__invalid_setting_xyz__"):
            with pytest.raises(BadCustomDirectoryException):
                self._run_with_mock_module(cmd, mock_mod, verbosity=0)


class TestSetDirectoryEachPolicy:
    """Cover line 169: EACH dir policy uses inspect.getfile."""

    def _run_with_chdir_mock(self, cmd, mock_chdir, mock_mod, **handle_kwargs):
        mod_name = mock_mod.__name__
        parent, _ = mod_name.rsplit(".", 1)
        fake_import = _make_fake_import(parent, mod_name, mock_mod)

        with patch("django.apps.apps.get_app_configs", return_value=[]):
            with patch("importlib.import_module", side_effect=fake_import):
                with patch("os.chdir", mock_chdir):
                    options = _make_handle_options(
                        script=[mod_name],
                        noscripts=True,
                        infixtures=True,
                        verbosity=0,
                        **handle_kwargs,
                    )
                    cmd.handle(**options)

    def test_dir_policy_each_uses_module_file_directory(self):
        cmd = Command()
        mock_chdir = MagicMock()
        mock_mod = _make_mock_module("pkg.myscript")
        expected_dir = "/some/fake/script/dir"
        fake_file = expected_dir + "/myscript.py"
        with patch("inspect.getfile", return_value=fake_file):
            self._run_with_chdir_mock(
                cmd, mock_chdir, mock_mod, dir_policy=DirPolicyChoices.EACH
            )
        mock_chdir.assert_called_once_with(os.path.abspath(expected_dir))


class TestSetDirectoryRunscriptChdirSetting:
    """Cover line 179: set_directory falls back to settings.RUNSCRIPT_CHDIR."""

    def _run_with_chdir_mock(self, cmd, mock_chdir, mock_mod, **handle_kwargs):
        mod_name = mock_mod.__name__
        parent, _ = mod_name.rsplit(".", 1)
        fake_import = _make_fake_import(parent, mod_name, mock_mod)

        with patch("django.apps.apps.get_app_configs", return_value=[]):
            with patch("importlib.import_module", side_effect=fake_import):
                with patch("os.chdir", mock_chdir):
                    options = _make_handle_options(
                        script=[mod_name],
                        noscripts=True,
                        infixtures=True,
                        verbosity=0,
                        **handle_kwargs,
                    )
                    cmd.handle(**options)

    def test_runscript_chdir_setting_used_when_no_chdir_option(self, tmp_path):
        cmd = Command()
        mock_chdir = MagicMock()
        mock_mod = _make_mock_module("pkg.myscript")
        with override_settings(RUNSCRIPT_CHDIR=str(tmp_path)):
            self._run_with_chdir_mock(cmd, mock_chdir, mock_mod)
        mock_chdir.assert_called_once_with(os.path.abspath(str(tmp_path)))


class TestSilentSysExit:
    """Cover line 337: sys.exit called when silent=True, last_exit_code != 0, no running_tests."""

    def _run_with_mock_module(self, cmd, mock_mod, **handle_kwargs):
        mod_name = mock_mod.__name__
        parent, _ = mod_name.rsplit(".", 1)
        fake_import = _make_fake_import(parent, mod_name, mock_mod)

        with patch("django.apps.apps.get_app_configs", return_value=[]):
            with patch("importlib.import_module", side_effect=fake_import):
                with patch("os.chdir"):
                    options = _make_handle_options(
                        script=[mod_name],
                        noscripts=True,
                        infixtures=True,
                        **handle_kwargs,
                    )
                    cmd.handle(**options)

    def test_silent_failure_calls_sys_exit_when_no_running_tests(self):
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript", run_return=2)
        with patch("sys.exit", side_effect=SystemExit) as mock_exit:
            with pytest.raises(SystemExit):
                self._run_with_mock_module(cmd, mock_mod, silent=True, verbosity=0)
        mock_exit.assert_called_once_with(2)


class TestFinalTypeErrorFallback:
    """Cover lines 344-355: Django < 3.1 fallback when CommandError(returncode=...) raises TypeError."""

    class _OldCommandError(Exception):
        """Simulates pre-Django 3.1 CommandError that does not accept returncode kwarg."""

    def _run_with_mock_module(self, cmd, mock_mod, **handle_kwargs):
        mod_name = mock_mod.__name__
        parent, _ = mod_name.rsplit(".", 1)
        fake_import = _make_fake_import(parent, mod_name, mock_mod)

        with patch("django.apps.apps.get_app_configs", return_value=[]):
            with patch("importlib.import_module", side_effect=fake_import):
                with patch("os.chdir"):
                    options = _make_handle_options(
                        script=[mod_name],
                        noscripts=True,
                        infixtures=True,
                        **handle_kwargs,
                    )
                    cmd.handle(**options)

    def test_typeerror_fallback_exit_code_1_raises_command_error(self):
        """Lines 344, 346, 349: TypeError on CommandError(returncode=1) → fallback raises CommandError."""
        cmd = Command()
        OldCommandError = self._OldCommandError
        with patch("django_extensions.management.commands.runscript.CommandError", OldCommandError):
            with patch("django.apps.apps.get_app_configs", return_value=[]):
                options = _make_handle_options(script=["nonexistent_script_xyz"], verbosity=0)
                with pytest.raises(OldCommandError):
                    cmd.handle(**options)
        assert cmd.last_exit_code == 1

    def test_typeerror_fallback_exit_code_nonone_with_running_tests_returns(self, capsys):
        """Lines 344, 346, 352, 353, 354: exit_code != 1, prints error, running_tests → returns."""
        cmd = Command()
        cmd.running_tests = True
        mock_mod = _make_mock_module("pkg.myscript", run_return=2)
        OldCommandError = self._OldCommandError

        with patch("django_extensions.management.commands.runscript.CommandError", OldCommandError):
            result = self._run_with_mock_module(cmd, mock_mod, continue_on_error=True, verbosity=0)

        assert cmd.last_exit_code == 2
        captured = capsys.readouterr()
        assert "An error has occurred" in captured.out

    def test_typeerror_fallback_exit_code_nonone_calls_sys_exit(self):
        """Lines 344, 346, 352, 355: exit_code != 1, no running_tests → sys.exit."""
        cmd = Command()
        mock_mod = _make_mock_module("pkg.myscript", run_return=2)
        OldCommandError = self._OldCommandError

        with patch("django_extensions.management.commands.runscript.CommandError", OldCommandError):
            with patch("sys.exit", side_effect=SystemExit) as mock_exit:
                with pytest.raises(SystemExit):
                    self._run_with_mock_module(cmd, mock_mod, continue_on_error=True, verbosity=0)

        mock_exit.assert_called_once_with(2)
