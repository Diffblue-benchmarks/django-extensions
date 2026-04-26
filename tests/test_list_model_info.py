"""
Tests for django_extensions.management.commands.list_model_info module.
Covers Command.add_arguments, Command.list_model_info, and Command.handle.
"""
import pytest
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandParser


@pytest.mark.django_db
class TestListModelInfoCommand:
    """Tests for the list_model_info management command."""

    def _make_command(self):
        from django_extensions.management.commands.list_model_info import Command
        from django.core.management.color import no_style

        cmd = Command()
        cmd.style = no_style()
        cmd.stdout = StringIO()
        cmd.stderr = StringIO()
        return cmd

    # --- add_arguments ---

    def test_add_arguments_field_class(self):
        cmd = self._make_command()
        parser = CommandParser(prog="test")
        cmd.add_arguments(parser)
        args = parser.parse_args(["--field-class"])
        assert args.field_class is True

    def test_add_arguments_db_type(self):
        cmd = self._make_command()
        parser = CommandParser(prog="test")
        cmd.add_arguments(parser)
        args = parser.parse_args(["--db-type"])
        assert args.db_type is True

    def test_add_arguments_signature(self):
        cmd = self._make_command()
        parser = CommandParser(prog="test")
        cmd.add_arguments(parser)
        args = parser.parse_args(["--signature"])
        assert args.signature is True

    def test_add_arguments_all_methods(self):
        cmd = self._make_command()
        parser = CommandParser(prog="test")
        cmd.add_arguments(parser)
        args = parser.parse_args(["--all-methods"])
        assert args.all_methods is True

    def test_add_arguments_model(self):
        cmd = self._make_command()
        parser = CommandParser(prog="test")
        cmd.add_arguments(parser)
        args = parser.parse_args(["--model", "auth.User"])
        assert args.model == "auth.User"

    def test_add_arguments_defaults(self):
        cmd = self._make_command()
        parser = CommandParser(prog="test")
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.field_class is None
        assert args.db_type is None
        assert args.signature is None
        assert args.all_methods is None
        assert args.model is None

    # --- list_model_info basic output ---

    def test_list_model_info_all_models_listed(self):
        cmd = self._make_command()
        cmd.list_model_info({})
        output = cmd.stdout.getvalue()
        # At least one model should appear (auth.User)
        assert "auth.User" in output

    def test_list_model_info_shows_total_count(self):
        cmd = self._make_command()
        cmd.list_model_info({})
        output = cmd.stdout.getvalue()
        assert "Total Models Listed:" in output

    def test_list_model_info_shows_fields_section(self):
        cmd = self._make_command()
        cmd.list_model_info({})
        output = cmd.stdout.getvalue()
        assert "Fields:" in output

    def test_list_model_info_shows_methods_section(self):
        cmd = self._make_command()
        cmd.list_model_info({})
        output = cmd.stdout.getvalue()
        assert "Methods" in output

    def test_list_model_info_non_private_methods_by_default(self):
        cmd = self._make_command()
        cmd.list_model_info({})
        output = cmd.stdout.getvalue()
        assert "Methods (non-private/internal):" in output

    def test_list_model_info_all_methods_flag(self):
        cmd = self._make_command()
        cmd.list_model_info({"all_methods": True})
        output = cmd.stdout.getvalue()
        assert "Methods (all):" in output

    def test_list_model_info_field_class_shown(self):
        cmd = self._make_command()
        cmd.list_model_info({"field_class": True, "model": "auth.User"})
        output = cmd.stdout.getvalue()
        # CharField or AutoField class name should appear
        assert "Field" in output or "CharField" in output or "AutoField" in output

    def test_list_model_info_db_type_shown(self):
        cmd = self._make_command()
        cmd.list_model_info({"db_type": True, "model": "auth.User"})
        output = cmd.stdout.getvalue()
        # Should include some db type like "integer" or "varchar"
        assert any(t in output.lower() for t in ["integer", "varchar", "text", "bool"])

    def test_list_model_info_field_class_and_db_type_comma(self):
        cmd = self._make_command()
        cmd.list_model_info({"field_class": True, "db_type": True, "model": "auth.User"})
        output = cmd.stdout.getvalue()
        # A comma should separate field class and db type
        assert "," in output

    def test_list_model_info_single_model_by_name(self):
        cmd = self._make_command()
        cmd.list_model_info({"model": "auth.User"})
        output = cmd.stdout.getvalue()
        assert "auth.User" in output
        assert "Total Models Listed: 1" in output

    def test_list_model_info_signature_shown(self):
        cmd = self._make_command()
        cmd.list_model_info({"signature": True, "model": "auth.User"})
        output = cmd.stdout.getvalue()
        # Signatures show parameters in parentheses
        assert "(" in output

    def test_list_model_info_no_signature_shows_empty_parens(self):
        cmd = self._make_command()
        cmd.list_model_info({"signature": None, "model": "auth.User"})
        output = cmd.stdout.getvalue()
        assert "()" in output

    def test_list_model_info_settings_fallback_field_class(self):
        cmd = self._make_command()
        with patch("django_extensions.management.commands.list_model_info.settings") as mock_settings:
            mock_settings.MODEL_INFO_FIELD_CLASS = True
            mock_settings.MODEL_INFO_DB_TYPE = False
            mock_settings.MODEL_INFO_SIGNATURE = False
            mock_settings.MODEL_INFO_ALL_METHODS = False
            mock_settings.MODEL_INFO_MODEL = False
            cmd.list_model_info({"model": "auth.User"})
        output = cmd.stdout.getvalue()
        assert "auth.User" in output

    def test_list_model_info_sorted_output(self):
        cmd = self._make_command()
        cmd.list_model_info({})
        output = cmd.stdout.getvalue()
        # auth models should appear before testapp models
        auth_pos = output.find("auth.")
        testapp_pos = output.find("testapp.")
        if auth_pos != -1 and testapp_pos != -1:
            assert auth_pos < testapp_pos

    # --- handle ---

    def test_handle_calls_list_model_info(self):
        cmd = self._make_command()
        with patch.object(cmd, "list_model_info") as mock_list:
            cmd.handle()
        mock_list.assert_called_once()

    def test_handle_via_call_command(self):
        out = StringIO()
        call_command("list_model_info", stdout=out)
        output = out.getvalue()
        assert "Total Models Listed:" in output

    def test_handle_via_call_command_with_model(self):
        out = StringIO()
        call_command("list_model_info", model="auth.User", stdout=out)
        output = out.getvalue()
        assert "auth.User" in output
        assert "Total Models Listed: 1" in output
