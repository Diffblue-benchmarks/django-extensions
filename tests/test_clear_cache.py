import pytest
from io import StringIO
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.core.cache.backends.base import InvalidCacheBackendError

from django_extensions.management.commands.clear_cache import Command


@pytest.fixture
def command():
    cmd = Command()
    cmd.stdout = StringIO()
    cmd.stderr = StringIO()
    return cmd


def test_add_arguments_cache_option():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--cache" in c for c in calls)


def test_add_arguments_all_option():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--all" in c for c in calls)


def test_handle_default_cache(command):
    mock_cache = MagicMock()
    with patch("django_extensions.management.commands.clear_cache.caches") as mock_caches:
        mock_caches.__getitem__ = MagicMock(return_value=mock_cache)
        command.handle(cache=None, all_caches=False)
    mock_cache.clear.assert_called_once()
    assert "default" in command.stdout.getvalue()


def test_handle_both_cache_and_all_raises(command):
    with pytest.raises(CommandError):
        command.handle(cache=["default"], all_caches=True)


def test_handle_all_caches(command):
    mock_cache = MagicMock()
    with patch("django_extensions.management.commands.clear_cache.caches") as mock_caches, \
         patch("django_extensions.management.commands.clear_cache.settings") as mock_settings:
        mock_settings.CACHES = {"default": {}, "secondary": {}}
        mock_caches.__getitem__ = MagicMock(return_value=mock_cache)
        command.handle(cache=None, all_caches=True)
    assert mock_cache.clear.call_count == 2


def test_handle_named_cache(command):
    mock_cache = MagicMock()
    with patch("django_extensions.management.commands.clear_cache.caches") as mock_caches:
        mock_caches.__getitem__ = MagicMock(return_value=mock_cache)
        command.handle(cache=["myalias"], all_caches=False)
    mock_cache.clear.assert_called_once()
    assert "myalias" in command.stdout.getvalue()


def test_handle_invalid_cache_backend(command):
    with patch("django_extensions.management.commands.clear_cache.caches") as mock_caches:
        bad_cache = MagicMock()
        bad_cache.clear.side_effect = InvalidCacheBackendError("bad")
        mock_caches.__getitem__ = MagicMock(return_value=bad_cache)
        command.handle(cache=["badcache"], all_caches=False)
    assert "invalid" in command.stderr.getvalue()


def test_handle_success_message(command):
    mock_cache = MagicMock()
    with patch("django_extensions.management.commands.clear_cache.caches") as mock_caches:
        mock_caches.__getitem__ = MagicMock(return_value=mock_cache)
        command.handle(cache=["testcache"], all_caches=False)
    assert "testcache" in command.stdout.getvalue()
    assert "cleared" in command.stdout.getvalue()
