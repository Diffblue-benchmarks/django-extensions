import pytest
from unittest.mock import patch
from django.core.management import call_command
from io import StringIO

from django_extensions.management.base import LoggingBaseCommand


_registry = {}


class ConcreteCommand(LoggingBaseCommand):
    help = "Test command"

    def handle(self, *args, **options):
        pass


class ErrorCommand(LoggingBaseCommand):
    help = "Test error command"

    def handle(self, *args, **options):
        raise ValueError("test error")


def _make_default_options():
    cmd = ConcreteCommand()
    parser = cmd.create_parser("manage.py", "testcmd")
    opts = parser.parse_args([])
    return vars(opts)


def test_execute_calls_super_when_no_exception():
    cmd = ConcreteCommand()
    options = _make_default_options()
    cmd.execute(**options)


def test_execute_reraises_exception():
    cmd = ErrorCommand()
    options = _make_default_options()
    with pytest.raises(ValueError, match="test error"):
        cmd.execute(**options)


def test_execute_logs_error_on_exception():
    cmd = ErrorCommand()
    options = _make_default_options()
    with patch("django_extensions.management.base.logger") as mock_logger:
        with pytest.raises(ValueError):
            cmd.execute(**options)
        assert mock_logger.error.called
        call_args = mock_logger.error.call_args
        assert call_args is not None
