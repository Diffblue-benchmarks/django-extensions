import os
import tempfile
import pytest
from argparse import ArgumentParser
from unittest.mock import patch, MagicMock
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError


class TestCleanPycAddArguments:
    def test_optimize_argument_added(self):
        from django_extensions.management.commands.clean_pyc import Command
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--optimize"])
        assert args.optimize is True

    def test_optimize_default_false(self):
        from django_extensions.management.commands.clean_pyc import Command
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.optimize is False

    def test_path_argument_added(self):
        from django_extensions.management.commands.clean_pyc import Command
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--path", "/some/path"])
        assert args.path == "/some/path"

    def test_path_short_form(self):
        from django_extensions.management.commands.clean_pyc import Command
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["-p", "/some/path"])
        assert args.path == "/some/path"


class TestCleanPycHandle:
    def test_raises_error_when_no_path_and_no_base_dir(self, settings):
        if hasattr(settings, "BASE_DIR"):
            del settings.BASE_DIR
        with pytest.raises((CommandError, SystemExit)):
            call_command("clean_pyc", verbosity=0)

    def test_uses_path_option(self, settings):
        with tempfile.TemporaryDirectory() as tmpdir:
            pyc_file = os.path.join(tmpdir, "test_module.pyc")
            open(pyc_file, "w").close()
            call_command("clean_pyc", path=tmpdir, verbosity=0)
            assert not os.path.exists(pyc_file)

    def test_uses_base_dir_when_no_path(self, settings):
        with tempfile.TemporaryDirectory() as tmpdir:
            settings.BASE_DIR = tmpdir
            pyc_file = os.path.join(tmpdir, "module.pyc")
            open(pyc_file, "w").close()
            call_command("clean_pyc", verbosity=0)
            assert not os.path.exists(pyc_file)

    def test_does_not_remove_py_files(self, settings):
        with tempfile.TemporaryDirectory() as tmpdir:
            py_file = os.path.join(tmpdir, "module.py")
            open(py_file, "w").close()
            call_command("clean_pyc", path=tmpdir, verbosity=0)
            assert os.path.exists(py_file)

    def test_optimize_removes_pyo_files(self, settings):
        with tempfile.TemporaryDirectory() as tmpdir:
            pyo_file = os.path.join(tmpdir, "module.pyo")
            pyc_file = os.path.join(tmpdir, "module.pyc")
            open(pyo_file, "w").close()
            open(pyc_file, "w").close()
            call_command("clean_pyc", path=tmpdir, optimize=True, verbosity=0)
            assert not os.path.exists(pyo_file)
            assert not os.path.exists(pyc_file)

    def test_without_optimize_only_removes_pyc(self, settings):
        with tempfile.TemporaryDirectory() as tmpdir:
            pyo_file = os.path.join(tmpdir, "module.pyo")
            pyc_file = os.path.join(tmpdir, "module.pyc")
            open(pyo_file, "w").close()
            open(pyc_file, "w").close()
            call_command("clean_pyc", path=tmpdir, optimize=False, verbosity=0)
            assert os.path.exists(pyo_file)
            assert not os.path.exists(pyc_file)

    def test_verbosity_writes_removed_paths(self, settings):
        with tempfile.TemporaryDirectory() as tmpdir:
            pyc_file = os.path.join(tmpdir, "verbose_module.pyc")
            open(pyc_file, "w").close()
            out = StringIO()
            call_command("clean_pyc", path=tmpdir, verbosity=2, stdout=out)
            output = out.getvalue()
            assert "verbose_module.pyc" in output

    def test_verbosity_1_no_path_output(self, settings):
        with tempfile.TemporaryDirectory() as tmpdir:
            pyc_file = os.path.join(tmpdir, "quiet_module.pyc")
            open(pyc_file, "w").close()
            out = StringIO()
            call_command("clean_pyc", path=tmpdir, verbosity=1, stdout=out)
            output = out.getvalue()
            assert "quiet_module.pyc" not in output

    def test_removes_pyc_in_subdirectory(self, settings):
        with tempfile.TemporaryDirectory() as tmpdir:
            subdir = os.path.join(tmpdir, "subpackage")
            os.makedirs(subdir)
            pyc_file = os.path.join(subdir, "sub_module.pyc")
            open(pyc_file, "w").close()
            call_command("clean_pyc", path=tmpdir, verbosity=0)
            assert not os.path.exists(pyc_file)
