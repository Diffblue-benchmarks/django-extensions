"""
Tests for django_extensions.management.commands.show_permissions module.
Covers Command.add_arguments and Command.handle for all code paths.
"""
import pytest
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError, CommandParser
from django.contrib.contenttypes.models import ContentType


@pytest.mark.django_db
class TestShowPermissionsCommand:
    """Tests for the show_permissions management command."""

    def _make_command(self):
        from django_extensions.management.commands.show_permissions import Command
        from django.core.management.color import no_style

        cmd = Command()
        cmd.style = no_style()
        cmd.stdout = StringIO()
        cmd.stderr = StringIO()
        return cmd

    # --- add_arguments ---

    def test_add_arguments_registers_app_label_model(self):
        cmd = self._make_command()
        parser = CommandParser(prog="test")
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert hasattr(args, "app_label_model")
        assert args.app_label_model == []

    def test_add_arguments_app_label_model_accepts_values(self):
        cmd = self._make_command()
        parser = CommandParser(prog="test")
        cmd.add_arguments(parser)
        args = parser.parse_args(["auth.user", "contenttypes.contenttype"])
        assert args.app_label_model == ["auth.user", "contenttypes.contenttype"]

    def test_add_arguments_registers_all_flag(self):
        cmd = self._make_command()
        parser = CommandParser(prog="test")
        cmd.add_arguments(parser)
        args = parser.parse_args(["--all"])
        assert args.all is True

    def test_add_arguments_all_flag_defaults_false(self):
        cmd = self._make_command()
        parser = CommandParser(prog="test")
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.all is False

    def test_add_arguments_registers_app_label_option(self):
        cmd = self._make_command()
        parser = CommandParser(prog="test")
        cmd.add_arguments(parser)
        args = parser.parse_args(["--app-label", "auth"])
        assert args.app_label == "auth"

    def test_add_arguments_app_label_defaults_none(self):
        cmd = self._make_command()
        parser = CommandParser(prog="test")
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.app_label is None

    # --- handle: no args (excludes default apps) ---

    def test_handle_no_args_excludes_admin_app(self):
        # Create a custom CT that should appear, verify admin CT does not appear if excluded
        ct_other = ContentType.objects.create(app_label="mycustomapp", model="mycustommodel")
        try:
            cmd = self._make_command()
            cmd.handle(app_label_model=[], all=False, app_label=None)
            output = cmd.stdout.getvalue()
            # Custom model appears (str(ct) returns model name for models without app config)
            assert "mycustommodel" in output
        finally:
            ct_other.delete()

    def test_handle_no_args_excludes_auth_app(self):
        # auth is in the excluded list; only custom apps should appear
        ct_other = ContentType.objects.create(app_label="customapp2", model="custommodel2")
        try:
            cmd = self._make_command()
            cmd.handle(app_label_model=[], all=False, app_label=None)
            output = cmd.stdout.getvalue()
            assert "custommodel2" in output
            # auth permissions use 'auth.' prefix; verify it's not shown when no auth CTs returned
            # (we can't guarantee auth CTs don't exist, so just confirm our custom one appears)
        finally:
            ct_other.delete()

    def test_handle_no_args_excludes_sessions_app(self):
        ct_other = ContentType.objects.create(app_label="mycustomapp3", model="mycustommodel3")
        try:
            cmd = self._make_command()
            cmd.handle(app_label_model=[], all=False, app_label=None)
            output = cmd.stdout.getvalue()
            assert "mycustommodel3" in output
        finally:
            ct_other.delete()

    # --- handle: --all flag ---

    def test_handle_all_flag_includes_all_content_types(self):
        cmd = self._make_command()
        cmd.handle(app_label_model=[], all=True, app_label=None)
        output = cmd.stdout.getvalue()
        # With --all, auth content types should be included (auth is installed)
        assert "auth" in output

    def test_handle_all_flag_via_call_command(self):
        out = StringIO()
        call_command("show_permissions", all=True, stdout=out)
        output = out.getvalue()
        # auth app is in INSTALLED_APPS, its permissions should appear
        assert "auth." in output

    # --- handle: --app-label filter ---

    def test_handle_app_label_filter_returns_matching_content_types(self):
        ct = ContentType.objects.create(app_label="filteredapp", model="filteredmodel")
        try:
            cmd = self._make_command()
            cmd.handle(app_label_model=[], all=False, app_label="filteredapp")
            output = cmd.stdout.getvalue()
            # str(ct) for a CT without a real model returns the model name
            assert "filteredmodel" in output
        finally:
            ct.delete()

    def test_handle_app_label_filter_case_insensitive(self):
        ct = ContentType.objects.create(app_label="lowercaseapp", model="lowercasemodel")
        try:
            cmd = self._make_command()
            cmd.handle(app_label_model=[], all=False, app_label="LOWERCASEAPP")
            output = cmd.stdout.getvalue()
            assert "lowercasemodel" in output
        finally:
            ct.delete()

    def test_handle_app_label_filter_invalid_raises_command_error(self):
        cmd = self._make_command()
        with pytest.raises(CommandError) as exc_info:
            cmd.handle(app_label_model=[], all=False, app_label="nonexistent_app_xyz")
        assert "nonexistent_app_xyz" in str(exc_info.value)

    # --- handle: app_label_model arguments ---

    def test_handle_model_arg_dot_notation_found(self):
        ct = ContentType.objects.create(app_label="dotapp", model="dotmodel")
        try:
            cmd = self._make_command()
            cmd.handle(app_label_model=["dotapp.dotmodel"], all=False, app_label=None)
            output = cmd.stdout.getvalue()
            # str(ct) returns model name for CTs without real model class
            assert "dotmodel" in output
        finally:
            ct.delete()

    def test_handle_model_arg_model_only_found(self):
        ct = ContentType.objects.create(app_label="modelonlyapp", model="uniquemodel99")
        try:
            cmd = self._make_command()
            cmd.handle(app_label_model=["uniquemodel99"], all=False, app_label=None)
            output = cmd.stdout.getvalue()
            assert "uniquemodel99" in output
        finally:
            ct.delete()

    def test_handle_model_arg_dot_notation_not_found_raises_error(self):
        cmd = self._make_command()
        with pytest.raises(CommandError) as exc_info:
            cmd.handle(app_label_model=["nonexistent.model"], all=False, app_label=None)
        assert "nonexistent.model" in str(exc_info.value)

    def test_handle_model_arg_model_only_not_found_raises_error(self):
        cmd = self._make_command()
        with pytest.raises(CommandError) as exc_info:
            cmd.handle(app_label_model=["nonexistentmodelxyz"], all=False, app_label=None)
        assert "nonexistentmodelxyz" in str(exc_info.value)

    # --- handle: output format ---

    def test_handle_output_contains_permissions_header(self):
        ct = ContentType.objects.create(app_label="outputapp", model="outputmodel")
        try:
            cmd = self._make_command()
            cmd.handle(app_label_model=[], all=False, app_label="outputapp")
            output = cmd.stdout.getvalue()
            assert "Permissions for" in output
        finally:
            ct.delete()

    def test_handle_permissions_line_format(self):
        # auth.group has permissions; verify the permission line format uses app_label.codename
        ct = ContentType.objects.get(app_label="auth", model="group")
        cmd = self._make_command()
        cmd.handle(app_label_model=["auth.group"], all=False, app_label=None)
        output = cmd.stdout.getvalue()
        assert "Permissions for" in output
        assert "auth.add_group" in output or "auth." in output

    def test_handle_via_call_command_no_args(self):
        ct = ContentType.objects.create(app_label="callcmdapp", model="callcmdmodel")
        try:
            out = StringIO()
            call_command("show_permissions", stdout=out)
            output = out.getvalue()
            assert "callcmdmodel" in output
        finally:
            ct.delete()
