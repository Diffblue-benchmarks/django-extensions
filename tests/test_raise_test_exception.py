import pytest
from django.core.management import call_command

from django_extensions.management.commands.raise_test_exception import (
    Command,
    DjangoExtensionsTestException,
)


@pytest.mark.django_db
def test_handle_raises_django_extensions_test_exception():
    with pytest.raises(DjangoExtensionsTestException):
        call_command("raise_test_exception")


@pytest.mark.django_db
def test_handle_exception_message_contains_expected_text():
    with pytest.raises(DjangoExtensionsTestException) as exc_info:
        call_command("raise_test_exception")
    assert "raise_test_exception" in str(exc_info.value)


@pytest.mark.django_db
def test_handle_raises_on_direct_call():
    cmd = Command()
    with pytest.raises(DjangoExtensionsTestException):
        cmd.handle()
