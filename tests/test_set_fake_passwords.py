"""
Tests for django_extensions.management.commands.set_fake_passwords module.
Covers Command.add_arguments and Command.handle.
"""
import argparse
import pytest
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings


@pytest.mark.django_db
class TestSetFakePasswordsCommand:
    """Tests for the set_fake_passwords management command."""

    def _make_command(self):
        from django_extensions.management.commands.set_fake_passwords import Command
        from django.core.management.color import no_style
        cmd = Command()
        cmd.style = no_style()
        return cmd

    def test_add_arguments_registers_prompt_flag(self):
        cmd = self._make_command()
        parser = argparse.ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--prompt"])
        assert args.prompt_passwd is True

    def test_add_arguments_prompt_default_is_false(self):
        cmd = self._make_command()
        parser = argparse.ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.prompt_passwd is False

    def test_add_arguments_registers_password_option(self):
        cmd = self._make_command()
        parser = argparse.ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--password", "mypassword"])
        assert args.default_passwd == "mypassword"

    def test_add_arguments_password_default_is_password(self):
        from django_extensions.management.commands.set_fake_passwords import DEFAULT_FAKE_PASSWORD
        cmd = self._make_command()
        parser = argparse.ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.default_passwd == DEFAULT_FAKE_PASSWORD

    @override_settings(DEBUG=False)
    def test_handle_raises_command_error_when_not_debug(self):
        with pytest.raises(CommandError, match="Only available in debug mode"):
            call_command("set_fake_passwords")

    @override_settings(DEBUG=True)
    def test_handle_resets_passwords_with_default_password(self, capsys):
        User = get_user_model()
        User.objects.create_user(username="user1", password="oldpassword1")
        User.objects.create_user(username="user2", password="oldpassword2")

        call_command("set_fake_passwords")

        captured = capsys.readouterr()
        assert "Reset" in captured.out
        assert "passwords" in captured.out

    @override_settings(DEBUG=True)
    def test_handle_resets_passwords_with_custom_password(self, capsys):
        User = get_user_model()
        user = User.objects.create_user(username="user3", password="oldpassword")

        call_command("set_fake_passwords", default_passwd="custom123")

        captured = capsys.readouterr()
        assert "Reset" in captured.out

        user.refresh_from_db()
        assert user.check_password("custom123")

    @override_settings(DEBUG=True)
    def test_handle_prints_reset_count(self, capsys):
        User = get_user_model()
        User.objects.all().delete()
        User.objects.create_user(username="user4", password="old")
        User.objects.create_user(username="user5", password="old")

        call_command("set_fake_passwords")

        captured = capsys.readouterr()
        assert "2" in captured.out

    @override_settings(DEBUG=True)
    def test_handle_prompt_passwd_uses_getpass(self, capsys):
        User = get_user_model()
        user = User.objects.create_user(username="user6", password="oldpassword")

        with patch("getpass.getpass", return_value="newpassword"):
            call_command("set_fake_passwords", prompt_passwd=True)

        user.refresh_from_db()
        assert user.check_password("newpassword")

    @override_settings(DEBUG=True)
    def test_handle_prompt_passwd_raises_on_empty_password(self):
        with patch("getpass.getpass", return_value=""):
            with pytest.raises(CommandError, match="You must enter a valid password"):
                call_command("set_fake_passwords", prompt_passwd=True)
