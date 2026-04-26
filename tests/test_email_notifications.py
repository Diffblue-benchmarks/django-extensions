"""
Tests for django_extensions.management.email_notifications module.
Covers EmailNotificationCommand: add_arguments, run_from_argv, execute, send_email_notification.
"""
import argparse
import pytest
from unittest.mock import patch, call

from django.test import override_settings
from django.core.management.color import no_style
from django_extensions.management.email_notifications import EmailNotificationCommand


class ConcreteEmailNotificationCommand(EmailNotificationCommand):
    """Concrete subclass for testing (BaseCommand requires handle to be defined)."""

    help = "Test command"

    def handle(self, *args, **options):
        pass


def _make_command():
    cmd = ConcreteEmailNotificationCommand()
    cmd.style = no_style()
    return cmd


@pytest.mark.django_db
class TestEmailNotificationCommandAddArguments:
    """Tests for add_arguments method."""

    def test_add_arguments_registers_email_notifications_flag(self):
        cmd = _make_command()
        parser = argparse.ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert hasattr(args, "email_notifications")
        assert args.email_notifications is False

    def test_add_arguments_email_notifications_flag_can_be_set(self):
        cmd = _make_command()
        parser = argparse.ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--email-notifications"])
        assert args.email_notifications is True

    def test_add_arguments_registers_email_exception_flag(self):
        cmd = _make_command()
        parser = argparse.ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert hasattr(args, "email_exception")
        assert args.email_exception is False

    def test_add_arguments_email_exception_flag_can_be_set(self):
        cmd = _make_command()
        parser = argparse.ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--email-exception"])
        assert args.email_exception is True


@pytest.mark.django_db
class TestEmailNotificationCommandRunFromArgv:
    """Tests for run_from_argv method."""

    def test_run_from_argv_sets_argv_string(self):
        cmd = _make_command()
        argv = ["manage.py", "test_cmd", "--verbosity", "0"]
        with patch.object(ConcreteEmailNotificationCommand, "execute"):
            cmd.run_from_argv(argv)
        assert cmd.argv_string == "manage.py test_cmd --verbosity 0"

    def test_run_from_argv_calls_super(self):
        cmd = _make_command()
        argv = ["manage.py", "test_cmd"]
        with patch(
            "django.core.management.base.BaseCommand.run_from_argv"
        ) as mock_super:
            cmd.run_from_argv(argv)
        mock_super.assert_called_once_with(argv)


@pytest.mark.django_db
class TestEmailNotificationCommandExecute:
    """Tests for execute method."""

    def test_execute_calls_handle_normally(self):
        cmd = _make_command()
        options = {
            "email_exception": False,
            "verbosity": 0,
            "no_color": True,
            "force_color": False,
            "skip_checks": True,
        }
        cmd.execute(**options)

    def test_execute_reraises_exception(self):
        class FailingCommand(EmailNotificationCommand):
            help = "Failing test command"

            def handle(self, *args, **options):
                raise ValueError("Test error")

        cmd = FailingCommand()
        cmd.style = no_style()
        options = {
            "email_exception": False,
            "verbosity": 0,
            "no_color": True,
            "force_color": False,
            "skip_checks": True,
        }
        with pytest.raises(ValueError, match="Test error"):
            cmd.execute(**options)

    def test_execute_sends_email_on_exception_when_email_exception_set(self):
        class FailingCommand(EmailNotificationCommand):
            help = "Failing test command"

            def handle(self, *args, **options):
                raise ValueError("Test error")

        cmd = FailingCommand()
        cmd.style = no_style()
        options = {
            "email_exception": True,
            "verbosity": 0,
            "no_color": True,
            "force_color": False,
            "skip_checks": True,
        }
        with patch.object(cmd, "send_email_notification") as mock_send:
            with pytest.raises(ValueError):
                cmd.execute(**options)
        mock_send.assert_called_once_with(include_traceback=True)

    def test_execute_sends_email_on_exception_when_self_email_exception_set(self):
        class FailingCommand(EmailNotificationCommand):
            help = "Failing test command"
            email_exception = True

            def handle(self, *args, **options):
                raise RuntimeError("Another error")

        cmd = FailingCommand()
        cmd.style = no_style()
        options = {
            "email_exception": False,
            "verbosity": 0,
            "no_color": True,
            "force_color": False,
            "skip_checks": True,
        }
        with patch.object(cmd, "send_email_notification") as mock_send:
            with pytest.raises(RuntimeError):
                cmd.execute(**options)
        mock_send.assert_called_once_with(include_traceback=True)

    def test_execute_does_not_send_email_on_exception_when_not_configured(self):
        class FailingCommand(EmailNotificationCommand):
            help = "Failing test command"

            def handle(self, *args, **options):
                raise RuntimeError("Error without email")

        cmd = FailingCommand()
        cmd.style = no_style()
        options = {
            "email_exception": False,
            "verbosity": 0,
            "no_color": True,
            "force_color": False,
            "skip_checks": True,
        }
        with patch.object(cmd, "send_email_notification") as mock_send:
            with pytest.raises(RuntimeError):
                cmd.execute(**options)
        mock_send.assert_not_called()


@pytest.mark.django_db
class TestEmailNotificationCommandSendEmailNotification:
    """Tests for send_email_notification method."""

    def test_send_exits_when_not_include_traceback_and_no_notification_level(self, capsys):
        # EMAIL_NOTIFICATIONS not in settings -> email_settings = {}
        # include_traceback=False and notification_level=0 -> early exit
        cmd = _make_command()
        with patch("django_extensions.management.email_notifications.send_mail") as mock_send:
            cmd.send_email_notification(include_traceback=False, verbosity=1)
        mock_send.assert_not_called()
        captured = capsys.readouterr()
        assert "not in 'notify always' mode" in captured.out

    @override_settings(
        EMAIL_NOTIFICATIONS={
            "my_notification": {
                "subject": "Test subject",
                "body": "Test body",
                "from_email": "from@example.com",
                "recipients": ["to@example.com"],
                "notification_level": 1,
                "fail_silently": True,
            }
        },
        ADMINS=[],
        DEFAULT_FROM_EMAIL="default@example.com",
    )
    def test_send_uses_notification_id_to_get_settings(self):
        cmd = _make_command()
        with patch("django_extensions.management.email_notifications.send_mail") as mock_send:
            cmd.send_email_notification(
                notification_id="my_notification",
                include_traceback=False,
                verbosity=1,
            )
        mock_send.assert_called_once()
        subject, body, from_email, recipients = mock_send.call_args[0]
        assert subject == "Test subject"
        assert from_email == "from@example.com"
        assert "to@example.com" in recipients

    def test_send_handles_missing_email_notifications_attribute(self):
        # EMAIL_NOTIFICATIONS not in settings -> AttributeError -> email_settings = {}
        # include_traceback=True overrides early-exit check
        cmd = _make_command()
        with override_settings(ADMINS=[("Admin", "admin@example.com")]):
            with patch("django_extensions.management.email_notifications.send_mail") as mock_send:
                cmd.send_email_notification(
                    notification_id="my_notification",
                    include_traceback=True,
                    verbosity=1,
                )
        mock_send.assert_called_once()

    @override_settings(ADMINS=[("Admin", "admin@example.com")])
    def test_send_with_no_notification_id_uses_empty_settings(self):
        # No notification_id -> email_settings = {} directly
        # include_traceback=True bypasses early-exit
        cmd = _make_command()
        with patch("django_extensions.management.email_notifications.send_mail") as mock_send:
            cmd.send_email_notification(include_traceback=True, verbosity=1)
        mock_send.assert_called_once()

    @override_settings(ADMINS=[("Admin", "admin@example.com")])
    def test_send_includes_traceback_in_body(self):
        cmd = _make_command()
        with patch("django_extensions.management.email_notifications.send_mail") as mock_send:
            try:
                raise ValueError("Test traceback error")
            except ValueError:
                cmd.send_email_notification(include_traceback=True, verbosity=1)
        subject, body, from_email, recipients = mock_send.call_args[0]
        assert "Traceback" in body

    @override_settings(
        EMAIL_NOTIFICATIONS={
            "my_notif": {
                "no_traceback": True,
                "notification_level": 1,
                "recipients": ["to@example.com"],
            }
        },
        ADMINS=[],
    )
    def test_send_skips_traceback_when_no_traceback_setting(self):
        cmd = _make_command()
        with patch("django_extensions.management.email_notifications.send_mail") as mock_send:
            try:
                raise ValueError("Error to skip traceback for")
            except ValueError:
                cmd.send_email_notification(
                    notification_id="my_notif",
                    include_traceback=True,
                    verbosity=1,
                )
        subject, body, from_email, recipients = mock_send.call_args[0]
        assert "Traceback" not in body

    @override_settings(ADMINS=[("Admin", "admin@example.com")])
    def test_send_includes_admins_when_no_admins_false(self):
        cmd = _make_command()
        with patch("django_extensions.management.email_notifications.send_mail") as mock_send:
            cmd.send_email_notification(include_traceback=True, verbosity=1)
        subject, body, from_email, recipients = mock_send.call_args[0]
        assert ("Admin", "admin@example.com") in recipients

    @override_settings(
        EMAIL_NOTIFICATIONS={
            "my_notif": {
                "no_admins": True,
                "recipients": ["to@example.com"],
                "notification_level": 1,
            }
        },
        ADMINS=[("Admin", "admin@example.com")],
    )
    def test_send_excludes_admins_when_no_admins_true(self):
        cmd = _make_command()
        with patch("django_extensions.management.email_notifications.send_mail") as mock_send:
            cmd.send_email_notification(
                notification_id="my_notif",
                include_traceback=False,
                verbosity=1,
            )
        subject, body, from_email, recipients = mock_send.call_args[0]
        assert ("Admin", "admin@example.com") not in recipients
        assert "to@example.com" in recipients

    @override_settings(
        EMAIL_NOTIFICATIONS={
            "my_notif": {
                "no_admins": True,
                "recipients": [],
                "notification_level": 1,
            }
        },
        ADMINS=[],
    )
    def test_send_exits_silently_when_no_recipients_and_verbosity_0(self, capsys):
        cmd = _make_command()
        with patch("django_extensions.management.email_notifications.send_mail") as mock_send:
            cmd.send_email_notification(
                notification_id="my_notif",
                include_traceback=False,
                verbosity=0,
            )
        mock_send.assert_not_called()
        captured = capsys.readouterr()
        assert captured.out == ""

    @override_settings(
        EMAIL_NOTIFICATIONS={
            "my_notif": {
                "no_admins": True,
                "recipients": [],
                "notification_level": 1,
            }
        },
        ADMINS=[],
    )
    def test_send_prints_no_recipients_message_when_verbosity_gt_0(self, capsys):
        cmd = _make_command()
        with patch("django_extensions.management.email_notifications.send_mail") as mock_send:
            cmd.send_email_notification(
                notification_id="my_notif",
                include_traceback=False,
                verbosity=1,
            )
        mock_send.assert_not_called()
        captured = capsys.readouterr()
        assert "No email recipients available" in captured.out

    @override_settings(ADMINS=[("Admin", "admin@example.com")])
    def test_send_uses_default_from_email_when_not_in_settings(self):
        cmd = _make_command()
        with patch("django_extensions.management.email_notifications.send_mail") as mock_send:
            cmd.send_email_notification(include_traceback=True, verbosity=1)
        subject, body, from_email, recipients = mock_send.call_args[0]
        assert from_email == "webmaster@localhost"

    @override_settings(
        EMAIL_NOTIFICATIONS={
            "my_notif": {
                "recipients": ["to@example.com"],
                "notification_level": 1,
                "fail_silently": False,
            }
        },
        ADMINS=[],
    )
    def test_send_uses_fail_silently_from_settings(self):
        cmd = _make_command()
        with patch("django_extensions.management.email_notifications.send_mail") as mock_send:
            cmd.send_email_notification(
                notification_id="my_notif",
                include_traceback=False,
                verbosity=1,
            )
        assert mock_send.call_args[1]["fail_silently"] is False

    @override_settings(
        EMAIL_NOTIFICATIONS={
            "my_notif": {
                "recipients": ["to@example.com"],
                "notification_level": 1,
            }
        },
        ADMINS=[],
    )
    def test_send_uses_notification_level_1_to_send_without_traceback(self):
        cmd = _make_command()
        with patch("django_extensions.management.email_notifications.send_mail") as mock_send:
            cmd.send_email_notification(
                notification_id="my_notif",
                include_traceback=False,
                verbosity=1,
            )
        mock_send.assert_called_once()
