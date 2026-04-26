import pytest
from io import StringIO

from django.core.management import call_command

from django_extensions.management.commands.generate_secret_key import Command


class TestGenerateSecretKeyCommand:
    def test_handle_returns_secret_key(self):
        command = Command()
        result = command.handle()
        assert result is not None
        assert isinstance(result, str)
        assert len(result) > 0

    def test_handle_returns_different_keys_each_time(self):
        command = Command()
        key1 = command.handle()
        key2 = command.handle()
        assert key1 != key2
