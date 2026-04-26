import argparse
import json
import pytest

from django.core.management import call_command
from django.core.management.base import CommandError
from io import StringIO

from django_extensions.management.commands.show_urls import Command


class TestShowUrlsAddArguments:
    def test_adds_unsorted_argument(self):
        parser = argparse.ArgumentParser()
        cmd = Command()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--unsorted"])
        assert args.unsorted is True

    def test_unsorted_default_is_false(self):
        parser = argparse.ArgumentParser()
        cmd = Command()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.unsorted is False

    def test_adds_decorator_argument(self):
        parser = argparse.ArgumentParser()
        cmd = Command()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--decorator", "login_required"])
        assert args.decorator == ["login_required"]

    def test_decorator_default_is_empty_list(self):
        parser = argparse.ArgumentParser()
        cmd = Command()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.decorator == []

    def test_adds_format_argument(self):
        parser = argparse.ArgumentParser()
        cmd = Command()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--format", "table"])
        assert args.format_style == "table"

    def test_format_default_is_dense(self):
        parser = argparse.ArgumentParser()
        cmd = Command()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.format_style == "dense"

    def test_adds_urlconf_argument(self):
        parser = argparse.ArgumentParser()
        cmd = Command()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--urlconf", "MY_URLCONF"])
        assert args.urlconf == "MY_URLCONF"

    def test_urlconf_default_is_root_urlconf(self):
        parser = argparse.ArgumentParser()
        cmd = Command()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.urlconf == "ROOT_URLCONF"


class TestShowUrlsHandle:
    def test_handle_returns_output_with_urls(self):
        out = StringIO()
        call_command("show_urls", stdout=out)
        output = out.getvalue()
        assert len(output) > 0

    def test_handle_dense_format(self):
        out = StringIO()
        call_command("show_urls", format="dense", stdout=out)
        output = out.getvalue()
        assert len(output) > 0

    def test_handle_verbose_format(self):
        out = StringIO()
        call_command("show_urls", format="verbose", stdout=out)
        output = out.getvalue()
        assert "Controller:" in output

    def test_handle_aligned_format(self):
        out = StringIO()
        call_command("show_urls", format="aligned", stdout=out)
        output = out.getvalue()
        assert len(output) > 0

    def test_handle_table_format(self):
        out = StringIO()
        call_command("show_urls", format="table", stdout=out)
        output = out.getvalue()
        assert "URL" in output

    def test_handle_json_format_is_valid_json(self):
        out = StringIO()
        result = call_command("show_urls", format="json", stdout=out)
        data_str = result or out.getvalue()
        assert data_str is not None
        parsed = json.loads(data_str)
        assert isinstance(parsed, list)

    def test_handle_pretty_json_format(self):
        out = StringIO()
        result = call_command("show_urls", format="pretty-json", stdout=out)
        data_str = result or out.getvalue()
        assert data_str is not None
        parsed = json.loads(data_str)
        assert isinstance(parsed, list)

    def test_handle_invalid_format_raises_command_error(self):
        with pytest.raises(CommandError):
            call_command("show_urls", format="invalid_format")

    def test_handle_unsorted_flag(self):
        out = StringIO()
        call_command("show_urls", unsorted=True, stdout=out)
        output = out.getvalue()
        assert len(output) > 0

    def test_handle_decorator_option(self):
        out = StringIO()
        call_command("show_urls", decorator=["login_required"], stdout=out)
        output = out.getvalue()
        assert len(output) > 0

    def test_handle_no_color_option(self):
        out = StringIO()
        call_command("show_urls", no_color=True, stdout=out)
        output = out.getvalue()
        assert len(output) > 0

    def test_handle_invalid_urlconf_raises_command_error(self):
        with pytest.raises(CommandError):
            call_command("show_urls", urlconf="NONEXISTENT_URLCONF")

    def test_handle_json_output_has_url_fields(self):
        out = StringIO()
        result = call_command("show_urls", format="json", stdout=out)
        data_str = result or out.getvalue()
        data = json.loads(data_str)
        assert len(data) > 0
        entry = data[0]
        assert "url" in entry
        assert "module" in entry
        assert "name" in entry

