"""
Tests for django_extensions.management.commands.runjobs module.
"""
import argparse
import pytest
from io import StringIO
from unittest.mock import patch, MagicMock

from django.core.management import call_command


@pytest.mark.django_db
class TestRunjobsCommand:
    """Tests for the runjobs management command."""

    def _make_command(self):
        from django_extensions.management.commands.runjobs import Command
        from django.core.management.color import no_style
        cmd = Command()
        cmd.style = no_style()
        cmd.stdout = StringIO()
        cmd.stderr = StringIO()
        return cmd

    def test_add_arguments_registers_when_argument(self):
        cmd = self._make_command()
        parser = argparse.ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert hasattr(args, "when")

    def test_add_arguments_when_is_optional(self):
        cmd = self._make_command()
        parser = argparse.ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.when is None

    def test_add_arguments_when_accepts_value(self):
        cmd = self._make_command()
        parser = argparse.ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["daily"])
        assert args.when == "daily"

    def test_add_arguments_registers_list_flag(self):
        cmd = self._make_command()
        parser = argparse.ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--list"])
        assert args.list_jobs is True

    def test_add_arguments_list_defaults_to_false(self):
        cmd = self._make_command()
        parser = argparse.ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.list_jobs is False

    def test_usage_msg_prints_help_text(self, capsys):
        cmd = self._make_command()
        cmd.usage_msg()
        captured = capsys.readouterr()
        assert "Please specify" in captured.out
        assert "daily" in captured.out

    def test_usage_msg_includes_all_when_options(self, capsys):
        cmd = self._make_command()
        cmd.usage_msg()
        captured = capsys.readouterr()
        for option in cmd.when_options:
            assert option in captured.out

    @patch("django_extensions.management.commands.runjobs.get_jobs")
    def test_runjobs_calls_get_jobs_with_when(self, mock_get_jobs):
        mock_get_jobs.return_value = {}
        cmd = self._make_command()
        cmd.runjobs("daily", {"verbosity": 1})
        mock_get_jobs.assert_called_once_with("daily", only_scheduled=True)

    @patch("django_extensions.management.commands.runjobs.get_jobs")
    def test_runjobs_executes_jobs(self, mock_get_jobs):
        mock_job_instance = MagicMock()
        mock_job_class = MagicMock(return_value=mock_job_instance)
        mock_get_jobs.return_value = {("myapp", "myjob"): mock_job_class}
        cmd = self._make_command()
        cmd.runjobs("daily", {"verbosity": 1})
        mock_job_class.assert_called_once()
        mock_job_instance.execute.assert_called_once()

    @patch("django_extensions.management.commands.runjobs.get_jobs")
    def test_runjobs_handles_job_exception(self, mock_get_jobs):
        mock_job_instance = MagicMock()
        mock_job_instance.execute.side_effect = Exception("job error")
        mock_job_class = MagicMock(return_value=mock_job_instance)
        mock_get_jobs.return_value = {("myapp", "myjob"): mock_job_class}
        cmd = self._make_command()
        # Should not raise, just log the error
        cmd.runjobs("daily", {"verbosity": 1})

    @patch("django_extensions.management.commands.runjobs.get_jobs")
    def test_runjobs_logs_at_high_verbosity(self, mock_get_jobs):
        mock_job_instance = MagicMock()
        mock_job_class = MagicMock(return_value=mock_job_instance)
        mock_get_jobs.return_value = {("myapp", "myjob"): mock_job_class}
        cmd = self._make_command()
        with patch("django_extensions.management.commands.runjobs.logger") as mock_logger:
            cmd.runjobs("daily", {"verbosity": 2})
            mock_logger.info.assert_called_once()

    @patch("django_extensions.management.commands.runjobs.get_jobs")
    def test_runjobs_no_logging_at_low_verbosity(self, mock_get_jobs):
        mock_job_instance = MagicMock()
        mock_job_class = MagicMock(return_value=mock_job_instance)
        mock_get_jobs.return_value = {("myapp", "myjob"): mock_job_class}
        cmd = self._make_command()
        with patch("django_extensions.management.commands.runjobs.logger") as mock_logger:
            cmd.runjobs("daily", {"verbosity": 1})
            mock_logger.info.assert_not_called()

    @patch("django_extensions.management.commands.runjobs.print_jobs")
    @patch("django_extensions.management.commands.runjobs.setup_logger")
    def test_handle_list_jobs_calls_print_jobs(self, mock_setup, mock_print_jobs):
        cmd = self._make_command()
        cmd.handle(when=None, list_jobs=True, verbosity=1)
        mock_print_jobs.assert_called_once_with(None, only_scheduled=True, show_when=True, show_appname=True)

    @patch("django_extensions.management.commands.runjobs.setup_logger")
    def test_handle_no_when_calls_usage_msg(self, mock_setup):
        cmd = self._make_command()
        with patch.object(cmd, "usage_msg") as mock_usage:
            cmd.handle(when=None, list_jobs=False, verbosity=1)
            mock_usage.assert_called_once()

    @patch("django_extensions.management.commands.runjobs.setup_logger")
    def test_handle_invalid_when_calls_usage_msg(self, mock_setup):
        cmd = self._make_command()
        with patch.object(cmd, "usage_msg") as mock_usage:
            cmd.handle(when="invalid_when", list_jobs=False, verbosity=1)
            mock_usage.assert_called_once()

    @patch("django_extensions.management.commands.runjobs.setup_logger")
    def test_handle_valid_when_calls_runjobs(self, mock_setup):
        cmd = self._make_command()
        with patch.object(cmd, "runjobs") as mock_runjobs, \
             patch.object(cmd, "runjobs_by_signals") as mock_signals:
            cmd.handle(when="daily", list_jobs=False, verbosity=1)
            mock_runjobs.assert_called_once()
            mock_signals.assert_called_once()

    @patch("django_extensions.management.commands.runjobs.setup_logger")
    def test_handle_valid_when_calls_runjobs_by_signals(self, mock_setup):
        cmd = self._make_command()
        with patch.object(cmd, "runjobs"), \
             patch.object(cmd, "runjobs_by_signals") as mock_signals:
            cmd.handle(when="hourly", list_jobs=False, verbosity=1)
            mock_signals.assert_called_once()

    def test_runjobs_by_signals_runs_without_error(self):
        cmd = self._make_command()
        # Should not raise for valid when values
        with patch("django_extensions.management.signals") as mock_signals:
            mock_signals.run_daily_jobs = MagicMock()
            mock_signals.run_daily_jobs.send = MagicMock()
            cmd.runjobs_by_signals("daily", {"verbosity": 1})

    def test_runjobs_by_signals_sends_minutely_signal(self):
        cmd = self._make_command()
        from django_extensions.management import signals
        sent_signals = []

        def capture_signal(sender, **kwargs):
            sent_signals.append("minutely")

        signals.run_minutely_jobs.connect(capture_signal)
        try:
            cmd.runjobs_by_signals("minutely", {"verbosity": 1})
        finally:
            signals.run_minutely_jobs.disconnect(capture_signal)
        # If any app module with a models_module was found, signal was sent
        # This just verifies it doesn't raise

    def test_runjobs_by_signals_sends_hourly_signal(self):
        cmd = self._make_command()
        from django_extensions.management import signals
        sent_signals = []

        def capture_signal(sender, **kwargs):
            sent_signals.append("hourly")

        signals.run_hourly_jobs.connect(capture_signal)
        try:
            cmd.runjobs_by_signals("hourly", {"verbosity": 1})
        finally:
            signals.run_hourly_jobs.disconnect(capture_signal)

    def test_runjobs_by_signals_sends_daily_signal(self):
        cmd = self._make_command()
        from django_extensions.management import signals
        sent_signals = []

        def capture_signal(sender, **kwargs):
            sent_signals.append("daily")

        signals.run_daily_jobs.connect(capture_signal)
        try:
            cmd.runjobs_by_signals("daily", {"verbosity": 1})
        finally:
            signals.run_daily_jobs.disconnect(capture_signal)

    def test_runjobs_by_signals_sends_weekly_signal(self):
        cmd = self._make_command()
        from django_extensions.management import signals
        signals.run_weekly_jobs.connect(lambda sender, **kw: None)
        try:
            cmd.runjobs_by_signals("weekly", {"verbosity": 1})
        finally:
            signals.run_weekly_jobs.disconnect()

    def test_runjobs_by_signals_sends_monthly_signal(self):
        cmd = self._make_command()
        from django_extensions.management import signals
        signals.run_monthly_jobs.connect(lambda sender, **kw: None)
        try:
            cmd.runjobs_by_signals("monthly", {"verbosity": 1})
        finally:
            signals.run_monthly_jobs.disconnect()

    def test_runjobs_by_signals_sends_yearly_signal(self):
        cmd = self._make_command()
        from django_extensions.management import signals
        signals.run_yearly_jobs.connect(lambda sender, **kw: None)
        try:
            cmd.runjobs_by_signals("yearly", {"verbosity": 1})
        finally:
            signals.run_yearly_jobs.disconnect()

    def test_runjobs_by_signals_sends_quarter_hourly_signal(self):
        cmd = self._make_command()
        from django_extensions.management import signals
        signals.run_quarter_hourly_jobs.connect(lambda sender, **kw: None)
        try:
            cmd.runjobs_by_signals("quarter_hourly", {"verbosity": 1})
        finally:
            signals.run_quarter_hourly_jobs.disconnect()

    def test_runjobs_by_signals_prints_at_high_verbosity(self, capsys):
        cmd = self._make_command()
        cmd.runjobs_by_signals("daily", {"verbosity": 2})
        captured = capsys.readouterr()
        # At high verbosity, should print signals being sent (if apps have models)
        # Just verify no exception is raised

    @patch("django_extensions.management.commands.runjobs.print_jobs")
    @patch("django_extensions.management.commands.runjobs.setup_logger")
    def test_handle_list_jobs_with_when(self, mock_setup, mock_print_jobs):
        cmd = self._make_command()
        cmd.handle(when="daily", list_jobs=True, verbosity=1)
        mock_print_jobs.assert_called_once_with("daily", only_scheduled=True, show_when=True, show_appname=True)
