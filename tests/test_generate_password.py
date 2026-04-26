import string
import pytest
from argparse import ArgumentParser

from django.core.management import call_command
from io import StringIO


class TestGeneratePasswordAddArguments:
    def test_length_argument_default(self):
        from django_extensions.management.commands.generate_password import Command
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.length == 16

    def test_length_argument_short_form(self):
        from django_extensions.management.commands.generate_password import Command
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["-l", "24"])
        assert args.length == 24

    def test_complex_argument_added(self):
        from django_extensions.management.commands.generate_password import Command
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--complex"])
        assert args.complex is True


class TestGeneratePasswordHandle:
    def test_default_password_length(self):
        out = StringIO()
        result = call_command("generate_password", stdout=out)
        # result is returned from handle; check the output or result
        assert result is not None
        assert len(result) == 16

    def test_custom_length(self):
        out = StringIO()
        result = call_command("generate_password", length=32, stdout=out)
        assert len(result) == 32

    def test_default_alphabet_no_punctuation(self):
        result = call_command("generate_password", length=200)
        for ch in result:
            assert ch in string.ascii_letters + string.digits

    def test_complex_includes_punctuation(self):
        # With 200 chars and punctuation included, very likely at least one punct char appears
        found_punct = False
        for _ in range(10):
            result = call_command("generate_password", length=200, **{"complex": True})
            if any(ch in string.punctuation for ch in result):
                found_punct = True
                break
        assert found_punct

    def test_complex_false_no_punctuation(self):
        result = call_command("generate_password", length=200, **{"complex": False})
        for ch in result:
            assert ch in string.ascii_letters + string.digits
