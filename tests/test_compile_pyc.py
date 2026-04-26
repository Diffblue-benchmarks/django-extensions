"""
Unit tests for django_extensions.management.commands.compile_pyc
"""
import argparse
import os
import tempfile
from unittest.mock import MagicMock, patch

import pytest

from django_extensions.management.commands.compile_pyc import Command


@pytest.mark.django_db
class TestCompilePycCommand:
    def test_add_arguments_adds_path_option(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["--path", "/some/path"])
        assert args.path == "/some/path"

    def test_add_arguments_path_defaults_to_none(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args([])
        assert args.path is None

    def test_handle_raises_when_no_path_and_no_base_dir(self, settings):
        if hasattr(settings, "BASE_DIR"):
            delattr(settings, "BASE_DIR")
        command = Command()
        with pytest.raises(Exception):
            command.handle(path=None, verbosity=1)

    def test_handle_uses_base_dir_when_no_path(self, settings):
        with tempfile.TemporaryDirectory() as tmpdir:
            settings.BASE_DIR = tmpdir
            py_file = os.path.join(tmpdir, "sample.py")
            with open(py_file, "w") as f:
                f.write("x = 1\n")

            command = Command()
            with patch("django_extensions.management.commands.compile_pyc.py_compile.compile") as mock_compile:
                command.handle(path=None, verbosity=1)
            mock_compile.assert_called_once_with(py_file)

    def test_handle_uses_provided_path(self, settings):
        if hasattr(settings, "BASE_DIR"):
            delattr(settings, "BASE_DIR")
        with tempfile.TemporaryDirectory() as tmpdir:
            py_file = os.path.join(tmpdir, "module.py")
            with open(py_file, "w") as f:
                f.write("y = 2\n")

            command = Command()
            with patch("django_extensions.management.commands.compile_pyc.py_compile.compile") as mock_compile:
                command.handle(path=tmpdir, verbosity=1)
            mock_compile.assert_called_once_with(py_file)

    def test_handle_writes_output_when_verbosity_gt_1(self, settings):
        if hasattr(settings, "BASE_DIR"):
            delattr(settings, "BASE_DIR")
        with tempfile.TemporaryDirectory() as tmpdir:
            py_file = os.path.join(tmpdir, "verbose.py")
            with open(py_file, "w") as f:
                f.write("z = 3\n")

            command = Command()
            command.stdout = MagicMock()
            with patch("django_extensions.management.commands.compile_pyc.py_compile.compile"):
                command.handle(path=tmpdir, verbosity=2)
            command.stdout.write.assert_called_once_with("Compiling %s...\n" % py_file)

    def test_handle_skips_non_py_files(self, settings):
        if hasattr(settings, "BASE_DIR"):
            delattr(settings, "BASE_DIR")
        with tempfile.TemporaryDirectory() as tmpdir:
            txt_file = os.path.join(tmpdir, "notes.txt")
            with open(txt_file, "w") as f:
                f.write("not python\n")

            command = Command()
            with patch("django_extensions.management.commands.compile_pyc.py_compile.compile") as mock_compile:
                command.handle(path=tmpdir, verbosity=1)
            mock_compile.assert_not_called()
