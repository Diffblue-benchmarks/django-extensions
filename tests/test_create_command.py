import os
import pytest
from unittest.mock import patch, MagicMock
import tempfile

from django_extensions.management.commands.create_command import Command, copy_template


def _make_parser_options(cmd, extra_args=None):
    parser = cmd.create_parser("manage.py", "create_command")
    args = extra_args or []
    opts = parser.parse_args(args)
    return vars(opts)


class TestCommandAddArguments:
    def test_add_arguments_default_command_name(self):
        cmd = Command()
        options = _make_parser_options(cmd, ["testapp"])
        assert options["command_name"] == "sample"

    def test_add_arguments_custom_command_name(self):
        cmd = Command()
        options = _make_parser_options(cmd, ["testapp", "--name", "mycommand"])
        assert options["command_name"] == "mycommand"

    def test_add_arguments_default_base_command(self):
        cmd = Command()
        options = _make_parser_options(cmd, ["testapp"])
        assert options["base_command"] == "Base"

    def test_add_arguments_custom_base_command(self):
        cmd = Command()
        options = _make_parser_options(cmd, ["testapp", "--base", "App"])
        assert options["base_command"] == "App"

    def test_add_arguments_dry_run_default_false(self):
        cmd = Command()
        options = _make_parser_options(cmd, ["testapp"])
        assert options["dry_run"] is False

    def test_add_arguments_dry_run_flag(self):
        cmd = Command()
        options = _make_parser_options(cmd, ["testapp", "--dry-run"])
        assert options["dry_run"] is True


class TestCommandHandleAppConfig:
    def test_handle_app_config_calls_copy_template(self):
        cmd = Command()
        app_mock = MagicMock()
        app_mock.path = "/fake/app/path"
        options = {
            "command_name": "mycommand",
            "base_command": "Base",
            "dry_run": True,
            "verbosity": 0,
        }
        with patch("django_extensions.management.commands.create_command.copy_template") as mock_copy:
            cmd.handle_app_config(app_mock, **options)
            mock_copy.assert_called_once_with("command_template", app_mock.path, **options)

    def test_handle_app_config_passes_app_path(self):
        cmd = Command()
        app_mock = MagicMock()
        app_mock.path = "/some/path"
        options = {
            "command_name": "testcmd",
            "base_command": "App",
            "dry_run": False,
            "verbosity": 1,
        }
        with patch("django_extensions.management.commands.create_command.copy_template") as mock_copy:
            cmd.handle_app_config(app_mock, **options)
            call_args = mock_copy.call_args
            assert call_args[0][1] == "/some/path"


class TestCopyTemplate:
    def test_copy_template_creates_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            copy_template(
                "command_template",
                tmpdir,
                command_name="mycommand",
                base_command="Base",
                dry_run=False,
                verbosity=0,
            )
            # Check that management/commands directory was created
            mgmt_dir = os.path.join(tmpdir, "management")
            assert os.path.isdir(mgmt_dir)

    def test_copy_template_replaces_command_name(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            copy_template(
                "command_template",
                tmpdir,
                command_name="mycommand",
                base_command="Base",
                dry_run=False,
                verbosity=0,
            )
            cmd_file = os.path.join(tmpdir, "management", "commands", "mycommand.py")
            assert os.path.isfile(cmd_file)
            with open(cmd_file) as f:
                content = f.read()
            assert "{{ command_name }}" not in content
            assert "mycommand" not in content or "BaseCommand" in content

    def test_copy_template_replaces_base_command(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            copy_template(
                "command_template",
                tmpdir,
                command_name="sample",
                base_command="App",
                dry_run=False,
                verbosity=0,
            )
            cmd_file = os.path.join(tmpdir, "management", "commands", "sample.py")
            assert os.path.isfile(cmd_file)
            with open(cmd_file) as f:
                content = f.read()
            assert "{{ base_command }}" not in content
            assert "AppCommand" in content

    def test_copy_template_dry_run_no_files_created(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            copy_template(
                "command_template",
                tmpdir,
                command_name="mycommand",
                base_command="Base",
                dry_run=True,
                verbosity=0,
            )
            # In dry run mode, no directories/files should be created
            mgmt_dir = os.path.join(tmpdir, "management")
            assert not os.path.isdir(mgmt_dir)

    def test_copy_template_verbosity_prints_success(self, capsys):
        with tempfile.TemporaryDirectory() as tmpdir:
            copy_template(
                "command_template",
                tmpdir,
                command_name="sample",
                base_command="Base",
                dry_run=False,
                verbosity=2,
            )
            captured = capsys.readouterr()
            assert len(captured.out) > 0

    def test_copy_template_existing_file_skipped(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create the file first
            copy_template(
                "command_template",
                tmpdir,
                command_name="sample",
                base_command="Base",
                dry_run=False,
                verbosity=0,
            )
            cmd_file = os.path.join(tmpdir, "management", "commands", "sample.py")
            original_content = open(cmd_file).read()

            # Run again - existing file should be skipped
            copy_template(
                "command_template",
                tmpdir,
                command_name="sample",
                base_command="App",
                dry_run=False,
                verbosity=0,
            )
            new_content = open(cmd_file).read()
            assert new_content == original_content

    def test_copy_template_existing_file_verbosity_prints_error(self, capsys):
        with tempfile.TemporaryDirectory() as tmpdir:
            copy_template(
                "command_template",
                tmpdir,
                command_name="sample",
                base_command="Base",
                dry_run=False,
                verbosity=0,
            )
            copy_template(
                "command_template",
                tmpdir,
                command_name="sample",
                base_command="Base",
                dry_run=False,
                verbosity=2,
            )
            captured = capsys.readouterr()
            assert "already exists" in captured.out

    def test_copy_template_oserror_writes_to_stderr(self):
        import sys
        from io import StringIO
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("shutil.copymode", side_effect=OSError("permission denied")):
                old_stderr = sys.stderr
                sys.stderr = StringIO()
                try:
                    copy_template(
                        "command_template",
                        tmpdir,
                        command_name="sample",
                        base_command="Base",
                        dry_run=False,
                        verbosity=0,
                    )
                    stderr_output = sys.stderr.getvalue()
                finally:
                    sys.stderr = old_stderr
                assert "Notice" in stderr_output or "permission" in stderr_output.lower()
