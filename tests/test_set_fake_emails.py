import pytest
from io import StringIO
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from django_extensions.management.commands.set_fake_emails import Command


class TestSetFakeEmailsAddArguments:
    def test_add_arguments_registers_email(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--email", "custom@test.com"])
        assert args.default_email == "custom@test.com"

    def test_add_arguments_default_email(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.default_email == "%(username)s@example.com"

    def test_add_arguments_registers_no_admin(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--no-admin"])
        assert args.no_admin is True

    def test_add_arguments_registers_no_staff(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--no-staff"])
        assert args.no_staff is True

    def test_add_arguments_registers_include(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--include", "john.*"])
        assert args.include_regexp == "john.*"

    def test_add_arguments_registers_exclude(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--exclude", "admin.*"])
        assert args.exclude_regexp == "admin.*"

    def test_add_arguments_registers_include_groups(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--include-groups", "editors,writers"])
        assert args.include_groups == "editors,writers"

    def test_add_arguments_registers_exclude_groups(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--exclude-groups", "admins"])
        assert args.exclude_groups == "admins"

    def test_add_arguments_defaults(self):
        from django.core.management import CommandParser
        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.no_admin is False
        assert args.no_staff is False
        assert args.include_regexp is None
        assert args.exclude_regexp is None
        assert args.include_groups is None
        assert args.exclude_groups is None


@pytest.mark.django_db
class TestSetFakeEmailsHandle:
    def test_handle_raises_when_not_debug(self):
        with override_settings(DEBUG=False):
            with pytest.raises(CommandError, match="Only available in debug mode"):
                call_command("set_fake_emails")

    def test_handle_sets_emails_for_all_users(self, capsys):
        User = get_user_model()
        user = User.objects.create_user(username="testuser", email="old@example.com")
        with override_settings(DEBUG=True):
            call_command("set_fake_emails")
        user.refresh_from_db()
        assert user.email == "testuser@example.com"
        captured = capsys.readouterr()
        assert "Changed" in captured.out

    def test_handle_custom_email_format(self):
        User = get_user_model()
        user = User.objects.create_user(username="alice", email="old@example.com")
        with override_settings(DEBUG=True):
            call_command("set_fake_emails", email="%(username)s@custom.org")
        user.refresh_from_db()
        assert user.email == "alice@custom.org"

    def test_handle_no_admin_excludes_superusers(self):
        User = get_user_model()
        admin = User.objects.create_user(username="adminuser", email="admin@old.com", is_superuser=True)
        regular = User.objects.create_user(username="regularuser", email="regular@old.com")
        with override_settings(DEBUG=True):
            call_command("set_fake_emails", no_admin=True)
        admin.refresh_from_db()
        regular.refresh_from_db()
        assert admin.email == "admin@old.com"
        assert regular.email == "regularuser@example.com"

    def test_handle_no_staff_excludes_staff(self):
        User = get_user_model()
        staff = User.objects.create_user(username="staffuser", email="staff@old.com", is_staff=True)
        regular = User.objects.create_user(username="normaluser", email="normal@old.com")
        with override_settings(DEBUG=True):
            call_command("set_fake_emails", no_staff=True)
        staff.refresh_from_db()
        regular.refresh_from_db()
        assert staff.email == "staff@old.com"
        assert regular.email == "normaluser@example.com"

    def test_handle_exclude_regexp(self):
        User = get_user_model()
        user_a = User.objects.create_user(username="alice", email="a@old.com")
        user_b = User.objects.create_user(username="bob", email="b@old.com")
        with override_settings(DEBUG=True):
            call_command("set_fake_emails", exclude_regexp="^alice$")
        user_a.refresh_from_db()
        user_b.refresh_from_db()
        assert user_a.email == "a@old.com"
        assert user_b.email == "bob@example.com"

    def test_handle_include_regexp(self):
        User = get_user_model()
        user_a = User.objects.create_user(username="alice", email="a@old.com")
        user_b = User.objects.create_user(username="bob", email="b@old.com")
        with override_settings(DEBUG=True):
            call_command("set_fake_emails", include_regexp="^alice$")
        user_a.refresh_from_db()
        user_b.refresh_from_db()
        assert user_a.email == "alice@example.com"
        assert user_b.email == "b@old.com"

    def test_handle_exclude_groups_raises_if_no_match(self):
        with override_settings(DEBUG=True):
            with pytest.raises(CommandError, match="No groups matches filter"):
                call_command("set_fake_emails", exclude_groups="nonexistent_group")

    def test_handle_include_groups_raises_if_no_match(self):
        with override_settings(DEBUG=True):
            with pytest.raises(CommandError, match="No groups matches filter"):
                call_command("set_fake_emails", include_groups="nonexistent_group")

    def test_handle_exclude_groups_excludes_users(self):
        User = get_user_model()
        group = Group.objects.create(name="editors")
        user_in_group = User.objects.create_user(username="editor1", email="ed@old.com")
        user_in_group.groups.add(group)
        user_not_in_group = User.objects.create_user(username="writer1", email="wr@old.com")
        with override_settings(DEBUG=True):
            call_command("set_fake_emails", exclude_groups="editors")
        user_in_group.refresh_from_db()
        user_not_in_group.refresh_from_db()
        assert user_in_group.email == "ed@old.com"
        assert user_not_in_group.email == "writer1@example.com"

    def test_handle_include_groups_filters_users(self):
        User = get_user_model()
        group = Group.objects.create(name="writers")
        user_in_group = User.objects.create_user(username="writer2", email="w2@old.com")
        user_in_group.groups.add(group)
        user_not_in_group = User.objects.create_user(username="other2", email="o2@old.com")
        with override_settings(DEBUG=True):
            call_command("set_fake_emails", include_groups="writers")
        user_in_group.refresh_from_db()
        user_not_in_group.refresh_from_db()
        assert user_in_group.email == "writer2@example.com"
        assert user_not_in_group.email == "o2@old.com"

    def test_handle_prints_changed_count(self, capsys):
        User = get_user_model()
        User.objects.create_user(username="u1", email="u1@old.com")
        User.objects.create_user(username="u2", email="u2@old.com")
        with override_settings(DEBUG=True):
            call_command("set_fake_emails")
        captured = capsys.readouterr()
        assert "Changed" in captured.out
