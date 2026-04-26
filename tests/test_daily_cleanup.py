import pytest
from unittest.mock import patch
from django_extensions.jobs.daily.daily_cleanup import Job


class TestDailyCleanupJobExecute:
    def test_execute_calls_clearsessions(self):
        job = Job()
        with patch("django.core.management.call_command") as mock_call:
            job.execute()
            mock_call.assert_called_once_with("clearsessions")

    def test_execute_returns_none(self):
        job = Job()
        with patch("django.core.management.call_command"):
            result = job.execute()
            assert result is None
