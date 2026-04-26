"""
Unit tests for django_extensions.management.commands.notes
"""
import argparse
import os
import tempfile
from io import StringIO
from unittest.mock import MagicMock, patch

import pytest

from django_extensions.management.commands.notes import Command


def make_settings_mock(base_dir, installed_apps, template_dirs=None):
    mock_settings = MagicMock()
    mock_settings.INSTALLED_APPS = installed_apps
    mock_settings.BASE_DIR = base_dir
    if template_dirs is not None:
        mock_settings.TEMPLATES = [{"DIRS": template_dirs}]
    else:
        mock_settings.TEMPLATES = None
    return mock_settings


@pytest.mark.django_db
class TestNotesCommand:
    def test_add_arguments_adds_tag_option(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["--tag", "TODO"])
        assert args.tag == ["TODO"]

    def test_add_arguments_tag_defaults_to_none(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args([])
        assert args.tag is None

    def test_add_arguments_tag_can_be_specified_multiple_times(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["--tag", "TODO", "--tag", "FIXME"])
        assert args.tag == ["TODO", "FIXME"]

    def test_handle_finds_todo_annotation_in_py_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app_dir = os.path.join(tmpdir, "myapp")
            os.makedirs(app_dir)
            py_file = os.path.join(app_dir, "module.py")
            with open(py_file, "w") as f:
                f.write("# TODO: fix this issue\n")
                f.write("x = 1\n")

            mock_settings = make_settings_mock(tmpdir, ["myapp"])
            command = Command()
            out = StringIO()
            command.stdout = out
            with patch("django_extensions.management.commands.notes.settings", mock_settings), \
                 patch("django_extensions.compat.settings", mock_settings):
                command.handle(tag=None)
            output = out.getvalue()

        assert "TODO" in output
        assert "fix this issue" in output

    def test_handle_finds_annotation_in_html_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app_dir = os.path.join(tmpdir, "myapp")
            os.makedirs(app_dir)
            html_file = os.path.join(app_dir, "template.html")
            with open(html_file, "w") as f:
                f.write("{# FIXME: broken layout #}\n")

            mock_settings = make_settings_mock(tmpdir, ["myapp"])
            command = Command()
            out = StringIO()
            command.stdout = out
            with patch("django_extensions.management.commands.notes.settings", mock_settings), \
                 patch("django_extensions.compat.settings", mock_settings):
                command.handle(tag=None)
            output = out.getvalue()

        assert "FIXME" in output

    def test_handle_skips_files_without_annotation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app_dir = os.path.join(tmpdir, "myapp")
            os.makedirs(app_dir)
            py_file = os.path.join(app_dir, "clean.py")
            with open(py_file, "w") as f:
                f.write("x = 1\n")
                f.write("y = 2\n")

            mock_settings = make_settings_mock(tmpdir, ["myapp"])
            command = Command()
            out = StringIO()
            command.stdout = out
            with patch("django_extensions.management.commands.notes.settings", mock_settings), \
                 patch("django_extensions.compat.settings", mock_settings):
                command.handle(tag=None)
            output = out.getvalue()

        assert output == ""

    def test_handle_filters_by_tag(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app_dir = os.path.join(tmpdir, "myapp")
            os.makedirs(app_dir)
            py_file = os.path.join(app_dir, "module.py")
            with open(py_file, "w") as f:
                f.write("# TODO: do something\n")
                f.write("# FIXME: broken thing\n")

            mock_settings = make_settings_mock(tmpdir, ["myapp"])
            command = Command()
            out = StringIO()
            command.stdout = out
            with patch("django_extensions.management.commands.notes.settings", mock_settings), \
                 patch("django_extensions.compat.settings", mock_settings):
                command.handle(tag=["TODO"])
            output = out.getvalue()

        assert "TODO" in output
        assert "FIXME" not in output

    def test_handle_excludes_django_contrib_apps(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app_dir = os.path.join(tmpdir, "myapp")
            os.makedirs(app_dir)
            django_dir = os.path.join(tmpdir, "django", "contrib", "auth")
            os.makedirs(django_dir)
            django_file = os.path.join(django_dir, "views.py")
            with open(django_file, "w") as f:
                f.write("# TODO: from django\n")

            mock_settings = make_settings_mock(tmpdir, ["django.contrib.auth", "myapp"])
            command = Command()
            out = StringIO()
            command.stdout = out
            with patch("django_extensions.management.commands.notes.settings", mock_settings), \
                 patch("django_extensions.compat.settings", mock_settings):
                command.handle(tag=None)
            output = out.getvalue()

        assert os.path.join("django", "contrib", "auth") not in output

    def test_handle_finds_multiple_annotations_in_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app_dir = os.path.join(tmpdir, "myapp")
            os.makedirs(app_dir)
            py_file = os.path.join(app_dir, "module.py")
            with open(py_file, "w") as f:
                f.write("# TODO: first item\n")
                f.write("x = 1\n")
                f.write("# HACK: second item\n")

            mock_settings = make_settings_mock(tmpdir, ["myapp"])
            command = Command()
            out = StringIO()
            command.stdout = out
            with patch("django_extensions.management.commands.notes.settings", mock_settings), \
                 patch("django_extensions.compat.settings", mock_settings):
                command.handle(tag=None)
            output = out.getvalue()

        assert "TODO" in output
        assert "HACK" in output

    def test_handle_annotation_end_re_strips_closing_tag(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app_dir = os.path.join(tmpdir, "myapp")
            os.makedirs(app_dir)
            html_file = os.path.join(app_dir, "template.html")
            with open(html_file, "w") as f:
                f.write("{# NOTE: some note #}\n")

            mock_settings = make_settings_mock(tmpdir, ["myapp"])
            command = Command()
            out = StringIO()
            command.stdout = out
            with patch("django_extensions.management.commands.notes.settings", mock_settings), \
                 patch("django_extensions.compat.settings", mock_settings):
                command.handle(tag=None)
            output = out.getvalue()

        assert "NOTE" in output
        assert "#}" not in output

    def test_handle_with_template_dirs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            template_dir = os.path.join(tmpdir, "templates")
            os.makedirs(template_dir)
            html_file = os.path.join(template_dir, "base.html")
            with open(html_file, "w") as f:
                f.write("{# WARNING: check this #}\n")

            mock_settings = make_settings_mock(tmpdir, [], template_dirs=[template_dir])
            command = Command()
            out = StringIO()
            command.stdout = out
            with patch("django_extensions.management.commands.notes.settings", mock_settings), \
                 patch("django_extensions.compat.settings", mock_settings):
                command.handle(tag=None)
            output = out.getvalue()

        assert "WARNING" in output

    def test_handle_outputs_file_path_as_header(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app_dir = os.path.join(tmpdir, "myapp")
            os.makedirs(app_dir)
            py_file = os.path.join(app_dir, "module.py")
            with open(py_file, "w") as f:
                f.write("# BUG: broken stuff\n")

            mock_settings = make_settings_mock(tmpdir, ["myapp"])
            command = Command()
            out = StringIO()
            command.stdout = out
            with patch("django_extensions.management.commands.notes.settings", mock_settings), \
                 patch("django_extensions.compat.settings", mock_settings):
                command.handle(tag=None)
            output = out.getvalue()

        assert "module.py" in output
