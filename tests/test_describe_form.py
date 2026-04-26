import pytest
from io import StringIO
from unittest.mock import patch, MagicMock

from django.core.management import call_command
from django.core.management.base import CommandError

from django_extensions.management.commands.describe_form import describe_form


# ---------------------------------------------------------------------------
# describe_form function
# ---------------------------------------------------------------------------

class TestDescribeForm:
    def test_returns_form_definition_for_valid_label(self):
        result = describe_form("auth.User", [])
        assert "from django import forms" in result
        assert "from auth.models import User" in result
        assert "class UserForm(forms.Form):" in result

    def test_raises_command_error_for_invalid_label(self):
        with pytest.raises(CommandError):
            describe_form("InvalidLabel", [])

    def test_raises_command_error_for_missing_dot(self):
        with pytest.raises((CommandError, ValueError)):
            describe_form("justmodelname", [])

    def test_fields_filter_limits_output(self):
        full_result = describe_form("auth.User", [])
        filtered_result = describe_form("auth.User", ["username"])
        assert "username" in filtered_result
        assert len(filtered_result) <= len(full_result)

    def test_empty_fields_includes_all_editable_fields(self):
        result = describe_form("auth.User", [])
        assert "username" in result

    def test_form_output_contains_field_definitions(self):
        result = describe_form("auth.User", [])
        assert "forms." in result

    def test_fields_filter_excludes_other_fields(self):
        result = describe_form("auth.User", ["username"])
        # Only 'username' field should be present
        assert "username" in result
        # 'email' should NOT be present since we filtered it out
        assert "email" not in result

    def test_label_with_extra_path_components(self):
        # Should work with dotted path using last two parts
        result = describe_form("django.contrib.auth.User", [])
        assert "from django import forms" in result
        assert "class UserForm(forms.Form):" in result


# ---------------------------------------------------------------------------
# Command.add_arguments
# ---------------------------------------------------------------------------

class TestCommandAddArguments:
    def test_add_arguments_adds_label_argument(self):
        from django_extensions.management.commands.describe_form import Command
        import argparse
        parser = argparse.ArgumentParser()
        cmd = Command()
        cmd.add_arguments(parser)
        # Should parse a label positional argument
        args = parser.parse_args(["auth.User"])
        assert args.label == "auth.User"

    def test_add_arguments_adds_fields_option(self):
        from django_extensions.management.commands.describe_form import Command
        import argparse
        parser = argparse.ArgumentParser()
        cmd = Command()
        cmd.add_arguments(parser)
        args = parser.parse_args(["auth.User", "--fields", "username"])
        assert args.fields == ["username"]

    def test_add_arguments_fields_default_is_empty_list(self):
        from django_extensions.management.commands.describe_form import Command
        import argparse
        parser = argparse.ArgumentParser()
        cmd = Command()
        cmd.add_arguments(parser)
        args = parser.parse_args(["auth.User"])
        assert args.fields == []


# ---------------------------------------------------------------------------
# Command.handle via call_command
# ---------------------------------------------------------------------------

class TestCommandHandle:
    def test_handle_returns_form_definition(self):
        out = StringIO()
        # call_command returns the result; for LabelCommand it prints to stdout
        result = call_command(
            "describe_form",
            "auth.User",
            stdout=out,
        )
        # Either result is returned or printed to stdout
        output = out.getvalue() or (result or "")
        assert "UserForm" in output or "UserForm" in (result or "")

    def test_handle_calls_describe_form(self):
        with patch(
            "django_extensions.management.commands.describe_form.describe_form"
        ) as mock_df:
            mock_df.return_value = "form_output"
            out = StringIO()
            call_command("describe_form", "auth.User", stdout=out)
            mock_df.assert_called_once_with("auth.User", [])

    def test_handle_passes_fields_option(self):
        with patch(
            "django_extensions.management.commands.describe_form.describe_form"
        ) as mock_df:
            mock_df.return_value = "form_output"
            out = StringIO()
            call_command("describe_form", "auth.User", fields=["username"], stdout=out)
            mock_df.assert_called_once_with("auth.User", ["username"])
