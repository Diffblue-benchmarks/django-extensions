import sys
import csv
import pytest
from io import StringIO
from unittest.mock import patch, MagicMock

from django_extensions.management.commands.export_emails import full_name, Command, FORMATS


# --- Tests for module-level full_name function ---

class TestFullName:
    def test_returns_first_and_last_name(self):
        result = full_name(first_name="John", last_name="Doe")
        assert result == "John Doe"

    def test_returns_first_name_only(self):
        result = full_name(first_name="John", last_name="")
        assert result == "John"

    def test_returns_last_name_only(self):
        result = full_name(first_name="", last_name="Doe")
        assert result == "Doe"

    def test_falls_back_to_name(self):
        result = full_name(name="SomeName")
        assert result == "SomeName"

    def test_falls_back_to_username(self):
        result = full_name(username="jdoe")
        assert result == "jdoe"

    def test_returns_empty_string_when_no_fields(self):
        result = full_name()
        assert result == ""

    def test_prefers_first_last_over_name(self):
        result = full_name(first_name="John", last_name="Doe", name="Other")
        assert result == "John Doe"

    def test_prefers_name_over_username(self):
        result = full_name(name="Real Name", username="user1")
        assert result == "Real Name"

    def test_skips_none_values(self):
        result = full_name(first_name=None, last_name=None, username="user1")
        assert result == "user1"


# --- Tests for Command class ---

class TestCommandInit:
    def test_init_sets_user_model(self):
        cmd = Command()
        from django.contrib.auth import get_user_model
        assert cmd.UserModel == get_user_model()


class TestCommandAddArguments:
    def _make_parser_options(self, cmd, extra_args=None):
        parser = cmd.create_parser("manage.py", "export_emails")
        args = extra_args or []
        opts = parser.parse_args(args)
        return vars(opts)

    def test_add_arguments_default_group_is_none(self):
        cmd = Command()
        options = self._make_parser_options(cmd, [])
        assert options["group"] is None

    def test_add_arguments_group_short(self):
        cmd = Command()
        options = self._make_parser_options(cmd, ["-g", "admins"])
        assert options["group"] == "admins"

    def test_add_arguments_group_long(self):
        cmd = Command()
        options = self._make_parser_options(cmd, ["--group", "staff"])
        assert options["group"] == "staff"

    def test_add_arguments_default_format(self):
        cmd = Command()
        options = self._make_parser_options(cmd, [])
        assert options["format"] == FORMATS[0]

    def test_add_arguments_format_short(self):
        cmd = Command()
        options = self._make_parser_options(cmd, ["-f", "emails"])
        assert options["format"] == "emails"

    def test_add_arguments_format_long(self):
        cmd = Command()
        options = self._make_parser_options(cmd, ["--format", "google"])
        assert options["format"] == "google"


class TestCommandFullName:
    def test_full_name_delegates_to_module_function(self):
        cmd = Command()
        result = cmd.full_name(first_name="Jane", last_name="Smith")
        assert result == "Jane Smith"

    def test_full_name_uses_settings_override(self):
        custom_func = MagicMock(return_value="Custom Name")
        cmd = Command()
        with patch("django.conf.settings") as mock_settings:
            mock_settings.EXPORT_EMAILS_FULL_NAME_FUNC = custom_func
            # getattr with default - patch the attribute directly
            with patch("django_extensions.management.commands.export_emails.settings") as ms:
                ms.EXPORT_EMAILS_FULL_NAME_FUNC = custom_func
                result = cmd.full_name(first_name="X")
        custom_func.assert_called_once_with(first_name="X")
        assert result == "Custom Name"


class TestCommandAddress:
    def test_address_formats_entries(self):
        cmd = Command()
        cmd.stdout = StringIO()
        qs = [
            {"first_name": "John", "last_name": "Doe", "email": "john@example.com"},
            {"first_name": "Jane", "last_name": "", "email": "jane@example.com"},
        ]
        cmd.address(qs)
        output = cmd.stdout.getvalue()
        assert '"John Doe" <john@example.com>;' in output
        assert '"Jane" <jane@example.com>;' in output

    def test_address_ends_with_newline(self):
        cmd = Command()
        cmd.stdout = StringIO()
        qs = [{"first_name": "A", "last_name": "B", "email": "a@b.com"}]
        cmd.address(qs)
        output = cmd.stdout.getvalue()
        assert output.endswith("\n")

    def test_address_missing_email_uses_empty_string(self):
        cmd = Command()
        cmd.stdout = StringIO()
        qs = [{"first_name": "No", "last_name": "Email"}]
        cmd.address(qs)
        output = cmd.stdout.getvalue()
        assert '"No Email" <>;' in output


class TestCommandEmails:
    def test_emails_outputs_email_addresses(self):
        cmd = Command()
        cmd.stdout = StringIO()
        qs = [
            {"email": "a@example.com"},
            {"email": "b@example.com"},
        ]
        cmd.emails(qs)
        output = cmd.stdout.getvalue()
        assert "a@example.com" in output
        assert "b@example.com" in output

    def test_emails_skips_entries_without_email(self):
        cmd = Command()
        cmd.stdout = StringIO()
        qs = [
            {"email": "a@example.com"},
            {"email": ""},
            {"first_name": "No Email"},
        ]
        cmd.emails(qs)
        output = cmd.stdout.getvalue()
        assert "a@example.com" in output
        assert ",\n" not in output or output.count("@") == 1

    def test_emails_ends_with_newline(self):
        cmd = Command()
        cmd.stdout = StringIO()
        qs = [{"email": "x@y.com"}]
        cmd.emails(qs)
        assert cmd.stdout.getvalue().endswith("\n")


class TestCommandGoogle:
    def test_google_writes_header_and_rows(self, capsys):
        cmd = Command()
        qs = [
            {"first_name": "John", "last_name": "Doe", "email": "john@example.com"},
        ]
        cmd.google(qs)
        captured = capsys.readouterr()
        assert "Name" in captured.out
        assert "Email" in captured.out
        assert "John Doe" in captured.out
        assert "john@example.com" in captured.out

    def test_google_csv_format(self, capsys):
        cmd = Command()
        qs = [{"first_name": "A", "last_name": "B", "email": "a@b.com"}]
        cmd.google(qs)
        captured = capsys.readouterr()
        reader = csv.reader(captured.out.splitlines())
        rows = list(reader)
        assert rows[0] == ["Name", "Email"]
        assert rows[1] == ["A B", "a@b.com"]


class TestCommandLinkedin:
    def test_linkedin_writes_header_and_rows(self, capsys):
        cmd = Command()
        qs = [
            {"first_name": "John", "last_name": "Doe", "email": "john@example.com"},
        ]
        cmd.linkedin(qs)
        captured = capsys.readouterr()
        assert "First Name" in captured.out
        assert "Last Name" in captured.out
        assert "Email" in captured.out
        assert "John" in captured.out
        assert "Doe" in captured.out

    def test_linkedin_csv_format(self, capsys):
        cmd = Command()
        qs = [{"first_name": "Jane", "last_name": "Smith", "email": "jane@s.com"}]
        cmd.linkedin(qs)
        captured = capsys.readouterr()
        reader = csv.reader(captured.out.splitlines())
        rows = list(reader)
        assert rows[0] == ["First Name", "Last Name", "Email"]
        assert rows[1] == ["Jane", "Smith", "jane@s.com"]


class TestCommandOutlook:
    def test_outlook_writes_header_and_rows(self, capsys):
        cmd = Command()
        qs = [
            {"first_name": "John", "last_name": "Doe", "email": "john@example.com"},
        ]
        cmd.outlook(qs)
        captured = capsys.readouterr()
        assert "Name" in captured.out
        assert "E-mail Address" in captured.out
        assert "John Doe" in captured.out

    def test_outlook_csv_format(self, capsys):
        cmd = Command()
        qs = [{"first_name": "A", "last_name": "B", "email": "a@b.com"}]
        cmd.outlook(qs)
        captured = capsys.readouterr()
        reader = csv.reader(captured.out.splitlines())
        rows = list(reader)
        assert rows[0][0] == "Name"
        assert rows[0][1] == "E-mail Address"
        assert rows[1][0] == "A B"
        assert rows[1][1] == "a@b.com"

    def test_outlook_row_has_correct_column_count(self, capsys):
        cmd = Command()
        qs = [{"first_name": "A", "last_name": "B", "email": "a@b.com"}]
        cmd.outlook(qs)
        captured = capsys.readouterr()
        reader = csv.reader(captured.out.splitlines())
        rows = list(reader)
        assert len(rows[1]) == len(rows[0])


class TestCommandVcard:
    def test_vcard_exits_if_vobject_missing(self):
        cmd = Command()
        qs = []
        with patch.dict("sys.modules", {"vobject": None}):
            with pytest.raises(SystemExit):
                cmd.vcard(qs)

    def test_vcard_output_with_vobject(self):
        pytest.importorskip("vobject")
        cmd = Command()
        qs = [
            {"first_name": "John", "last_name": "Doe", "email": "john@example.com"},
        ]
        old_stdout = sys.stdout
        sys.stdout = StringIO()
        try:
            cmd.vcard(qs)
            output = sys.stdout.getvalue()
        finally:
            sys.stdout = old_stdout
        assert "BEGIN:VCARD" in output
        assert "john@example.com" in output

    def test_vcard_without_email(self):
        pytest.importorskip("vobject")
        cmd = Command()
        qs = [{"first_name": "No", "last_name": "Email"}]
        old_stdout = sys.stdout
        sys.stdout = StringIO()
        try:
            cmd.vcard(qs)
            output = sys.stdout.getvalue()
        finally:
            sys.stdout = old_stdout
        assert "BEGIN:VCARD" in output

    def test_vcard_fallback_name_when_no_first_or_last(self):
        pytest.importorskip("vobject")
        cmd = Command()
        qs = [{"username": "jdoe", "email": "jdoe@example.com"}]
        old_stdout = sys.stdout
        sys.stdout = StringIO()
        try:
            cmd.vcard(qs)
            output = sys.stdout.getvalue()
        finally:
            sys.stdout = old_stdout
        assert "BEGIN:VCARD" in output


@pytest.mark.django_db
class TestCommandHandle:
    def test_handle_with_default_format(self):
        cmd = Command()
        cmd.stdout = StringIO()
        cmd.stderr = StringIO()
        parser = cmd.create_parser("manage.py", "export_emails")
        options = vars(parser.parse_args([]))
        options["format"] = "address"
        cmd.handle(**options)
        # Should produce output without errors
        output = cmd.stdout.getvalue()
        assert isinstance(output, str)

    def test_handle_with_emails_format(self):
        cmd = Command()
        cmd.stdout = StringIO()
        cmd.stderr = StringIO()
        parser = cmd.create_parser("manage.py", "export_emails")
        options = vars(parser.parse_args([]))
        options["format"] = "emails"
        cmd.handle(**options)
        output = cmd.stdout.getvalue()
        assert isinstance(output, str)

    def test_handle_raises_on_invalid_group(self):
        from django.core.management.base import CommandError
        cmd = Command()
        cmd.stdout = StringIO()
        cmd.stderr = StringIO()
        parser = cmd.create_parser("manage.py", "export_emails")
        options = vars(parser.parse_args([]))
        options["group"] = "nonexistent_group"
        with pytest.raises(CommandError):
            cmd.handle(**options)

    def test_handle_with_valid_group(self):
        from django.contrib.auth.models import Group
        Group.objects.create(name="testgroup")
        cmd = Command()
        cmd.stdout = StringIO()
        cmd.stderr = StringIO()
        parser = cmd.create_parser("manage.py", "export_emails")
        options = vars(parser.parse_args([]))
        options["group"] = "testgroup"
        options["format"] = "address"
        cmd.handle(**options)
        output = cmd.stdout.getvalue()
        assert isinstance(output, str)
